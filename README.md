# eas_5022241028 — Robot Patroli Otonom TurtleBot3 (EAS Sistem Robot Otonom, ITS 2026)

Navigasi otonom TurtleBot3 Burger di dunia `turtlebot3_house` (Gazebo, ROS 1 Noetic):
robot mengunjungi titik patroli secara berurutan, menghindari rintangan, lalu kembali ke titik awal.

- Nama / NRP : Andreas Agung Servia Pintarta / 5022241028
- Video demo : __LINK_YOUTUBE__
- Rosbag     : __LINK_CLOUD__

## Prasyarat
Ubuntu 20.04, ROS Noetic (desktop-full), Gazebo.

    sudo apt install ros-noetic-turtlebot3 ros-noetic-turtlebot3-simulations \
      ros-noetic-turtlebot3-navigation ros-noetic-turtlebot3-slam ros-noetic-gmapping \
      ros-noetic-navigation ros-noetic-map-server ros-noetic-amcl \
      python3-numpy python3-yaml python3-matplotlib python3-pil
    echo "export TURTLEBOT3_MODEL=burger" >> ~/.bashrc

## Instalasi
    mkdir -p ~/catkin_ws/src && cd ~/catkin_ws/src
    git clone https://github.com/andreasservia15016/eas_5022241028.git
    cd ~/catkin_ws && catkin_make && source devel/setup.bash

## Menjalankan misi patroli
Terminal 1 (Gazebo):

    export TURTLEBOT3_MODEL=burger
    roslaunch turtlebot3_gazebo turtlebot3_house.launch

Terminal 2 (lokalisasi + navigasi + node misi + RViz, satu perintah):

    roslaunch eas_5022241028 eas_patrol.launch

Opsi: `auto_start:=false` (mulai manual), `record:=true` (rekam `bags/mission.bag`),
`with_gazebo:=true` (jalankan Gazebo sekaligus), `open_rviz:=false`.

Mulai misi manual / ubah titik tanpa mengubah kode:

    rosservice call /start_patrol "{points: [], skip_return_home: false}"   # pakai config/patrol_points.yaml
    rosservice call /stop_patrol

Titik patroli ada di `config/patrol_points.yaml` (frame `map`, meter/radian).

## Pemetaan (sudah ada di maps/)
    bash tools/run_mapping.sh 1   # Gazebo
    bash tools/run_mapping.sh 2   # gmapping
    bash tools/run_mapping.sh 3   # rosbag record
    bash tools/run_mapping.sh 4   # teleop
    bash tools/run_mapping.sh 5   # map_saver

## Analisis pose (Soal 5)
    python3 scripts/pose_analysis.py --bag bags/mission.bag --map maps/map.yaml

## Struktur
    scripts/  mission_manager.py  safety_monitor.py  patrol_logger.py  pose_analysis.py
    msg/      ObstacleStatus.msg
    srv/      StartPatrol.srv
    launch/   eas_patrol.launch
    config/   patrol_points.yaml  nav_overrides.yaml
    maps/     map.pgm  map.yaml
    results/  hasil misi, statistik, tabel
    figures/  gambar untuk laporan

## Node, topic, service, action
| Node | Subscribe | Publish | Service / Action |
|------|-----------|---------|------------------|
| mission_manager | /obstacle_status | /patrol_status, /initialpose | srv: /start_patrol, /stop_patrol; action client: /move_base |
| safety_monitor  | /scan | /obstacle_status | – |
| patrol_logger   | /amcl_pose, /obstacle_status | /robot_path, /patrol_markers | – |

## Penggunaan AI
Antigravity (agen AI) dipakai untuk membantu menulis kode node ROS, skrip analisis, dan menyusun draf laporan. Seluruh kode dijalankan dan diuji pada simulasi Gazebo; seluruh angka dan gambar berasal dari hasil eksekusi aktual pada `mapping.bag`, `mission.bag`, dan log sistem.
