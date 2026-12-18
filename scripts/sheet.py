#!/usr/bin/env python3
"""接觸表：每隔幾秒抽一格、標上秒數拼成一張圖，用眼睛確認立繪位置、字幕列、轉場。

用法: python3 sheet.py <片段.mp4> [--from 4] [--to 34] [--step 2] [--crop y1:y2:x1:x2] [--cols 2] [--width 480]
輸出 <片段.mp4>.jpg。挑剪點、量裁切框之前先看這張，不要憑一張截圖猜。
"""
import argparse
import cv2, numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('clip')
ap.add_argument('--from', dest='a', type=float, default=4)
ap.add_argument('--to', dest='b', type=float, default=34)
ap.add_argument('--step', type=float, default=2)
ap.add_argument('--crop', default=None)
ap.add_argument('--cols', type=int, default=2)
ap.add_argument('--width', type=int, default=480)
o = ap.parse_args()
v = cv2.VideoCapture(o.clip)
tiles, t = [], o.a
while t <= o.b:
    v.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, f = v.read()
    if not ok:
        break
    if o.crop:
        y1, y2, x1, x2 = map(int, o.crop.split(':'))
        f = f[y1:y2, x1:x2]
    f = cv2.resize(f, (o.width, int(f.shape[0] * o.width / f.shape[1])))
    cv2.putText(f, f'{t:g}', (4, 28), 0, .8, (0, 255, 255), 2)
    tiles.append(f)
    t += o.step
while len(tiles) % o.cols:
    tiles.append(np.zeros_like(tiles[0]))
rows = [np.hstack(tiles[i:i + o.cols]) for i in range(0, len(tiles), o.cols)]
cv2.imwrite(o.clip + '.jpg', np.vstack(rows))
print(o.clip + '.jpg', len(tiles), 'frames')
