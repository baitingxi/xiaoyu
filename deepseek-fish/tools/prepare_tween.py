# -*- coding: utf-8 -*-
"""给「蹲下 → 睡着」这段生成 15 帧里的过渡帧。

做法是把相邻两个关键姿势按比例叠化（t 越小越像前一张）。静态看会有轻微
重影，但在 40ms 一帧的速度下会被当成动态模糊，比硬切顺很多。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prepare_fish as pf
from prepare_nap import unflatten, blend

BASE = pf.BASE_DIR

# (前一张, 后一张, 裁出的过渡帧名, 叠化比例列表)
GAPS = [
    ("fish", "fish_sq1", "fish_x", (0.25, 0.5, 0.75)),
    ("fish_sq1", "fish_m1", "fish_sq1_x", (0.35, 0.7)),
    ("fish_m1", "fish_m2", "fish_m1_x", (0.35, 0.7)),
    ("fish_m2", "fish_nap", "fish_m2_x", (0.3, 0.6, 0.85)),
]


def load_on(d, name, tw, th):
    """读一张帧，统一放进 tw×th 的画布：水平居中、底边对齐。

    挤压帧（fish_sq1 等）的画布尺寸跟站立帧不一样，运行时是靠 anchor="s"
    底边对齐画的，这里用同样的规则贴好，叠化才不会错位。
    """
    w, h, px = pf.read_png(os.path.join(d, name + ".png"))
    px = unflatten(w, h, px)
    if (w, h) == (tw, th):
        return px
    out = bytearray(tw * th * 4)
    ox, oy = (tw - w) // 2, th - h
    for y in range(h):
        s = y * w * 4
        dst = ((y + oy) * tw + ox) * 4
        out[dst:dst + w * 4] = px[s:s + w * 4]
    return out


def main():
    for name in sorted(os.listdir(pf.ASSETS), key=lambda s: (len(s), s)):
        if not (name.startswith("s") and name[1:].isdigit()):
            continue
        d = os.path.join(pf.ASSETS, name)
        tw, th, _ = pf.read_png(os.path.join(d, "fish.png"))
        cache = {}
        for a, b, out, ts in GAPS:
            for k in (a, b):
                if k not in cache:
                    cache[k] = load_on(d, k, tw, th)
            pa, pb = cache[a], cache[b]
            for i, t in enumerate(ts, start=1):
                mixed = blend(tw, th, pa, pb, t)
                pf.harden(tw, th, mixed, 110)
                pf.flatten_key(tw, th, mixed)
                pf.write_png(os.path.join(d, "%s%d.png" % (out, i)), tw, th, mixed)
        print("%s 过渡帧完成 %d 张" % (name, len(os.listdir(d))))


if __name__ == "__main__":
    main()