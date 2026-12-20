#!/usr/bin/env bash
# Pemakaian: bash tools/run_mapping.sh <1|2|3|4|5>   (buka 1 terminal per langkah)
export TURTLEBOT3_MODEL=burger
source /opt/ros/noetic/setup.bash
source "$HOME/catkin_ws/devel/setup.bash"
PKG_DIR="$(cd "$(dirname "$0")/.." && pwd)"
case "$1" in
  1) roslaunch turtlebot3_gazebo turtlebot3_house.launch ;;
  2) roslaunch turtlebot3_slam turtlebot3_slam.launch slam_methods:=gmapping ;;
  3) rosbag record -O "$PKG_DIR/bags/mapping.bag" /scan /odom /tf /tf_static ;;
  4) roslaunch turtlebot3_teleop turtlebot3_teleop_key.launch ;;
  5) rosrun map_server map_saver -f "$PKG_DIR/maps/map" ;;
  *) echo "pilih 1..5"; exit 1 ;;
esac
