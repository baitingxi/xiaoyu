# -*- coding: utf-8 -*-
"""对比源图和出帧在同一位置的像素，查灰色是哪一步弄出来的。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf          # noqa: E402
import prepare_walk as pw          # noqa: E402
from prepare_nap import key_magenta  # noqa: E402

src = os.path.join(pf.ASSETS, "walk1_src.png")
w, h, px = pf.read_png(src)
pts = [(814, 1500), (820, 1520), (830, 1490), (800, 1480)]
print("== 源图 ==")
for x, y in pts:
    o = (y * w + x) * 4
    print("  (%4d,%4d) = %s" % (x, y, tuple(px[o:o + 4])))

k = key_magenta(w, h, bytearray(px))
print("== 抠品红后 ==")
for x, y in pts:
    o = (y * w + x) * 4
    print("  (%4d,%4d) = %s" % (x, y, tuple(k[o:o + 4])))

s = pw.kill_shadow(w, h, bytearray(k))
print("== 削投影后 ==")
for x, y in pts:
    o = (y * w + x) * 4
    print("  (%4d,%4d) = %s" % (x, y, tuple(s[o:o + 4])))