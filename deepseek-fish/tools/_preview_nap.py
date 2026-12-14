# -*- coding: utf-8 -*-
"""打盹效果预览：真实桌面截图 + 蹲姿帧 + 小 z，按窗口实际几何合成。

分层窗口在这台机器上抓不到，所以照旧用「截图打底、素材贴上去」的办法，
贴的位置和 ui.py 里算的一模一样（底边留 30 逻辑像素，z 从头顶往上飘）。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf

BASE = pf.BASE_DIR
KEY = (255, 0, 255)
SC = 1.5
Z = ((0, 0), (1, 0), (2, 0), (3, 0), (4, 0),
     (3, 1), (2, 2), (1, 3),
     (0, 4), (1, 4), (2, 4), (3, 4), (4, 4))
ZC = ((143, 176, 206), (174, 198, 220), (203, 219, 233))


def px(v):
    return int(round(v * SC))


def nearest(v, ladder=pf.LADDER):
    return min(ladder, key=lambda s: abs(s - v))


def main():
    cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
    size = nearest(cfg.get("fish_size", 240))
    disp = nearest(size * SC)
    W = max(px(340), disp + px(100))
    H = disp + max(px(130), int(disp * 0.58))
    fish_y = H - px(30)

    fw, fh, fpx = pf.read_png(os.path.join(BASE, "assets", "s%d" % disp,
                                           "fish_nap.png"))
    bw, bh, bgpx = pf.read_png(os.path.join(BASE, "预览", "_full.png"))
    wx, wy = cfg["position"]
    wx, wy = int(wx), int(wy)

    cw, ch = min(W, bw - wx), min(H, bh - wy)
    out = bytearray(cw * ch * 4)
    for y in range(ch):
        s = ((y + wy) * bw + wx) * 4
        out[y * cw * 4:(y + 1) * cw * 4] = bgpx[s:s + cw * 4]
    for i in range(3, len(out), 4):
        out[i] = 255

    def put(x, y, rgb):
        if 0 <= x < cw and 0 <= y < ch:
            d = (y * cw + x) * 4
            out[d], out[d + 1], out[d + 2] = rgb

    # 人物：底边对齐 fish_y，水平居中
    dx, dy = (cw - fw) // 2, fish_y - fh
    for y in range(fh):
        for x in range(fw):
            o = (y * fw + x) * 4
            if (fpx[o], fpx[o + 1], fpx[o + 2]) == KEY:
                continue
            put(dx + x, dy + y, (fpx[o], fpx[o + 1], fpx[o + 2]))

    # 三个 z：越往上越淡，位置按 ui.py 的算法
    cell = max(2, int(round(px(1))))
    step = cell * 2
    top = fish_y - int(disp * 0.80)
    for k, (ddx, ddy) in enumerate(((0, 0), (px(4), -px(14)), (px(8), -px(28)))):
        bx = cw // 2 - px(8) + ddx
        by = top + ddy
        stage = min(2, k)
        for cx, cy in Z:
            for yy in range(cell):
                for xx in range(cell):
                    put(bx + cx * step + xx, by + cy * step + yy, ZC[stage])
        for cy in range(cell * 5 + cell):   # 最后一个 z 再淡一档
            pass
    # 再补两个更淡的（模拟飘散）
    for ddy in (-px(40), -px(52)):
        bx, by = cw // 2 - px(4), top + ddy
        for cx, cy in Z:
            for yy in range(cell):
                for xx in range(cell):
                    put(bx + cx * step + xx, by + cy * step + yy, (228, 237, 245))

    dst = os.path.join(BASE, "预览", "打盹-预览.png")
    pf.write_png(dst, cw, ch, out)
    print("size=%d disp=%d W=%d H=%d -> %s" % (size, disp, W, H, dst))


if __name__ == "__main__":
    main()