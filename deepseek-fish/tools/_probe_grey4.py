# -*- coding: utf-8 -*-
"""在源图里找 (159,149,158) 附近这种「灰腿色」到底存在不存在。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf          # noqa: E402

src = os.path.join(pf.ASSETS, "walk1_src.png")
w, h, px = pf.read_png(src)
print("源图 %dx%d" % (w, h))
hits = []
for o in range(0, w * h * 4, 4):
    r, g, b, a = px[o], px[o + 1], px[o + 2], px[o + 3]
    if a < 200:
        continue
    if abs(r - 159) < 14 and abs(g - 149) < 14 and abs(b - 158) < 14:
        i = o // 4
        hits.append((i % w, i // w, (r, g, b, a)))
print("命中 %d 个，前 8 个：" % len(hits))
for s in hits[:8]:
    print("   ", s)