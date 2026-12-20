#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patrol_logger: publish /robot_path (nav_msgs/Path) dan /patrol_markers untuk RViz,
serta menyimpan metrik (jarak tempuh, durasi, jarak rintangan minimum) saat node berhenti."""
import math
import os

import rospy
import yaml
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from nav_msgs.msg import Path
from visualization_msgs.msg import Marker, MarkerArray

from eas_5022241028.msg import ObstacleStatus


class PatrolLogger(object):
    def __init__(self):
        self.min_step = float(rospy.get_param('~min_step', 0.05))
        self.metrics_file = os.path.expanduser(
            rospy.get_param('~metrics_file', '~/.ros/eas_metrics.yaml'))
        self.path = Path()
        self.path.header.frame_id = 'map'
        self.last = None
        self.dist = 0.0
        self.t_first = None
        self.t_last = None
        self.min_obs = float('inf')

        self.path_pub = rospy.Publisher('/robot_path', Path, queue_size=1, latch=True)
        self.marker_pub = rospy.Publisher('/patrol_markers', MarkerArray, queue_size=1, latch=True)
        rospy.Subscriber('/amcl_pose', PoseWithCovarianceStamped, self.on_pose, queue_size=10)
        rospy.Subscriber('/obstacle_status', ObstacleStatus, self.on_obs, queue_size=10)
        rospy.Timer(rospy.Duration(2.0), self.publish_markers)
        rospy.on_shutdown(self.save)

    def on_pose(self, msg):
        x, y = msg.pose.pose.position.x, msg.pose.pose.position.y
        t = msg.header.stamp.to_sec()
        if self.t_first is None:
            self.t_first = t
        self.t_last = t
        if self.last is None or math.hypot(x - self.last[0], y - self.last[1]) >= self.min_step:
            if self.last is not None:
                self.dist += math.hypot(x - self.last[0], y - self.last[1])
            self.last = (x, y)
            ps = PoseStamped()
            ps.header = msg.header
            ps.pose = msg.pose.pose
            self.path.poses.append(ps)
            self.path.header.stamp = msg.header.stamp
            self.path_pub.publish(self.path)

    def on_obs(self, msg):
        self.min_obs = min(self.min_obs, msg.distance)

    def publish_markers(self, _evt):
        pts = rospy.get_param('/mission_manager/patrol_points', [])
        home = rospy.get_param('/mission_manager/home', None)
        items = [(p.get('name', 'P'), p['x'], p['y'], (0.1, 0.5, 1.0)) for p in pts]
        if home:
            items.append(('HOME', home['x'], home['y'], (0.1, 0.9, 0.2)))
        arr = MarkerArray()
        for i, (name, x, y, col) in enumerate(items):
            for kind, mid, z, scale in ((Marker.SPHERE, 2 * i, 0.1, 0.25),
                                        (Marker.TEXT_VIEW_FACING, 2 * i + 1, 0.5, 0.3)):
                m = Marker()
                m.header.frame_id = 'map'
                m.ns = 'patrol'
                m.id = mid
                m.type = kind
                m.action = Marker.ADD
                m.pose.position.x, m.pose.position.y, m.pose.position.z = x, y, z
                m.pose.orientation.w = 1.0
                m.scale.x = m.scale.y = m.scale.z = scale
                m.color.r, m.color.g, m.color.b = col
                m.color.a = 1.0
                if kind == Marker.TEXT_VIEW_FACING:
                    m.text = name
                    m.color.r = m.color.g = m.color.b = 1.0
                arr.markers.append(m)
        self.marker_pub.publish(arr)

    def save(self):
        try:
            d = os.path.dirname(self.metrics_file)
            if d and not os.path.isdir(d):
                os.makedirs(d)
            elapsed = (self.t_last - self.t_first) if self.t_first is not None else 0.0
            with open(self.metrics_file, 'w') as f:
                yaml.safe_dump({'distance_m': round(self.dist, 2),
                                'duration_s': round(elapsed, 1),
                                'min_obstacle_distance_m':
                                    None if math.isinf(self.min_obs) else round(self.min_obs, 3),
                                'num_path_poses': len(self.path.poses)}, f)
        except Exception as e:  # noqa
            rospy.logerr('Gagal menyimpan metrik: %s', e)


if __name__ == '__main__':
    rospy.init_node('patrol_logger')
    PatrolLogger()
    rospy.spin()
