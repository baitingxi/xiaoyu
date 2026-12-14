# -*- coding: utf-8 -*-
import json, os, sys
BASE = r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish"
sys.path.insert(0, BASE)
import dpi, tkinter as tk
dpi.enable()
import ui

class App:
    def __init__(self):
        self.cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
        self.cfg["position"] = [300, 800]
        self.cfg["dpi_scale"] = dpi.SC

root = tk.Tk()
w = ui.FishWindow(root, App())
root.geometry("+300+800")
root.after(150000, root.destroy)
root.mainloop()