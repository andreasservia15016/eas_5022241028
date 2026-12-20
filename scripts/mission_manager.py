#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mission_manager: mengelola urutan titik patroli dan mengirim goal ke move_base (actionlib).

Sumber titik patroli (tidak ada koordinat di kode):
  1. parameter ~patrol_points dan ~home (dimuat dari config/patrol_points.yaml oleh launch), atau
  2. service /start_patrol (eas_5022241028/StartPatrol) dengan daftar PoseStamped.
"""
import math
import os
import threading
import time

import actionlib
import rospy
import yaml
from actionlib_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from move_base_msgs.msg import MoveBaseAction, MoveBaseGoal
from std_msgs.msg import String
from std_srvs.srv import Empty, Trigger, TriggerResponse
from tf.transformations import quaternion_from_euler

from eas_5022241028.msg import ObstacleStatus
from eas_5022241028.srv import StartPatrol, StartPatrolResponse

STATE_NAMES = {v: k for k, v in vars(GoalStatus).items() if k.isupper() and isinstance(v, int)}


def yaw_of(q):
    """Yaw dari quaternion (rumus Soal 5)."""
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def make_pose(x, y, yaw, frame):
    ps = PoseStamped()
    ps.header.frame_id = frame
    ps.header.stamp = rospy.Time.now()
    ps.pose.position.x = float(x)
    ps.pose.position.y = float(y)
    qx, qy, qz, qw = quaternion_from_euler(0.0, 0.0, float(yaw))
    ps.pose.orientation.x, ps.pose.orientation.y = qx, qy
    ps.pose.orientation.z, ps.pose.orientation.w = qz, qw
    return ps


class MissionManager(object):
    def __init__(self):
        self.frame = rospy.get_param('~frame_id', 'map')
        self.timeout = float(rospy.get_param('~goal_timeout', 120.0))
        self.max_retries = int(rospy.get_param('~max_retries', 1))
        self.auto_start = bool(rospy.get_param('~auto_start', True))
        self.start_delay = float(rospy.get_param('~start_delay', 5.0))
        self.publish_initial = bool(rospy.get_param('~publish_initial_pose', True))
        self.result_file = os.path.expanduser(
            rospy.get_param('~result_file', '~/.ros/eas_mission_result.yaml'))
        self.home = rospy.get_param('~home')
        self.yaml_points = rospy.get_param('~patrol_points', [])

        self.client = actionlib.SimpleActionClient('move_base', MoveBaseAction)
        self.status_pub = rospy.Publisher('/patrol_status', String, queue_size=10, latch=True)
        self.initpose_pub = rospy.Publisher('/initialpose', PoseWithCovarianceStamped,
                                            queue_size=1, latch=True)

        self.lock = threading.Lock()
        self.running = False
        self.stop_req = False
        self.obstacle_events = 0
        self._prev_level = ObstacleStatus.CLEAR

        rospy.Subscriber('/obstacle_status', ObstacleStatus, self.on_obstacle, queue_size=5)
        rospy.Service('/start_patrol', StartPatrol, self.on_start)
        rospy.Service('/stop_patrol', Trigger, self.on_stop)
        rospy.loginfo('mission_manager siap. %d titik dari parameter.', len(self.yaml_points))

        if self.auto_start:
            ok, msg = self._launch(self.yaml_points, True, self.start_delay)
            rospy.loginfo('auto_start: %s', msg)

    # ---------- callback ----------
    def on_obstacle(self, msg):
        if msg.level == ObstacleStatus.DANGER and self._prev_level != ObstacleStatus.DANGER:
            self.obstacle_events += 1
            rospy.logwarn('[mission] rintangan SANGAT dekat: %.2f m pada %.0f deg',
                          msg.distance, math.degrees(msg.angle))
        self._prev_level = msg.level

    def on_start(self, req):
        if req.points:
            pts = [{'name': 'S%d' % (i + 1), 'room': 'service',
                    'x': ps.pose.position.x, 'y': ps.pose.position.y,
                    'yaw': yaw_of(ps.pose.orientation)} for i, ps in enumerate(req.points)]
        else:
            pts = self.yaml_points
        ok, msg = self._launch(pts, not req.skip_return_home, 0.0)
        return StartPatrolResponse(success=ok, message=msg, num_points=len(pts) if ok else 0)

    def on_stop(self, _req):
        if not self.running:
            return TriggerResponse(success=False, message='Tidak ada misi berjalan')
        self.stop_req = True
        self.client.cancel_all_goals()
        return TriggerResponse(success=True, message='Permintaan berhenti dikirim')

    # ---------- misi ----------
    def _launch(self, points, return_home, delay):
        with self.lock:
            if self.running:
                return False, 'Misi sedang berjalan'
            if not points:
                return False, 'Daftar titik patroli kosong'
            self.running = True
            self.stop_req = False
        th = threading.Thread(target=self._patrol, args=(list(points), return_home, delay))
        th.daemon = True
        th.start()
        return True, 'Patroli dimulai dengan %d titik' % len(points)

    def _say(self, text):
        rospy.loginfo('[mission] %s', text)
        self.status_pub.publish(String(data=text))

    def _set_initial_pose(self):
        m = PoseWithCovarianceStamped()
        m.header.frame_id = self.frame
        m.header.stamp = rospy.Time.now()
        m.pose.pose = make_pose(self.home['x'], self.home['y'], self.home.get('yaw', 0.0),
                                self.frame).pose
        m.pose.covariance[0] = 0.25
        m.pose.covariance[7] = 0.25
        m.pose.covariance[35] = 0.0685
        self.initpose_pub.publish(m)

    def _clear_costmaps(self):
        try:
            rospy.ServiceProxy('/move_base/clear_costmaps', Empty)()
        except rospy.ServiceException as e:
            rospy.logwarn('clear_costmaps gagal: %s', e)

    def _go_to(self, p):
        goal = MoveBaseGoal()
        last = 'NOT_STARTED'
        attempts = 0
        while attempts <= self.max_retries and not rospy.is_shutdown() and not self.stop_req:
            attempts += 1
            goal.target_pose = make_pose(p['x'], p['y'], p.get('yaw', 0.0), self.frame)
            self.client.send_goal(goal)
            if not self.client.wait_for_result(rospy.Duration(self.timeout)):
                self.client.cancel_goal()
                last = 'TIMEOUT'
            else:
                state = self.client.get_state()
                last = STATE_NAMES.get(state, str(state))
                if state == GoalStatus.SUCCEEDED:
                    return True, attempts, last
            self._say('Percobaan %d ke %s gagal (%s)' % (attempts, p.get('name'), last))
            self._clear_costmaps()
        return False, attempts, last

    def _patrol(self, points, return_home, delay):
        results = []
        t0 = time.time()
        try:
            if delay > 0:
                rospy.sleep(delay)
            self._say('Menunggu move_base...')
            if not self.client.wait_for_server(rospy.Duration(60.0)):
                self._say('GAGAL: server move_base tidak tersedia')
                return
            if self.publish_initial:
                self._set_initial_pose()
                rospy.sleep(2.0)

            seq = list(points)
            if return_home:
                h = dict(self.home)
                h.setdefault('name', 'HOME')
                h.setdefault('room', 'Titik awal')
                seq.append(h)

            for i, p in enumerate(seq, 1):
                if self.stop_req or rospy.is_shutdown():
                    break
                self._say('Menuju %s (%s) [%d/%d]' % (p.get('name'), p.get('room'), i, len(seq)))
                ts = time.time()
                ok, attempts, last = self._go_to(p)
                results.append({
                    'no': i, 'name': p.get('name'), 'room': p.get('room'),
                    'x': float(p['x']), 'y': float(p['y']), 'yaw': float(p.get('yaw', 0.0)),
                    'status': 'tercapai' if ok else 'tidak tercapai',
                    'detail': last, 'attempts': attempts,
                    'duration_s': round(time.time() - ts, 1)})
                self._say('%s: %s' % (p.get('name'), results[-1]['status']))
        finally:
            total = time.time() - t0
            self._write_results(results, total)
            n_ok = sum(1 for r in results if r['status'] == 'tercapai')
            self._say('Misi selesai: %d/%d titik tercapai, %.1f s' % (n_ok, len(results), total))
            self.running = False

    def _write_results(self, results, total):
        try:
            d = os.path.dirname(self.result_file)
            if d and not os.path.isdir(d):
                os.makedirs(d)
            with open(self.result_file, 'w') as f:
                yaml.safe_dump({'total_time_s': round(total, 1),
                                'danger_events': self.obstacle_events,
                                'points': results}, f, default_flow_style=False,
                               allow_unicode=True)
            rospy.loginfo('Hasil misi ditulis ke %s', self.result_file)
        except Exception as e:  # noqa
            rospy.logerr('Gagal menulis hasil: %s', e)


if __name__ == '__main__':
    rospy.init_node('mission_manager')
    MissionManager()
    rospy.spin()
