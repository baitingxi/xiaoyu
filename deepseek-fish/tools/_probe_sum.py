# -*- coding: utf-8 -*-
import json, os, sys
BASE = r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish"
sys.path.insert(0, BASE)
import dpi, tkinter as tk, core
dpi.enable()
import ui

class Bal:
    def __init__(self):
        self.value = (True, 12.34)
    def has_key(self):
        return True

class App:
    def __init__(self):
        self.cfg = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))
        self.cfg["position"] = [300, 800]
        self.cfg["dpi_scale"] = dpi.SC
        self.ledger = core.Ledger()
        self.balance = Bal()
        self.data_dir = os.path.join(BASE, "data")
    def refresh_balance_async(self):
        pass

root = tk.Tk()
w = ui.FishWindow(root, App())
root.geometry("+300+800")

def go():
    try:
        w._summary()
        items = w.cv.find_withtag("bubble")
        print("bubble_items=%d" % len(items))
        print("bbox=%s" % (w.cv.bbox("bubble"),))
        print("W=%d H=%d" % (w.W, w.H))
        for i in w.cv.find_withtag("bubble"):
            if w.cv.type(i) == "text":
                print("text:", w.cv.itemcget(i, "text"))
    except Exception as e:
        import traceback; traceback.print_exc()
root.after(1500, go)
root.after(60000, root.destroy)
root.mainloop()