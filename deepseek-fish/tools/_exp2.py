# -*- coding: utf-8 -*-
"""测不同抠色：品红 / 纯黑 / 近黑 / 极近黑，看哪个能真的透掉。"""
import os
import sys
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from _exp import capture, sample          # noqa
from prepare_fish import write_png        # noqa

CASES = [
    ("品红", 100,  "#FF00FF", "#00CC00"),
    ("纯黑", 260,  "#000000", "#0066FF"),
    ("近黑", 420,  "#0A0A0F", "#FFAA00"),
    ("极近黑", 580, "#010101", "#FF66CC"),
]


def main():
    r = tk.Tk()
    r.withdraw()
    wins = []
    for name, x, key, sq in CASES:
        w = tk.Toplevel(r)
        w.overrideredirect(True)
        w.geometry("120x120+%d+100" % x)
        w.configure(bg=key)
        w.wm_attributes("-transparentcolor", key)
        cv = tk.Canvas(w, width=120, height=120, bg=key, highlightthickness=0)
        cv.pack()
        cv.create_rectangle(30, 30, 90, 90, fill=sq, outline="")
        wins.append((name, x, key))

    def run():
        d = capture(80, 80, 680, 160)
        px = bytearray(680 * 160 * 4)
        for i in range(680 * 160):
            o = i * 4
            px[o], px[o + 1], px[o + 2], px[o + 3] = d[o + 2], d[o + 1], d[o], 255
        out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "预览", "_exp_keys.png")
        write_png(out, 680, 160, px)
        print("截图:", out)
        for name, x, key in wins:
            # 背景点：窗口左上角往里 8px
            print("%s 背景点: %s" % (name, sample(d, 680, x + 8 - 80, 28)))
        r.after(300, r.destroy)

    r.after(1500, run)
    r.mainloop()


if __name__ == "__main__":
    main()