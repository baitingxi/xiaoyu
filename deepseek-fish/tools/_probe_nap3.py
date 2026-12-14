# -*- coding: utf-8 -*-
"""自检：数一数蹲下/起来各自真的播了多少帧、用了多久。"""
import json
import os
import sys
import time
import tkinter as tk

BASE = r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish"
sys.path.insert(0, BASE)
import dpi

dpi.enable()
import ui  # noqa: E402


class App:
    def __init__(self):
        self.cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))

    def save_config(self):
        pass


class L:
    def snapshot(self):
        return {"today": 0, "month": 0, "total": 0, "count": 0, "last": {}}


root = tk.Tk()
root.withdraw()
app = App()
app.ledger = L()
app.port = 8977
win = ui.FishWindow(root, app)

log = []
t0 = [0.0]
orig = win._set_frame


def spy(name):
    log.append((name, time.time() - t0[0]))
    orig(name)


win._set_frame = spy


def go():
    log.clear()
    t0[0] = time.time()
    win.nap(2.2, say=False)
    root.after(900, after_down)


def after_down():
    frames = [n for n, _ in log]
    span = log[-1][1] if log else 0
    print("蹲下：%d 帧，用时 %.0f ms" % (len(frames), span * 1000))
    print("  序列：%s" % " ".join(n.replace("fish_", "") for n in frames))
    root.after(1400, after_wake)


def after_wake():
    log.clear()
    t0[0] = time.time()
    win._wake()
    root.after(900, report_wake)


def report_wake():
    frames = [n for n, _ in log]
    span = log[-1][1] if log else 0
    print("起来：%d 帧，用时 %.0f ms" % (len(frames), span * 1000))
    print("  序列：%s" % " ".join(n.replace("fish_", "") for n in frames))
    root.destroy()


root.after(500, go)
root.after(15000, root.destroy)
root.mainloop()