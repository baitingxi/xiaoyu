# -*- coding: utf-8 -*-
"""菜单自检：开一张菜单 → 在远处点一下 → 看它有没有自己关掉。

顺带给人工/截图看一眼：圆角是不是正常、字有没有被拉伸。
"""
import ctypes
import os
import sys
import tkinter as tk

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

import dpi                       # noqa: E402
dpi.enable()
import menu as M                 # noqa: E402


class Ev:
    pass


def main():
    root = tk.Tk()
    root.withdraw()
    items = [
        {"t": "head", "label": "🐟  DeepSeek 花费"},
        {"t": "info", "label": "本次 ¥0.0006 · flash 谷"},
        {"t": "info", "label": "今日 ¥0.120 ｜ 共 3 次"},
        {"t": "sep"},
        {"t": "item", "label": "查看余额", "sub": [{"t": "info", "label": "余额 ¥0.49"}]},
        {"t": "item", "label": "设置…", "hot": "Ctrl+左键", "cmd": None},
        {"t": "item", "label": "退出小鱼", "cmd": None},
    ]
    e = Ev()
    e.x_root, e.y_root = 300, 300
    p = M.PopupMenu(root, items)
    p.show(e)
    print("opened=%d" % len(M._OPEN), flush=True)

    def click_elsewhere():
        u = ctypes.windll.user32
        u.SetCursorPos(1500, 800)
        u.mouse_event(2, 0, 0, 0, 0)
        u.mouse_event(4, 0, 0, 0, 0)

    def report():
        print("after_outside_click=%d" % len(M._OPEN), flush=True)
        root.destroy()

    root.after(1200, lambda: print("still_open=%d polling=%s" %
                                   (len(M._OPEN), M._POLLING), flush=True))
    root.after(4000, click_elsewhere)
    def dump():
        pt = ctypes.wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        print("cursor=(%d,%d)" % (pt.x, pt.y), flush=True)
        for w in M._OPEN:
            print("win root=(%d,%d) size=%dx%d" %
                  (w.winfo_rootx(), w.winfo_rooty(), w.W, w.H), flush=True)

    root.after(4050, dump)
    root.after(4400, lambda: print("after_outside_click=%d" % len(M._OPEN), flush=True))
    root.after(5000, report)
    root.mainloop()


main()