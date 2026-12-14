# -*- coding: utf-8 -*-
"""扫源图小腿那几行的颜色，看看有没有 alpha 不满 / 颜色发灰。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf          # noqa: E402

src = os.path.join(pf.ASSETS, "walk1_src.png")
w, h, px = pf.read_png(src)
for y in (1450, 1500, 1550):
    print("y=%d" % y)
    for x in range(700, 1010, 30):
        o = (y * w + x) * 4
        print("   x=%4d %s a=%d" % (x, tuple(px[o:o + 3]), px[o + 3]))
print("--- 全图 alpha 分布 ---")
import collections
c = collections.Counter(px[o] for o in range(3, w * h * 4, 4 * 7))
print(sorted(c.items())[:12])