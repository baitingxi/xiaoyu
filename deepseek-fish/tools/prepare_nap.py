# -*- coding: utf-8 -*-
"""把「蹲着打盹」那张图抠掉品红底，生成各档 fish_nap.png。

品红是故意选的：白裙子压在白底上会糊成一片，纯品红对比最大，抠得干净。
抠完再做一次去品红（despill），否则白裙边缘会留一圈紫边。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf

BASE_DIR = pf.BASE_DIR

# 蹲下 → 睡着这一段的三个关键姿势
# (源图, 输出文件名)
POSES = [
    ("mid1_src.png", "fish_m1"),     # 浅蹲、手臂往前伸
    ("mid2_src.png", "fish_m2"),     # 深蹲、手已经交叉搭膝上
    ("nap_src.png", "fish_nap"),     # 头埋进手臂
]

# 不按「总高度」缩放，而是让脑袋和站立帧一样大：
# 蹲姿画出来头占比更大，按高度缩会把头放大成一圈，切帧时看着一跳一跳。
HEAD_FRAC = 0.16        # 在人物高度 16% 这一行量头宽
# 生成出来的蹲姿头本身就画得比站立大一点，量出来的「头宽」又偏宽（这一行多半
# 量到的是头发），所以再乘一个手工系数把它压回和站立帧一致的大小。
CALIB = 0.86
W_RATIO = 0.94


def head_width(w, h, px, frac=HEAD_FRAC):
    """量一行最大连续不透明宽度，当作头宽（头发再宽也就这一带最宽）。

    已经出好的帧里，空白处被涂成了窗口透明色（品红）且 alpha 是 255，
    所以「不透明」要连品红一起排除，否则量出来就是整幅画布的宽度。
    """
    y = max(0, min(h - 1, int(h * frac)))
    run = best = 0
    for x in range(w):
        o = (y * w + x) * 4
        solid = (px[o + 3] > 40 and
                 not (px[o] > 235 and px[o + 1] < 70 and px[o + 2] > 235))
        if solid:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return max(1, best)


def key_magenta(w, h, px):
    """品红抠成透明，同时把边缘的紫红往白里拉，避免裙边发紫。"""
    for i in range(0, w * h * 4, 4):
        r, g, b, a = px[i], px[i + 1], px[i + 2], px[i + 3]
        if a == 0:
            continue
        m = min(r, b) - g                 # 品红程度：这张图标底 ≈105，白 ≈ 负数
        if m >= 78:
            px[i + 3] = 0
            continue
        if m > 18:                        # 半透明过渡带
            px[i + 3] = int(a * (1.0 - (m - 18) / 60.0))
            r = min(r, g + 34)
            b = min(b, g + 34)
        elif m > 5:                       # 很淡的紫边，直接压掉红蓝
            r = min(r, g + 10)
            b = min(b, g + 10)
        px[i], px[i + 1], px[i + 2] = r, g, b
    return px


def cut_pose(src_name):
    """抠品红、裁到人物边界，返回 (宽, 高, 像素)。"""
    path = os.path.join(pf.ASSETS, src_name)
    if not os.path.exists(path):
        raise SystemExit("找不到 %s" % path)
    w, h, px = pf.read_png(path)
    px = key_magenta(w, h, px)
    x1, y1, x2, y2 = pf.trim(w, h, px, thr=8)
    bw, bh = x2 - x1, y2 - y1
    cut = bytearray(bw * bh * 4)
    for y in range(bh):
        s = ((y + y1) * w + x1) * 4
        cut[y * bw * 4:(y + 1) * bw * 4] = px[s:s + bw * 4]
    return bw, bh, cut


def unflatten(w, h, px):
    """把「品红=透明」的成片还原成真透明，方便做叠化混合。"""
    out = bytearray(px)
    for o in range(0, w * h * 4, 4):
        if px[o] > 235 and px[o + 1] < 70 and px[o + 2] > 235:
            out[o + 3] = 0
    return out


def blend(w, h, a, b, t):
    """两张姿势叠化：t=0 全是 a，t=1 全是 b。切帧时靠它把硬跳变成过渡。"""
    out = bytearray(w * h * 4)
    for o in range(0, w * h * 4, 4):
        a1 = a[o + 3] / 255.0
        a2 = b[o + 3] / 255.0
        w1 = a1 * (1.0 - t)
        w2 = a2 * t
        s = w1 + w2
        if s <= 0.001:
            continue
        for k in range(3):
            out[o + k] = int((a[o + k] * w1 + b[o + k] * w2) / s)
        out[o + 3] = int(min(255.0, s * 255.0))
    return out


def compose(fw, fh, bw, bh, cut, k):
    """把姿势缩到 k 倍，居中、底边对齐，放进一张透明画布。"""
    tw, th = max(1, int(bw * k)), max(1, int(bh * k))
    small = pf.resize(bw, bh, cut, tw, th)
    canvas = bytearray(fw * fh * 4)
    ox = (fw - tw) // 2
    oy = fh - th - max(1, int(fh * 0.01))
    for y in range(th):
        src = (y * tw) * 4
        dst = ((y + oy) * fw + ox) * 4
        canvas[dst:dst + tw * 4] = small[src:src + tw * 4]
    return canvas, small, tw, th


def main():
    poses = []
    for name, out in POSES:
        bw, bh, cut = cut_pose(name)
        poses.append((name, out, bw, bh, cut, head_width(bw, bh, cut)))
        print("%s 裁到 %dx%d 头宽 %d" % (name, bw, bh, poses[-1][5]))

    for s in pf.LADDER:
        d = os.path.join(pf.ASSETS, "s%d" % s)
        if not os.path.isdir(d):
            continue
        fw, fh, fpx = pf.read_png(os.path.join(d, "fish.png"))
        tgt = head_width(fw, fh, fpx)      # 站立帧头宽，蹲姿都按它对齐
        stand = unflatten(fw, fh, fpx)

        canvases = []
        for name, out, bw, bh, cut, hw in poses:
            k = tgt / float(hw) * CALIB
            if max(bh * k, bw * k) > max(fh * 0.98, fw * W_RATIO):
                k = min(fh * 0.98 / bh, fw * W_RATIO / bw)
            canvas, small, tw, th = compose(fw, fh, bw, bh, cut, k)
            sharp = pf.sharpen(tw, th, small, 0.5 if s <= 280 else 0.35)
            # 把锐化后的姿势贴回画布
            canvas = bytearray(fw * fh * 4)
            ox, oy = (fw - tw) // 2, fh - th - max(1, int(fh * 0.01))
            for y in range(th):
                src = (y * tw) * 4
                dst = ((y + oy) * fw + ox) * 4
                canvas[dst:dst + tw * 4] = sharp[src:src + tw * 4]
            canvases.append((out, canvas))

            flat = bytearray(canvas)
            pf.harden(fw, fh, flat, 110)
            pf.flatten_key(fw, fh, flat)
            pf.write_png(os.path.join(d, out + ".png"), fw, fh, flat)

        # 过渡靠 ui.py 里已有的挤压帧（fish_sq1/sq2）来串，不再做叠化：
        # 两张不同姿势叠在一起会变成半透明重影，看着更像穿模，不像动作。
        print("s%d 三张姿势都出了（站立头宽 %d）" % (s, tgt))


if __name__ == "__main__":
    main()