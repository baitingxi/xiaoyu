# -*- coding: utf-8 -*-
import json, os, sys, types
BASE = r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish"
sys.path.insert(0, BASE)
import dpi, tkinter as tk
dpi.enable()
import settings

root = tk.Tk(); root.withdraw()
class App:
    def __init__(self):
        self.cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
class Stub:
    def __init__(self):
        self.app = App(); self.root = root
    def apply_settings(self, *a, **k): pass

w = settings.SettingsWindow(Stub())
w._show("pet")
w.top.attributes("-topmost", True); w.top.lift(); w.top.focus_force()

def probe():
    cv = w.pages["pet"]
    print("yview_before=%s" % (cv.yview(),))
    ev = types.SimpleNamespace(x_root=228 + 660, y_root=228 + 500, delta=-120)
    for _ in range(3):
        w._on_wheel(ev)
    print("yview_after3wheel=%s" % (cv.yview(),))
    cv.yview_moveto(1.0)
    root.after(400, dump)
def dump():
    t = w.top
    t.lift(); t.attributes("-topmost", True)
    print("rect=%d,%d,%d,%d" % (t.winfo_rootx(), t.winfo_rooty(), t.winfo_width(), t.winfo_height()))
    print("moved_to_bottom=%s" % (cv.yview(),))

root.after(3000, probe)
w.top.after(120000, root.destroy)
root.mainloop()