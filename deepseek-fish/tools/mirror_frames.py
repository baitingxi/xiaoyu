# -*- coding: utf-8 -*-
"""给每档的每一张帧都生成朝左的镜像帧（xxx_L.png）。

打盹的过渡帧也要镜像，否则朝左时切到过渡帧会突然翻回正面。
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "tools"))

from prepare_fish import read_png, write_png      # noqa: E402

ASSETS = os.path.join(BASE, "assets")


def main():
    for name in sorted(os.listdir(ASSETS), key=lambda s: (len(s), s)):
        if not (name.startswith("s") and name[1:].isdigit()):
            continue
        d = os.path.join(ASSETS, name)
        for f in sorted(os.listdir(d)):
            if not f.endswith(".png") or f.endswith("_L.png"):
                continue
            src = os.path.join(d, f)
            w, h, px = read_png(src)
            mir = bytearray(len(px))
            for y in range(h):
                row = y * w * 4
                for x in range(w):
                    s = row + x * 4
                    t = row + (w - 1 - x) * 4
                    mir[t:t + 4] = px[s:s + 4]
            write_png(os.path.join(d, f[:-4] + "_L.png"), w, h, mir)
        print("%s 镜像完成" % name)
    return 0


if __name__ == "__main__":
    sys.exit(main())