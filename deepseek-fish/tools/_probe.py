# 三种抠色方案现场对照：同一张图，三种透明做法，抓图看谁干净
import os, sys, time, ctypes
import tkinter as tk

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(BASE, "assets", "s240", "fish.png")

u32 = ctypes.windll.user32


def keyed(hwnd, hexc, use_alpha=False, op=1.0):
    r = int(hexc[1:3], 16); g = int(hexc[3:5], 16); b = int(hexc[5:7], 16)
    cref = (b << 16) | (g << 8) | r
    flags = 1 | (2 if use_alpha else 0)
    u32.SetLayeredWindowAttributes(hwnd, cref, int(op * 255), flags)


def mk(x, y, bg, mode):
    w = tk.Tk()
    w.overrideredirect(True)
    w.geometry("260x260+%d+%d" % (x, y))
    w.configure(bg=bg)
    cv = tk.Canvas(w, width=260, height=260, bg=bg, highlightthickness=0)
    cv.pack()
    try:
        img = tk.PhotoImage(file=IMG)
        cv.create_image(130, 250, image=img, anchor="s")
        w._img = img
    except Exception as e:
        cv.create_text(130, 130, text="no img %s" % e)
    w.update()
    hwnd = u32.GetAncestor(w.winfo_id(), 2)
    if mode == "ctypes":
        keyed(hwnd, bg)
    elif mode == "tk":
        try:
            w.wm_attributes("-transparentcolor", bg)
        except Exception as e:
            print("tk transparentcolor fail", e)
    return w


if __name__ == "__main__":
    ws = [mk(100, 120, "#010101", "ctypes"),
          mk(400, 120, "#FF00FF", "ctypes"),
          mk(700, 120, "#010101", "tk")]
    for _ in range(40):
        for w in ws:
            w.update()
        time.sleep(0.02)
    print("windows up")
    time.sleep(1.2)
    ctypes.windll.kernel32.Beep(800, 200) if False else None
    # 抓图交给外部
    time.sleep(9)