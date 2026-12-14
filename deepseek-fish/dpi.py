# -*- coding: utf-8 -*-
"""DPI 适配。

Windows 在 125%/150% 缩放下会把「不感知 DPI」的程序整块位图拉伸，
字和人物边缘就是这么糊掉的。这里在 tk 初始化之前声明感知，
然后所有像素常量乘上真实缩放比，才是按物理像素画出来的清晰画面。
"""
import ctypes
import sys

SC = 1.0
ENABLED = False


def _system_dpi():
    user32 = ctypes.windll.user32
    try:
        return int(user32.GetDpiForSystem())
    except Exception:
        pass
    hdc = user32.GetDC(0)
    try:
        return int(ctypes.windll.gdi32.GetDeviceCaps(hdc, 88))   # LOGPIXELSX
    finally:
        user32.ReleaseDC(0, hdc)


def enable():
    """必须在 tk.Tk() 之前调用。返回 (是否开启, 缩放比)。"""
    global SC, ENABLED
    if sys.platform != "win32":
        return False, 1.0
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # 系统级 DPI 感知
        ENABLED = True
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
            ENABLED = True
        except Exception:
            ENABLED = False
    try:
        SC = max(1.0, min(3.0, _system_dpi() / 96.0))
    except Exception:
        SC = 1.0
    return ENABLED, SC


def px(v):
    """逻辑像素 → 物理像素。"""
    n = int(round(float(v) * SC))
    return n if n else (1 if v else 0)