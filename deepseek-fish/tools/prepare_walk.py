# -*- coding: utf-8 -*-
"""把三张「朝左走路」的图抠掉品红底，生成各档 fish_w1 / w2 / w3。

走路帧不按头宽对齐，而按「整个人和站立帧一样高」对齐：
迈步时头的位置会上下动，按头宽缩反而让腿长对不上，落地像在飘。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf          # noqa: E402
from prepare_nap import compose   # noqa: E402


def key_magenta(w, h, px):
    """品红抠图（阈值比打盹那版更谨慎）。

    皮肤这类暖色 b 只比 g 高一点点（m≈9），用打盹那版的 m>5 就压红蓝，
    大腿会整块变成灰的。这里只在明显偏品红的地方动手。
    """
    for i in range(0, w * h * 4, 4):
        r, g, b, a = px[i], px[i + 1], px[i + 2], px[i + 3]
        if a == 0:
            continue
        m = min(r, b) - g
        if m >= 70:
            px[i + 3] = 0
            continue
        if m >= 45:                       # 边缘半透明过渡带
            px[i + 3] = int(a * (1.0 - (m - 45) / 25.0))
            r = min(r, g + 40)
            b = min(b, g + 40)
        elif m >= 28:                     # 很淡的紫边
            r = min(r, g + 22)
            b = min(b, g + 22)
        px[i], px[i + 1], px[i + 2] = r, g, b
    return px

BASE_DIR = pf.BASE_DIR
ASSETS = pf.ASSETS

POSES = [
    ("walka_src.png", "fish_w1"),    # 左腿在前、落地
    ("walkp1_src.png", "fish_w2"),   # 右脚抬起经过
    ("walkb_src.png", "fish_w3"),    # 右腿在前、落地
    ("walkp2_src.png", "fish_w4"),   # 左脚抬起经过
]

HEIGHT_RATIO = 0.985        # 走路姿势撑满站立帧的内容高度


def is_magenta(r, g, b):
    return r > 225 and b > 225 and g < 90


def is_shadow(r, g, b):
    """生成图自带的灰色投影：接近中性灰、亮度中等、不带蓝调。"""
    mx, mn = max(r, g, b), min(r, g, b)
    luma = (r * 299 + g * 587 + b * 114) // 1000
    return (mx - mn) <= 22 and 62 <= luma <= 206 and (b - r) < 14


def kill_shadow(w, h, px):
    """从四边灌水，把跟背景连着的灰投影吃掉（白裙、皮肤、深色鞋都在阈值外）。"""
    seen = bytearray(w * h)
    stack = []
    for x in range(w):
        stack.append((x, 0))
        stack.append((x, h - 1))
    for y in range(h):
        stack.append((0, y))
        stack.append((w - 1, y))
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h:
            continue
        idx = y * w + x
        if seen[idx]:
            continue
        seen[idx] = 1
        o = idx * 4
        if px[o + 3] < 8:
            stack.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
            continue
        if not is_shadow(px[o], px[o + 1], px[o + 2]):
            continue
        px[o + 3] = 0                     # 投影也当背景削掉
        stack.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return px


def content_box(w, h, px):
    """不算品红的包围盒（站立帧里空白处被涂成品红、alpha 是 255）。"""
    x1, y1, x2, y2 = w, h, -1, -1
    for y in range(h):
        row = y * w * 4
        for x in range(w):
            o = row + x * 4
            if px[o + 3] < 8:
                continue
            if is_magenta(px[o], px[o + 1], px[o + 2]):
                continue
            if x < x1:
                x1 = x
            if x > x2:
                x2 = x
            if y < y1:
                y1 = y
            if y > y2:
                y2 = y
    if x2 < 0:
        return 0, 0, w, h
    return x1, y1, x2 + 1, y2 + 1


def cut_pose(src_name):
    """抠品红 + 削掉灰色投影 + 裁到人物边界。"""
    path = os.path.join(ASSETS, src_name)
    if not os.path.exists(path):
        raise SystemExit("找不到 %s" % path)
    w, h, px = pf.read_png(path)
    px = key_magenta(w, h, px)
    px = kill_shadow(w, h, px)
    x1, y1, x2, y2 = pf.trim(w, h, px, thr=8)
    bw, bh = x2 - x1, y2 - y1
    cut = bytearray(bw * bh * 4)
    for y in range(bh):
        s = ((y + y1) * w + x1) * 4
        cut[y * bw * 4:(y + 1) * bw * 4] = px[s:s + bw * 4]
    return bw, bh, cut


def main():
    poses = []
    for src, out in POSES:
        bw, bh, cut = cut_pose(src)
        poses.append((src, out, bw, bh, cut))
        print("%s 裁到 %dx%d" % (src, bw, bh))

    for s in pf.LADDER:
        d = os.path.join(ASSETS, "s%d" % s)
        if not os.path.isdir(d):
            continue
        fw, fh, fpx = pf.read_png(os.path.join(d, "fish.png"))
        cx1, cy1, cx2, cy2 = content_box(fw, fh, fpx)
        stand_h = cy2 - cy1                    # 站立帧人物实际高度
        if stand_h <= 0:
            stand_h = int(fh * 0.92)

        for src, out, bw, bh, cut in poses:
            k = stand_h * HEIGHT_RATIO / float(bh)
            if bw * k > fw * 0.98:             # 别顶到画布边上
                k = fw * 0.98 / bw
            _canvas, small, tw, th = compose(fw, fh, bw, bh, cut, k)
            sharp = pf.sharpen(tw, th, small, 0.5 if s <= 280 else 0.35)
            canvas = bytearray(fw * fh * 4)
            ox, oy = (fw - tw) // 2, fh - th - max(1, int(fh * 0.01))
            for y in range(th):
                srco = (y * tw) * 4
                dsto = ((y + oy) * fw + ox) * 4
                canvas[dsto:dsto + tw * 4] = sharp[srco:srco + tw * 4]
            flat = bytearray(canvas)
            pf.harden(fw, fh, flat, 110)
            pf.flatten_key(fw, fh, flat)
            pf.write_png(os.path.join(d, out + ".png"), fw, fh, flat)
        print("s%d 三张走路帧已出（站立人物高 %d）" % (s, stand_h))


if __name__ == "__main__":
    main()
