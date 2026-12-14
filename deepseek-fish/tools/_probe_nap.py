# -*- coding: utf-8 -*-
"""自检：蹲下去的过程是不是真的在换帧、停在蹲姿、醒来能回到站立。"""
import json
import os
import sys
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
seen = []


def start():
    win.nap(3.0, say=False)
    sample()


def sample():
    cur = win.cv.itemcget(win.fish_item, "image")
    name = [k for k, v in win.frames.items() if str(v) == cur]
    tag = name[0] if name else cur
    if not seen or seen[-1] != tag:
        seen.append(tag)
    if win._napping and len(seen) < 8:
        root.after(60, sample)
    else:
        print("蹲下过程帧序列：%s" % " -> ".join(seen))
        root.after(1500, check_sleep)


def check_sleep():
    cur = win.cv.itemcget(win.fish_item, "image")
    name = [k for k, v in win.frames.items() if str(v) == cur]
    print("睡着时=%s z个数=%d" % (name[0] if name else cur,
                                  len(win.cv.find_withtag("zzz")) // 13))
    win._wake()


def check_wake():
    print("醒来后=%s" % [k for k, v in win.frames.items()
                        if str(v) == win.cv.itemcget(win.fish_item, "image")])
    root.destroy()


root.after(600, start)
root.after(6500, check_wake)
root.after(20000, root.destroy)
root.mainloop()