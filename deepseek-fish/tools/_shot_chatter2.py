# -*- coding: utf-8 -*-
"""把设置页的“计费与代理”一页打开并截图，验证 Key 卡片。"""
import json, os, sys
BASE = r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish"
sys.path.insert(0, BASE)
import dpi, tkinter as tk
dpi.enable()
import settings

root = tk.Tk(); root.withdraw()


class App:
    def __init__(self):
        self.cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))


class Bal:
    def remember_key(self, *a, **k): pass
    def clear_key(self): pass
    value = None
    error = None


class Stub:
    def __init__(self):
        self.app = App()
        self.app.balance = Bal()
        self.app.refresh_balance_async = lambda: None
        self.root = root

    def apply_settings(self, *a, **k): pass


w = settings.SettingsWindow(Stub())
w._show("pet"); w.pages["pet"].yview_moveto(1.0)
w.top.attributes("-topmost", True)
w.top.lift()

import ctypes
from ctypes import wintypes
ctypes.windll.shcore.SetProcessDpiAwareness(2)
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]


def shot():
    t = w.top
    t.update_idletasks()
    t.attributes("-topmost", True)
    t.lift()
    root.after(500, _grab)


def _grab():
    import subprocess
    t = w.top
    hwnd = int(t.frame(), 16) if isinstance(t.frame(), str) else 0
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    out = os.path.join(BASE, "预览", "设置面板-碎碎念.png")
    ps = (
        "Add-Type -AssemblyName System.Drawing;"
        "$b=New-Object System.Drawing.Bitmap(%d,%d);"
        "$g=[System.Drawing.Graphics]::FromImage($b);"
        "$g.CopyFromScreen(%d,%d,0,0,$b.Size);"
        "$b.Save('%s',[System.Drawing.Imaging.ImageFormat]::Png);"
        "$g.Dispose();$b.Dispose()" % (r.right - r.left, r.bottom - r.top, r.left, r.top, out)
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
    print("rect=%d,%d,%d,%d" % (r.left, r.top, r.right - r.left, r.bottom - r.top))
    print("png=%s exists=%s" % (out, os.path.exists(out)))
    root.destroy()


root.after(1200, lambda: (w.pages['pet'].yview_moveto(1.0), root.after(400, shot)))
w.top.after(60000, root.destroy)
root.mainloop()

