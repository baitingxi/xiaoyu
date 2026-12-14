# -*- coding: utf-8 -*-
"""数一数「中性灰」像素：源图里有几个、出帧里有几个，并给出样例坐标。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf          # noqa: E402


def scan(path, label):
    w, h, px = pf.read_png(path)
    grey = []
    for o in range(0, w * h * 4, 4):
        if px[o + 3] < 200:
            continue
        r, g, b = px[o], px[o + 1], px[o + 2]
        mx, mn = max(r, g, b), min(r, g, b)
        if mx - mn <= 12 and 110 <= (r + g + b) / 3 <= 205:
            i = o // 4
            grey.append((i % w, i // w, (r, g, b)))
    print("%s 灰色像素 %d 个" % (label, len(grey)))
    for s in grey[:6]:
        print("   ", s)
    return grey


scan(os.path.join(pf.ASSETS, "walk1_src.png"), "源图")
scan(os.path.join(pf.ASSETS, "s400", "fish_w1.png"), "s400 帧")