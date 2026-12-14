import tkinter as tk
r = tk.Tk(); r.withdraw()
for p in ["assets/s320/fish.png", "assets/fish_raw.png"]:
    im = tk.PhotoImage(file=p)
    print(p, "尺寸", im.width(), im.height(), "左上透明?", im.transparency_get(0,0), "右上", im.transparency_get(im.width()-1,0))
r.destroy()
