# -*- coding: utf-8 -*-
"""打印出帧某个区域的像素，定位那块灰色。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf          # noqa: E402

path = os.path.join(pf.ASSETS, "s400", "fish_w1.png")
w, h, px = pf.read_png(path)
print("画布 %dx%d" % (w, h))
for y in range(250, 340, 12):
    row = []
    for x in range(160, 260, 12):
        o = (y * w + x) * 4
        row.append("%s|a%d" % (tuple(px[o:o + 3]), px[o + 3]))
    print("y=%3d  " % y, "  ".join(row))