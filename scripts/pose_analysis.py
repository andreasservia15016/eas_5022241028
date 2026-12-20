#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Analisis Soal 5 dari mission.bag.

Keluaran (folder --out, default results/ dan figures/):
  results/yaw_table_odom.csv|md    perbandingan yaw manual vs tf.transformations (/odom)
  results/yaw_table_amcl.csv|md    idem untuk /amcl_pose
  results/pose_stats.txt           selisih posisi/yaw odom vs amcl
  figures/trajectory.png           lintasan /odom & /amcl_pose + panah theta di atas peta
  figures/map_odom_offset.png      transformasi map->odom terhadap waktu (koreksi AMCL)
Pakai: rosrun eas_5022241028 pose_analysis.py --bag bags/mission.bag --map maps/map.yaml
"""
import argparse
import csv
import math
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import rosbag
import yaml
from PIL import Image
from tf.transformations import euler_from_quaternion


def yaw_manual(x, y, z, w):
    """theta = atan2(2(wz + xy), 1 - 2(y^2 + z^2)); untuk gerak planar: atan2(2wz, 1 - 2z^2)."""
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def read_poses(bag, topic):
    rows = []
    for _, m, t in bag.read_messages(topics=[topic]):
        p = m.pose.pose
        o = p.orientation
        rows.append((m.header.stamp.to_sec() or t.to_sec(), p.position.x, p.position.y,
                     o.x, o.y, o.z, o.w))
    return np.array(rows)


def read_map_odom(bag):
    rows = []
    for _, m, _t in bag.read_messages(topics=['/tf']):
        for tr in m.transforms:
            if tr.header.frame_id == 'map' and tr.child_frame_id == 'odom':
                q = tr.transform.rotation
                rows.append((tr.header.stamp.to_sec(), tr.transform.translation.x,
                             tr.transform.translation.y, yaw_manual(q.x, q.y, q.z, q.w)))
    return np.array(rows)


def yaw_table(arr, n, label, out_prefix):
    idx = np.linspace(0, len(arr) - 1, n).astype(int)
    t0 = arr[0, 0]
    rows = []
    for i in idx:
        t, x, y, qx, qy, qz, qw = arr[i]
        th_m = yaw_manual(qx, qy, qz, qw)
        th_t = euler_from_quaternion([qx, qy, qz, qw])[2]
        rows.append((t - t0, qz, qw, th_m, th_t, abs(th_m - th_t)))
    with open(out_prefix + '.csv', 'w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(['t_s', 'qz', 'qw', 'theta_manual_rad', 'theta_tf_rad', 'selisih'])
        wr.writerows(rows)
    with open(out_prefix + '.md', 'w') as f:
        f.write('| Waktu (s) | qz | qw | θ manual (rad) | θ tf (rad) | Selisih |\n|---|---|---|---|---|---|\n')
        for r in rows:
            f.write('| %.2f | %.5f | %.5f | %.6f | %.6f | %.2e |\n' % r)
    print('[%s] %d sampel, selisih maks = %.2e rad' % (label, n, max(r[5] for r in rows)))


def load_map(yml):
    with open(yml) as f:
        m = yaml.safe_load(f)
    img = np.array(Image.open(os.path.join(os.path.dirname(yml), m['image'])).convert('L'))
    res = float(m['resolution'])
    ox, oy = float(m['origin'][0]), float(m['origin'][1])
    h, w = img.shape
    return img, [ox, ox + w * res, oy, oy + h * res]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bag', default='bags/mission.bag')
    ap.add_argument('--map', default='maps/map.yaml')
    ap.add_argument('--res-dir', default='results')
    ap.add_argument('--fig-dir', default='figures')
    ap.add_argument('--samples', type=int, default=5)
    a = ap.parse_args()
    os.makedirs(a.res_dir, exist_ok=True)
    os.makedirs(a.fig_dir, exist_ok=True)

    with rosbag.Bag(a.bag) as bag:
        odom = read_poses(bag, '/odom')
        amcl = read_poses(bag, '/amcl_pose')
        mo = read_map_odom(bag)
    assert len(odom) > 3 and len(amcl) > 3, 'topic /odom atau /amcl_pose kosong di bag'

    # ---- 5a: tabel yaw ----
    yaw_table(odom, a.samples, '/odom', os.path.join(a.res_dir, 'yaw_table_odom'))
    yaw_table(amcl, a.samples, '/amcl_pose', os.path.join(a.res_dir, 'yaw_table_amcl'))

    # ---- 5b: lintasan ----
    th_o = np.unwrap([yaw_manual(*r[3:7]) for r in odom])
    th_a = np.unwrap([yaw_manual(*r[3:7]) for r in amcl])
    t_o, x_o, y_o = odom[:, 0], odom[:, 1], odom[:, 2]
    t_a, x_a, y_a = amcl[:, 0], amcl[:, 1], amcl[:, 2]

    # odom diinterpolasi ke waktu AMCL untuk statistik selisih
    xo_i, yo_i = np.interp(t_a, t_o, x_o), np.interp(t_a, t_o, y_o)
    tho_i = np.interp(t_a, t_o, th_o)
    dpos = np.hypot(xo_i - x_a, yo_i - y_a)
    dyaw = wrap(tho_i - th_a)
    with open(os.path.join(a.res_dir, 'pose_stats.txt'), 'w') as f:
        f.write('Jumlah sampel /odom      : %d\n' % len(odom))
        f.write('Jumlah sampel /amcl_pose : %d\n' % len(amcl))
        f.write('Selisih posisi odom-amcl : rata2 %.3f m, maks %.3f m, RMSE %.3f m\n' %
                (dpos.mean(), dpos.max(), np.sqrt((dpos ** 2).mean())))
        f.write('Selisih yaw   odom-amcl  : rata2 %.3f rad, maks %.3f rad\n' %
                (np.abs(dyaw).mean(), np.abs(dyaw).max()))
        f.write('Panjang lintasan odom    : %.2f m\n' % np.hypot(np.diff(x_o), np.diff(y_o)).sum())
        f.write('Panjang lintasan amcl    : %.2f m\n' % np.hypot(np.diff(x_a), np.diff(y_a)).sum())
        if len(mo):
            f.write('map->odom: translasi akhir (%.3f, %.3f) m, yaw akhir %.3f rad; '
                    'translasi maks %.3f m\n' % (mo[-1, 1], mo[-1, 2], mo[-1, 3],
                                                 np.hypot(mo[:, 1], mo[:, 2]).max()))
    print(open(os.path.join(a.res_dir, 'pose_stats.txt')).read())

    img, extent = load_map(a.map)
    fig, ax = plt.subplots(figsize=(10, 8), dpi=150)
    ax.imshow(img, cmap='gray', origin='upper', extent=extent)
    ax.plot(x_o, y_o, '-', color='tab:orange', lw=1.6, label='/odom (frame odom)')
    ax.plot(x_a, y_a, '-', color='tab:blue', lw=1.6, label='/amcl_pose (frame map)')
    k_o, k_a = max(len(odom) // 25, 1), max(len(amcl) // 25, 1)
    ax.quiver(x_o[::k_o], y_o[::k_o], np.cos(th_o[::k_o]), np.sin(th_o[::k_o]), angles='xy',
              scale_units='xy', scale=3.5, color='tab:orange', width=0.003)
    ax.quiver(x_a[::k_a], y_a[::k_a], np.cos(th_a[::k_a]), np.sin(th_a[::k_a]), angles='xy',
              scale_units='xy', scale=3.5, color='tab:blue', width=0.003)
    ax.plot(x_a[0], y_a[0], 'go', ms=9, label='awal')
    ax.plot(x_a[-1], y_a[-1], 'rs', ms=9, label='akhir')
    allx, ally = np.r_[x_o, x_a], np.r_[y_o, y_a]
    ax.set_xlim(allx.min() - 1.5, allx.max() + 1.5)
    ax.set_ylim(ally.min() - 1.5, ally.max() + 1.5)
    ax.set_aspect('equal')
    ax.set_xlabel('x [m]')
    ax.set_ylabel('y [m]')
    ax.set_title('Lintasan /odom vs /amcl_pose (panah = arah θ)')
    ax.legend(loc='best')
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(os.path.join(a.fig_dir, 'trajectory.png'))
    plt.close(fig)

    if len(mo):
        fig, axs = plt.subplots(2, 1, figsize=(9, 5), dpi=150, sharex=True)
        tt = mo[:, 0] - mo[0, 0]
        axs[0].plot(tt, mo[:, 1], label='tx')
        axs[0].plot(tt, mo[:, 2], label='ty')
        axs[0].set_ylabel('translasi map→odom [m]')
        axs[0].legend()
        axs[1].plot(tt, np.unwrap(mo[:, 3]), color='tab:green')
        axs[1].set_ylabel('yaw map→odom [rad]')
        axs[1].set_xlabel('waktu [s]')
        fig.suptitle('Koreksi AMCL: transformasi map→odom', y=0.98)
        fig.tight_layout(rect=[0, 0, 1, 0.95])
        fig.savefig(os.path.join(a.fig_dir, 'map_odom_offset.png'))
        plt.close(fig)
    print('selesai.')


if __name__ == '__main__':
    main()
