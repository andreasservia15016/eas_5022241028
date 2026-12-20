#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""safety_monitor: subscribe /scan, publish /obstacle_status (rintangan terdekat).

Node ini hanya MELAPORKAN status. Penghindaran rintangan dilakukan costmap + DWA di move_base.
"""
import math

import rospy
from sensor_msgs.msg import LaserScan

from eas_5022241028.msg import ObstacleStatus


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


class SafetyMonitor(object):
    def __init__(self):
        self.danger = float(rospy.get_param('~danger_distance', 0.25))
        self.warn = float(rospy.get_param('~warn_distance', 0.50))
        self.pub = rospy.Publisher('/obstacle_status', ObstacleStatus, queue_size=10)
        rospy.Subscriber('/scan', LaserScan, self.on_scan, queue_size=1)
        rospy.loginfo('safety_monitor siap (danger=%.2f m, warn=%.2f m)', self.danger, self.warn)

    def on_scan(self, scan):
        best_r, best_i = float('inf'), -1
        for i, r in enumerate(scan.ranges):
            if math.isnan(r) or math.isinf(r) or r < scan.range_min or r > scan.range_max:
                continue
            if r < best_r:
                best_r, best_i = r, i

        out = ObstacleStatus()
        out.header = scan.header
        if best_i < 0:                       # tidak ada pantulan valid
            out.distance = scan.range_max
            out.angle = 0.0
            out.level = ObstacleStatus.CLEAR
        else:
            out.distance = best_r
            out.angle = wrap(scan.angle_min + best_i * scan.angle_increment)
            if best_r < self.danger:
                out.level = ObstacleStatus.DANGER
            elif best_r < self.warn:
                out.level = ObstacleStatus.WARNING
            else:
                out.level = ObstacleStatus.CLEAR
        self.pub.publish(out)


if __name__ == '__main__':
    rospy.init_node('safety_monitor')
    SafetyMonitor()
    rospy.spin()
