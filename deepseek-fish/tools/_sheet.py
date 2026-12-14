# -*- coding: utf-8 -*-
"""把「站立 → 浅蹲 → 深蹲 → 睡着」四帧拼成一张过程图。

帧里的品红是窗口的透明色，拼到浅色底上时跳过它，效果和屏幕上一样。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf

BASE = pf.BASE_DIR
KEY = (255, 0, 255)
SIZE = int(os.environ.get("FISH_SHEET_SIZE", "400"))
NAMES = tuple(sys.argv[1:]) or ("fish", "fish_m1", "fish_m2", "fish_nap")
GAP = 18
BG = (243, 246, 250)


def main():
    tiles = []
    for n in NAMES:
        w, h, px = pf.read_png(os.path.join(BASE, "assets", "s%d" % SIZE, n + ".png"))
        tiles.append((w, h, px))
    tw = sum(t[0] for t in tiles) + GAP * (len(tiles) + 1)
    th = max(t[1] for t in tiles) + GAP * 2
    out = bytearray(tw * th * 4)
    for i in range(0, tw * th * 4, 4):
        out[i], out[i + 1], out[i + 2], out[i + 3] = BG[0], BG[1], BG[2], 255

    x0 = GAP
    for w, h, px in tiles:
        dx, dy = x0, th - GAP - h
        for y in range(h):
            for x in range(w):
                o = (y * w + x) * 4
                if (px[o], px[o + 1], px[o + 2]) == KEY:
                    continue
                d = ((dy + y) * tw + dx + x) * 4
                out[d], out[d + 1], out[d + 2] = px[o], px[o + 1], px[o + 2]
        x0 += w + GAP

    dst = os.path.join(BASE, "预览", "打盹-过程四帧.png")
    pf.write_png(dst, tw, th, out)
    print("%s %dx%d" % (dst, tw, th))


if __name__ == "__main__":
    main()