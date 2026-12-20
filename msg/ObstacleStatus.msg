# Status rintangan terdekat hasil olahan /scan oleh safety_monitor
uint8 CLEAR=0       # tidak ada rintangan dalam jarak waspada
uint8 WARNING=1     # rintangan lebih dekat dari warn_distance
uint8 DANGER=2      # rintangan lebih dekat dari danger_distance

Header header       # stamp dan frame_id (base_scan) dari pesan /scan asal
float32 distance    # jarak rintangan terdekat [m]
float32 angle       # sudut rintangan terdekat pada frame base_scan [rad], 0 = depan, CCW positif
uint8 level         # CLEAR / WARNING / DANGER
