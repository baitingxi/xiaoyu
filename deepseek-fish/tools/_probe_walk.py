# -*- coding: utf-8 -*-
"""自检：走路时会不会真的换脚步帧、人有没有往前走、打盹时会不会偷走。"""
import os
import sys
import time
import tkinter as tk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import dpi          # noqa: E402
import ui           # noqa: E402
import fish as pet  # noqa: E402

app = pet.App()
dpi.enable()
root = tk.Tk()
win = ui.FishWindow(root, app)     # noqa: F401


def pump(sec):
    t0 = time.monotonic()
    while time.monotonic() - t0 < sec:
        root.update()
        time.sleep(0.016)


seen = []
win._set_walk_frame = (lambda orig: (lambda name: (seen.append(name), orig(name))[1]))(
    win._set_walk_frame)

x0 = root.winfo_x()
win.facing = -1
win._walk()
pump(2.2)
x1 = root.winfo_x()
print("走路帧序列：", seen[:12])
print("横向位移：%d → %d（%d px）" % (x0, x1, x1 - x0))

# 打盹期间不该走
win.nap(3.0, say=False)
pump(0.6)
before = root.winfo_x()
seen.clear()
win._walk()
pump(0.4)
after = root.winfo_x()
print("打盹中调用走路：位置 %d → %d，换帧 %d 次" % (before, after, len(seen)))
win._end_nap()
root.update()
root.destroy()
print("OK" if seen == [] and after == before else "FAIL")