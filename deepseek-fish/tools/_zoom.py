# -*- coding: utf-8 -*-
"""把某一帧铺到白底上放大看细节（检查灰边、投影、透明度）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf          # noqa: E402

size = sys.argv[1] if len(sys.argv) > 1 else "s400"
name = sys.argv[2] if len(sys.argv) > 2 else "fish_w1"
scale = int(sys.argv[3]) if len(sys.argv) > 3 else 3
y_from = float(sys.argv[4]) if len(sys.argv) > 4 else 0.55

path = os.path.join(pf.ASSETS, size, name + ".png")
w, h, px = pf.read_png(path)
out = bytearray(w * h * 4)
for o in range(0, w * h * 4, 4):
    a = px[o + 3] / 255.0
    for k in range(3):
        out[o + k] = int(px[o + k] * a + 255 * (1 - a))
    out[o + 3] = 255

y0 = int(h * y_from)
ch = h - y0
cut = bytearray(w * ch * 4)
cut[:] = out[y0 * w * 4:(y0 + ch) * w * 4]
tw, th = w * scale, ch * scale
big = pf.resize(w, ch, cut, tw, th)
dst = os.path.join(pf.BASE_DIR, "预览", "帧细节-%s-%s.png" % (size, name))
pf.write_png(dst, tw, th, big)
print(dst, tw, th)