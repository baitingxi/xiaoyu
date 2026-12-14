# -*- coding: utf-8 -*-
"""界面冒烟测试：不占端口、不联网。

跑法：
    python tools/_uitest.py           # 只测，不开窗口很久
    python tools/_uitest.py --shot    # 顺手把「气泡状态」截成 预览/2-花钱时.png

验的东西：窗口能建、Q 弹帧序列、泡泡漂移、气泡显示与消失、拖动、菜单能构建。
"""
import os
import queue
import sys
import time
import tkinter as tk
import traceback

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core import Billing, Ledger          # noqa: E402
from proxy import Balance                 # noqa: E402
from ui import FishWindow                 # noqa: E402

ERRORS = []


class Stub:
    def __init__(self, ledger_path):
        self.cfg = {
            "position": None, "opacity": 1.0, "fish_size": 240, "anchor": "br",
            "offset_x": 40, "offset_y": 60, "show_balance": True, "chatter": True,
            "topmost": True, "listen_port": 8977, "balance_refresh_seconds": 120,
            "inject_stream_usage": True,
        }
        self.billing = Billing(os.path.join(BASE_DIR, "pricing.json"))
        self.ledger = Ledger(ledger_path)
        self.balance = Balance("https://api.deepseek.com")
        self.events = queue.Queue()
        self.data_dir = os.path.join(BASE_DIR, "data")

    @staticmethod
    def now_ms():
        return int(time.time() * 1000)

    def quit(self):
        pass

    def refresh_balance_async(self):
        pass

    def save_config(self):
        pass

    def reload(self):
        pass


def grab(root, out):
    """把窗口抓成 PNG（走 PrintWindow，能抓到透明分层窗口）。"""
    import ctypes
    from ctypes import wintypes as wt
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    hwnd = user32.GetAncestor(root.winfo_id(), 2)      # GA_ROOT
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 2)

    class BIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                    ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                    ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                    ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                    ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]

    bi = BIH()
    bi.biSize = ctypes.sizeof(BIH)
    bi.biWidth, bi.biHeight = w, -h
    bi.biPlanes, bi.biBitCount, bi.biCompression = 1, 32, 0
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, hdc)

    data = buf.raw
    px = bytearray(w * h * 4)
    for i in range(0, len(data), 4):
        b, g, r2 = data[i], data[i + 1], data[i + 2]
        if abs(r2 - 10) < 12 and abs(g - 10) < 12 and abs(b - 15) < 12:
            r2 = g = b = 255
        px[i], px[i + 1], px[i + 2], px[i + 3] = r2, g, b, 255

    from prepare_fish import write_png
    write_png(out, w, h, px)
    print("截图 -> %s (%dx%d)" % (out, w, h))


def main():
    shot = "--shot" in sys.argv
    idle = "--idle" in sys.argv
    sets = "--settings" in sys.argv
    menu = "--menu" in sys.argv
    nap_shot = "--nap" in sys.argv
    tmp = os.path.join(BASE_DIR, "data", "_uitest.jsonl")
    if os.path.exists(tmp):
        os.remove(tmp)

    app = Stub(tmp)
    app.ledger.add({"model": "deepseek-v4-pro", "cost": 0.000607, "peak": False,
                    "hit_tokens": 0, "miss_tokens": 87, "out_tokens": 16})

    root = tk.Tk()
    root.withdraw()
    win = FishWindow(root, app)

    def report(exc, val, tb):
        ERRORS.append("".join(traceback.format_exception(exc, val, tb)))

    root.report_callback_exception = report

    class E:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    def step1():
        win.bounce()
        win.blow_bubbles()
        if not idle and not sets and not menu and not nap_shot:
            win.show_bubble("花了 ¥0.0006", "v4-pro 谷 ｜ 今日 ¥0.0007", ms=6000)

    def step2():
        if shot:
            grab(root, os.path.join(BASE_DIR, "预览", "2-花钱时.png"))
        elif idle:
            grab(root, os.path.join(BASE_DIR, "预览", "1-平时.png"))
        elif sets:
            win._open_settings()
            root.after(700, shot_settings)
        elif menu:
            from menu import MenuWindow
            win._init_menu_vars()
            mw = MenuWindow(root, win.build_menu(), 120, 120)
            root.after(600, lambda: (grab(mw, os.path.join(BASE_DIR, "预览",
                                                           "4-右键菜单.png")),
                                     mw.destroy()))

    def shot_settings():
        for ch in root.winfo_children():
            if isinstance(ch, tk.Toplevel):
                ch.update_idletasks()
                grab(ch, os.path.join(BASE_DIR, "预览", "3-设置面板.png"))
                sw = getattr(ch, "_sw", None)
                if sw:
                    sw._show("pet")
                    ch.update_idletasks()
                    grab(ch, os.path.join(BASE_DIR, "预览", "3b-设置面板-桌宠.png"))
                ch.destroy()
                return

    def step3():
        win._drag(E(x=10, y=10, x_root=600, y_root=420))
        win._release(E(x=10, y=10, x_root=606, y_root=424))

    def step4():
        items = win.build_menu()                # 自绘菜单的节点树建得起来就算过
        print("菜单节点数：", len(items))
        # 真弹一个自绘菜单，确认 Canvas 绘制不抛异常
        win._init_menu_vars()
        from menu import MenuWindow
        mw = MenuWindow(root, items, 600, 300)
        root.after(300, lambda: (mw.destroy(), win._clear_bubble()))

    def step5():
        # 打盹：蹲下 → 头顶冒 z → 到点自己醒，三件事都要真的发生
        # 前面的拖动下落会占用事件循环，所以这里留足时间再验
        win.nap(4.0, say=False)
        if not win._napping:
            ERRORS.append("打盹没开始")

    def step6():
        if not win.zzz:
            ERRORS.append("打盹时头顶没有飘 z（acc=%s napping=%s）"
                          % (win._zzz_acc, win._napping))
        elif nap_shot:
            grab(root, os.path.join(BASE_DIR, "预览", "5-打盹.png"))

    def step7():
        if win._napping:
            ERRORS.append("打盹到点没醒")
        if win.zzz:
            ERRORS.append("醒来后 z 没清干净")
        root.destroy()

    root.after(400, step1)
    root.after(1300, step2)
    root.after(1800, step3)
    root.after(2400, step4)
    root.after(2800, step5)
    root.after(6000, step6)
    root.after(8800, step7)
    root.mainloop()

    if os.path.exists(tmp):
        os.remove(tmp)

    if ERRORS:
        print("失败，捕获到 %d 个异常：" % len(ERRORS))
        for i, e in enumerate(ERRORS):
            print("---- #%d ----" % (i + 1))
            print(e)
        return 1
    print("OK 窗口 / Q 弹 / 泡泡 / 气泡 / 拖动 / 菜单 / 打盹 都没有异常")
    return 0


if __name__ == "__main__":
    sys.exit(main())