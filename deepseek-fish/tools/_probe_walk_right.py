# -*- coding: utf-8 -*-
"""自检：朝右走时能不能拿到镜像帧（以前只读 _L 的 fish，走路帧没读进来）。"""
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
win = ui.FishWindow(root, app)


def pump(sec):
    t0 = time.monotonic()
    while time.monotonic() - t0 < sec:
        root.update()
        time.sleep(0.016)


need = [n + "_L" for n in ui.WALK_CYCLE]
print("镜像帧是否读进来：", {n: (n in win.frames) for n in need})

seen = []
orig = win._set_walk_frame
win._set_walk_frame = lambda name: (seen.append(name), orig(name))[1]

# 挪到屏幕左边，腾出往右走的空间
root.geometry("+%d+%d" % (300, root.winfo_y()))
root.update()
win.facing = 1
x0 = root.winfo_x()
win._walk()
pump(1.6)
print("朝右走帧序列：", seen[:8])
print("位移：%d → %d" % (x0, root.winfo_x()))

# 自动碎碎念的两套文案
print("点击池 %d 句，样例：%s" % (len(win._pool("persona")), win._phrase()))
print("自动池 %d 句，样例：%s" % (len(win._pool("persona_idle")), win._idle_phrase()))
root.destroy()
print("OK")