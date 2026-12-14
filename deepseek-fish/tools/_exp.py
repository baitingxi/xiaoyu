# -*- coding: utf-8 -*-
"""对照实验：确认 BitBlt 屏幕截图能不能抓到分层窗口，以及颜色键到底有没有生效。

三个窗口：
  A 普通 Tk 窗口（不透明，红底）
  B 无边框 + -transparentcolor 抠色窗口（品红底，画一个绿方块）
  C 无边框 + 纯黑抠色窗口（画一个蓝方块）
然后用 BitBlt 抓屏幕，看各自区域里出现了什么。
"""
import ctypes
import sys
import time
import tkinter as tk
from ctypes import wintypes as wt


def capture(x, y, w, h):
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    hdc = user32.GetDC(0)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    gdi32.BitBlt(mem, 0, 0, w, h, hdc, x, y, 0x00CC0020)   # SRCCOPY

    class BIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                    ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                    ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                    ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                    ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]

    bi = BIH()
    bi.biSize = ctypes.sizeof(BIH)
    bi.biWidth, bi.biHeight = w, -h
    bi.biPlanes, bi.biBitCount, bi.biCompression = 1, 32, 0
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(0, hdc)
    return buf.raw


def sample(d, w, x, y):
    o = (y * w + x) * 4
    return (d[o + 2], d[o + 1], d[o])   # R,G,B


def main():
    r = tk.Tk()
    r.withdraw()

    # A: 普通窗口（也无边框，避免标题栏干扰）
    a = tk.Toplevel(r)
    a.overrideredirect(True)
    a.geometry("120x120+100+100")
    a.configure(bg="#FF0000")

    # B: 无边框抠色（品红）
    b = tk.Toplevel(r)
    b.overrideredirect(True)
    b.geometry("120x120+260+100")
    b.configure(bg="#FF00FF")
    b.wm_attributes("-transparentcolor", "#FF00FF")
    bc = tk.Canvas(b, width=120, height=120, bg="#FF00FF", highlightthickness=0)
    bc.pack()
    bc.create_rectangle(30, 30, 90, 90, fill="#00CC00", outline="")

    # C: 无边框抠色（纯黑）
    c = tk.Toplevel(r)
    c.overrideredirect(True)
    c.geometry("120x120+420+100")
    c.configure(bg="#000000")
    c.wm_attributes("-transparentcolor", "#000000")
    cc = tk.Canvas(c, width=120, height=120, bg="#000000", highlightthickness=0)
    cc.pack()
    cc.create_rectangle(30, 30, 90, 90, fill="#0066FF", outline="")

    r.after(1500, lambda: run(r, a, b, c))
    r.mainloop()


def run(r, a, b, c):
    d = capture(80, 80, 500, 160)
    # 存成图，直接看
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from prepare_fish import write_png
    px = bytearray(500 * 160 * 4)
    for i in range(500 * 160):
        o = i * 4
        px[o], px[o + 1], px[o + 2], px[o + 3] = d[o + 2], d[o + 1], d[o], 255
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "预览", "_exp_capture.png")
    write_png(out, 500, 160, px)
    print("截图已存:", out)
    # A 窗口中心 (100+60-80=80, 100+60-80=80)
    print("A 普通窗口中心(应红):", sample(d, 500, 80, 80))
    # B 窗口：背景点 (260+10-80=190, 100+10-80=30) 和绿方块中心 (260+60-80=240, 100+60-80=80)
    print("B 抠色窗口背景(应透明=桌面色):", sample(d, 500, 190, 30))
    print("B 绿方块中心(应绿):", sample(d, 500, 240, 80))
    # C 窗口：背景点 (420+10-80=350, 30) 和蓝方块中心 (420+60-80=400, 80)
    print("C 抠色窗口背景(应透明=桌面色):", sample(d, 500, 350, 30))
    print("C 蓝方块中心(应蓝):", sample(d, 500, 400, 80))
    r.after(300, r.destroy)


if __name__ == "__main__":
    main()