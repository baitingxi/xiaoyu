# -*- coding: utf-8 -*-
"""检查小鱼窗口表面的底色到底是什么颜色（黑框定位用）。"""
import sys, os, ctypes, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctypes import wintypes as wt
import grab

u32 = grab.u32

ps = ("Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | "
      "Where-Object { $_.CommandLine -like '*fish.py*' } | "
      "Select-Object -ExpandProperty ProcessId")
out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                     capture_output=True, text=True).stdout.split()
if not out:
    print("没有在跑的小鱼进程")
    sys.exit(1)
pid_target = int(out[0])

best = []


@ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
def cb(h, l):
    pid = wt.DWORD()
    u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    if pid.value == pid_target and u32.IsWindowVisible(h):
        r = wt.RECT()
        u32.GetWindowRect(h, ctypes.byref(r))
        if r.right - r.left > 100:
            best.append((h, r))
    return True


u32.EnumWindows(cb, 0)
if not best:
    print("没找到可见窗口")
    sys.exit(1)
hwnd, r = best[0]
w, hh = r.right - r.left, r.bottom - r.top
print("pid", pid_target, "hwnd", hwnd, "rect", r.left, r.top, w, hh)

raw, ok, got = grab.surface(hwnd, w, hh)
print("PrintWindow", ok, "DIBits", got)


def px(x, y):
    o = (y * w + x) * 4
    return raw[o], raw[o + 1], raw[o + 2]


probes = [(4, 4), (w // 2, 6), (w // 2, hh // 3), (w // 2, hh - 40),
          (10, hh - 10), (w - 10, hh - 10), (w // 2, hh - 2)]
for p in probes:
    print("点", p, "BGR", px(*p))

# 把窗口表面写成 PNG 方便肉眼看
from prepare_fish import write_png
buf = bytearray(w * hh * 4)
for i in range(w * hh):
    o = i * 4
    buf[o] = raw[o + 2]
    buf[o + 1] = raw[o + 1]
    buf[o + 2] = raw[o]
    buf[o + 3] = 255
write_png(os.path.join("预览", "_win_surface.png"), w, hh, buf)
print("已存 预览/_win_surface.png")