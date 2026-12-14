# -*- coding: utf-8 -*-
"""抓屏（纯标准库）。

这台机器上 BitBlt 从屏幕 DC 会被拒绝，改用 PrintWindow 让窗口自己把画面
渲染到内存位图：对桌面窗口用 PW_RENDERFULLCONTENT 能拿到含分层窗口在内的
完整桌面，对单个窗口则只拿到它自己的表面（透明处是底色）。
"""
import ctypes
from ctypes import wintypes as wt
import os

u32 = ctypes.windll.user32
g32 = ctypes.windll.gdi32

u32.GetWindowDC.restype = wt.HDC
u32.GetWindowDC.argtypes = [wt.HWND]
u32.GetDesktopWindow.restype = wt.HWND
u32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
u32.PrintWindow.restype = wt.BOOL
u32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
g32.CreateCompatibleDC.restype = wt.HDC
g32.CreateCompatibleDC.argtypes = [wt.HDC]
g32.CreateCompatibleBitmap.restype = wt.HBITMAP
g32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
g32.SelectObject.restype = wt.HGDIOBJ
g32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
g32.GetDIBits.restype = ctypes.c_int
g32.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT,
                          ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
g32.DeleteObject.argtypes = [wt.HGDIOBJ]
g32.DeleteDC.argtypes = [wt.HDC]


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
                ("pad", wt.DWORD * 3)]


def surface(hwnd, w, h):
    """取窗口表面，返回 RGB 三元组行序自上而下的 bytes。"""
    hdc = u32.GetWindowDC(hwnd)
    mem = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
    g32.SelectObject(mem, bmp)
    ok = u32.PrintWindow(hwnd, mem, 2)      # PW_RENDERFULLCONTENT
    bi = BIH()
    bi.biSize = ctypes.sizeof(BIH)
    bi.biWidth, bi.biHeight = w, -h
    bi.biPlanes, bi.biBitCount, bi.biCompression = 1, 32, 0
    buf = ctypes.create_string_buffer(w * h * 4)
    got = g32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    g32.DeleteObject(bmp)
    g32.DeleteDC(mem)
    u32.ReleaseDC(hwnd, hdc)
    return buf.raw, bool(ok), got


def capture(hwnd, x, y, w, h, out_png):
    """从整屏表面里裁出 (x, y, w, h)，写成 PNG。"""
    sw = u32.GetSystemMetrics(0)
    sh = u32.GetSystemMetrics(1)
    raw, ok, got = surface(hwnd, sw, sh)
    if not got:
        raise RuntimeError("PrintWindow 渲染失败")
    out = bytearray(w * h * 3)
    for row in range(h):
        s = ((y + row) * sw + x) * 4
        d = row * w * 3
        for i in range(w):
            o = s + i * 4
            p = d + i * 3
            out[p] = raw[o]
            out[p + 1] = raw[o + 1]
            out[p + 2] = raw[o + 2]
    ppm = out_png + ".ppm"
    with open(ppm, "wb") as f:
        f.write(b"P6\n%d %d\n255\n" % (w, h))
        f.write(bytes(out))
    import tkinter as tk
    r = tk.Tk()
    r.withdraw()
    img = tk.PhotoImage(file=ppm)
    img.write(out_png, format="png")
    r.destroy()
    os.remove(ppm)
    return out_png, ok