# -*- coding: utf-8 -*-
"""诊断：窗口自己画出来的像素到底是不是透明色。

PrintWindow 拿的是窗口自己的表面（合成前），不做任何颜色替换，
所以能看出「窗口背景色」和「DWM 合成」两件事分别有没有问题。
"""
import ctypes
import os
import queue
import sys
import time
import tkinter as tk
from ctypes import wintypes as wt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core import Billing, Ledger
from proxy import Balance
from ui import FishWindow, TRANSPARENT


class Stub:
    def __init__(self, path):
        self.cfg = {"position": None, "opacity": 1.0, "fish_size": 320,
                    "anchor": "br", "offset_x": 40, "offset_y": 60,
                    "show_balance": True, "chatter": True, "topmost": True,
                    "listen_port": 8977, "balance_refresh_seconds": 120,
                    "inject_stream_usage": True}
        self.billing = Billing(os.path.join(BASE_DIR, "pricing.json"))
        self.ledger = Ledger(path)
        self.balance = Balance("https://api.deepseek.com")
        self.events = queue.Queue()
        self.data_dir = os.path.join(BASE_DIR, "data")

    def quit(self):
        pass

    def refresh_balance_async(self):
        pass

    def save_config(self):
        pass

    def reload(self):
        pass


def raw_pixels(root):
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    hwnd = user32.GetAncestor(root.winfo_id(), 2)
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    flag = user32.PrintWindow(hwnd, mem, 2)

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
    user32.ReleaseDC(hwnd, hdc)

    d = buf.raw

    def px(x, y):
        o = (y * w + x) * 4
        return (d[o + 2], d[o + 1], d[o], d[o + 3])   # 返回 R,G,B

    style = user32.GetWindowLongW(hwnd, -20)
    key, alpha, flags = wt.DWORD(), ctypes.c_ubyte(), wt.DWORD()
    ok = user32.GetLayeredWindowAttributes(hwnd, ctypes.byref(key),
                                           ctypes.byref(alpha), ctypes.byref(flags))
    print("窗口尺寸 %dx%d  PrintWindow=%s" % (w, h, flag))
    print("WS_EX_LAYERED=%s  exstyle=0x%X" % (bool(style & 0x80000), style))
    print("分层属性 ok=%s key=0x%06X alpha=%d flags=%d" % (ok, key.value, alpha.value, flags.value))
    print("期望的透明色 %s -> RGB %s" % (
        TRANSPARENT, tuple(int(TRANSPARENT[i:i + 2], 16) for i in (1, 3, 5))))
    for name, (x, y) in (("左上", (3, 3)), ("右上", (w - 4, 3)),
                         ("左下", (3, h - 4)), ("中上", (w // 2, 3))):
        print("  %s 实际像素 RGB%s" % (name, px(x, y)))


def main():
    app = Stub(os.path.join(BASE_DIR, "data", "_diag.jsonl"))
    root = tk.Tk()
    root.withdraw()
    win = FishWindow(root, app)

    def run():
        raw_pixels(root)
        win.show_bubble("花了 ¥0.0006", "v4-pro 谷 ｜ 今日 ¥0.0007", ms=8000)
        root.after(400, lambda: (raw_pixels(root), root.after(200, root.destroy)))

    root.after(1200, run)
    root.mainloop()
    p = os.path.join(BASE_DIR, "data", "_diag.jsonl")
    if os.path.exists(p):
        os.remove(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())