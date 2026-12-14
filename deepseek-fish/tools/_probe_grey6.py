# -*- coding: utf-8 -*-
"""沿着处理链一步步看那条腿的颜色，找出变灰的那一步。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf            # noqa: E402
import prepare_walk as pw            # noqa: E402

src = os.path.join(pf.ASSETS, "walk1_src.png")
w, h, px = pf.read_png(src)


def show(tag, w, h, px, x, y):
    o = (y * w + x) * 4
    print("%-16s (%d,%d) = %s" % (tag, x, y, tuple(px[o:o + 4])))


# 先在源图里找那条「灰腿」：帧里灰阶 ≈159,149,158 的区域对应源图哪块？
# 直接扫源图中最像灰腿的位置（暖度最低的肤色）
best = None
for y in range(1200, 1700, 2):
    for x in range(400, 800, 2):
        o = (y * w + x) * 4
        r, g, b = px[o], px[o + 1], px[o + 2]
        if not (120 < (r + g + b) / 3 < 210):
            continue
        if max(r, g, b) - min(r, g, b) > 6:
            continue
        best = (x, y, (r, g, b))
        break
    if best:
        break
print("源图里第一块近中性灰在", best)

k = pw.key_magenta(w, h, bytearray(px))
show("抠品红", w, h, k, 577, 1367)

s = pw.kill_shadow(w, h, bytearray(k))
show("削投影", w, h, s, 577, 1367)

bw, bh, cut = pw.cut_pose("walk1_src.png")
print("裁完 %dx%d" % (bw, bh))
show("裁剪后", bw, bh, cut, 577 - 250 if bw > 577 else 100, 400)

# 缩到 400 档再贴进画布
fw, fh, fpx = pf.read_png(os.path.join(pf.ASSETS, "s400", "fish.png"))
cx1, cy1, cx2, cy2 = pw.content_box(fw, fh, fpx)
stand_h = cy2 - cy1
k2 = stand_h * pw.HEIGHT_RATIO / float(bh)
_c, small, tw, th = pw.compose(fw, fh, bw, bh, cut, k2)
print("缩放后 %dx%d，k=%.4f" % (tw, th, k2))
show("缩放后", tw, th, small, tw // 2, int(th * 0.78))