import json,os,sys,tkinter as tk
BASE=r"C:\Users\zzzy2\DoubaoWork\chats\2026-12-13\new-chat\deepseek-fish"
sys.path.insert(0,BASE)
import dpi; dpi.enable()
import ui
class App:
    def __init__(self): self.cfg=json.load(open(os.path.join(BASE,"config.json"),encoding="utf-8"))
    def save_config(self): pass
class L:
    def snapshot(self): return {"today":0,"month":0,"total":0,"count":0,"last":{}}
root=tk.Tk(); root.withdraw()
app=App(); app.ledger=L(); app.port=8977
win=ui.FishWindow(root,app)
def go():
    win.nap(6.0, say=False)
    root.after(1600, chk)
def chk():
    cur=win.cv.itemcget(win.fish_item,"image")
    print("1.6s 时 frame=%s napping=%s zGlyph=%d" % ([k for k,v in win.frames.items() if str(v)==cur], win._napping, len(win.cv.find_withtag("zzz"))//13))
    root.after(1200, chk2)
def chk2():
    cur=win.cv.itemcget(win.fish_item,"image")
    print("2.8s 时 frame=%s zGlyph=%d" % ([k for k,v in win.frames.items() if str(v)==cur], len(win.cv.find_withtag("zzz"))//13))
    root.destroy()
root.after(600,go)
root.after(20000,root.destroy)
root.mainloop()
