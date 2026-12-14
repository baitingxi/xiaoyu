# -*- coding: utf-8 -*-
"""合成一张「桌面上这条鱼长什么样」的预览图。

系统抓屏接口在这台机器上被挡住了（BitBlt / PrintWindow 桌面向窗口都失败，
窗口表面也只返回抠色后的黑色），所以预览用「人物素材 + 真实桌面截图」合成：
人物素材里的透明色（品红）会被窗口颜色键整块抠掉，合成时同样跳过品红，
因此合成结果和屏幕上看到的一致。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prepare_fish import read_png, write_png

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = (255, 0, 255)
SIZE = int(sys.argv[1]) if len(sys.argv) > 1 else 320


def main():
    fw, fh, fpx = read_png(os.path.join(BASE, "assets", "s%d" % SIZE, "fish.png"))
    bw, bh, bgpx = read_png(os.path.join(BASE, "预览", "_full.png"))

    ox, oy = 1345, 480
    cw, ch = min(fw + 60, bw - ox), min(fh + 80, bh - oy)
    out = bytearray(cw * ch * 4)
    for y in range(ch):
        s = ((y + oy) * bw + ox) * 4
        out[y * cw * 4:(y + 1) * cw * 4] = bgpx[s:s + cw * 4]
    for i in range(3, len(out), 4):
        out[i] = 255

    dx, dy = (cw - fw) // 2, ch - fh - 10
    for y in range(fh):
        for x in range(fw):
            o = (y * fw + x) * 4
            if (fpx[o], fpx[o + 1], fpx[o + 2]) == KEY:
                continue
            tx, ty = dx + x, dy + y
            if 0 <= tx < cw and 0 <= ty < ch:
                d = (ty * cw + tx) * 4
                out[d:d + 3] = fpx[o:o + 3]

    dst = os.path.join(BASE, "预览", "最新效果.png")
    write_png(dst, cw, ch, out)
    print("已生成", dst, cw, "x", ch)


if __name__ == "__main__":
    main()