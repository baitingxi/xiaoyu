# -*- coding: utf-8 -*-
"""自绘右键菜单：白底圆角、悬停高亮、支持级联子菜单。

系统原生菜单改不了字体和配色，所以自己用 Canvas 画。
窗口用「颜色键透明」做圆角：圆角外的像素全是精确的 KEY 色，被系统整块抠掉。

关闭逻辑不走 Tk 的事件（窗口失焦后 Tk 收不到别处的点击），
改成全局轮询鼠标左键：按下时如果指针不在任何一张菜单里，就全部关掉。
"""
import ctypes
import ctypes.wintypes as wt
import math
import tkinter as tk
import tkinter.font as tkfont

import dpi

KEY = "#FF00FF"               # 和人物图里预涂的透明色保持一致
CARD = "#FFFFFF"
BORDER = "#DBE2EA"
HOVER = "#EDF3FB"
TEXT = "#2B3542"
MUTED = "#8A97A5"
LINE = "#EDF0F3"
ACCENT = "#2E7CF6"

RADIUS = 8                    # 逻辑像素，乘 DPI 后是正常的圆角，不是胶囊
FONT = ("Microsoft YaHei", 10)
FONT_SMALL = ("Microsoft YaHei", 9)
ROW_H = 30
PAD_V = 6
PAD_H = 14

_OPEN = set()
_POLLING = False
_PREV_DOWN = False


def _cursor():
    pt = wt.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def _in_menu(x, y):
    for w in list(_OPEN):
        try:
            mx, my = w.winfo_rootx(), w.winfo_rooty()
            if mx <= x < mx + w.W and my <= y < my + w.H:
                return True
        except Exception:
            pass
    return False


def close_all_menus():
    for w in list(_OPEN):
        try:
            w.destroy()
        except Exception:
            pass
    _OPEN.clear()


def _poll(root):
    """左键或右键一按下，就判断这次点击有没有落在菜单上。

    用 GetAsyncKeyState 的低位（「自上次调用以来按过」），不是高位（当前是否按住）：
    轮询间隔 80ms，快速点一下的按键时长经常只有十几毫秒，看高位会漏。
    """
    global _POLLING
    if not _OPEN:
        _POLLING = False
        return
    try:
        user32 = ctypes.windll.user32
        pressed = bool(user32.GetAsyncKeyState(1) & 0x0001) or \
            bool(user32.GetAsyncKeyState(2) & 0x0001)
        if pressed:
            x, y = _cursor()
            if not _in_menu(x, y):
                close_all_menus()
    except Exception:
        pass
    if not _OPEN:
        _POLLING = False
        return
    try:
        root.after(80, lambda: _poll(root))
    except Exception:
        _POLLING = False


def start_poll(root):
    """开始轮询；已经在轮询就不重复挂。"""
    global _POLLING
    if _POLLING:
        return
    _POLLING = True
    try:                              # 先把历史按键状态清掉，免得一开菜单就被关掉
        ctypes.windll.user32.GetAsyncKeyState(1)
        ctypes.windll.user32.GetAsyncKeyState(2)
    except Exception:
        pass
    root.after(100, lambda: _poll(root))


class MenuWindow(tk.Toplevel):
    def __init__(self, master, items, x, y, level=0, root_menu=None):
        super().__init__(master)
        self.items = items
        self.level = level
        self.root_menu = root_menu
        self.child = None
        self._sub_job = None
        self._rows = []

        self.rh = dpi.px(ROW_H)
        self.pad_v = dpi.px(PAD_V)
        self.pad_h = dpi.px(PAD_H)
        self.rad = dpi.px(RADIUS)

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=KEY)
        try:
            self.wm_attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass

        self.f_items = tkfont.Font(family="Microsoft YaHei", size=10)
        self.f_small = tkfont.Font(family="Microsoft YaHei", size=9)

        width = dpi.px(170)
        for it in items:
            if it["t"] in ("head", "info"):
                f = self.f_small
            else:
                f = self.f_items
            wd = f.measure(it.get("label", "")) + self.pad_h * 2 + dpi.px(46)
            width = max(width, wd)

        heights = self._heights()
        height = sum(heights) + self.pad_v * 2
        self.W, self.H = width, height

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        if x + width > sw:
            x = max(0, x - width - 8) if level else sw - width - 8
        if y + height > sh:
            y = max(0, sh - height - 8)
        self.geometry("%dx%d+%d+%d" % (width, height, x, y))

        self.cv = tk.Canvas(self, width=width, height=height, bg=KEY,
                            highlightthickness=0)
        self.cv.pack()

        self._draw()
        _OPEN.add(self)

        self.after(30, self._apply_key)
        self.bind("<Escape>", lambda e: close_all_menus())
        try:
            self.focus_force()
        except Exception:
            pass
        start_poll(self.master)

    def destroy(self):
        _OPEN.discard(self)
        if self.child:
            try:
                self.child.destroy()
            except Exception:
                pass
            self.child = None
        try:
            super().destroy()
        except Exception:
            pass

    def _apply_key(self):
        """只挂颜色键（alpha=255 时没必要带 LWA_ALPHA）。"""
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetAncestor(self.winfo_id(), 2)
            r = int(KEY[1:3], 16)
            g = int(KEY[3:5], 16)
            b = int(KEY[5:7], 16)
            colorref = (b << 16) | (g << 8) | r
            user32.SetLayeredWindowAttributes(hwnd, colorref, 255, 1)
        except Exception:
            pass

    # ---------------- 绘制 ----------------
    def _heights(self):
        hs = []
        for it in self.items:
            hs.append(dpi.px(6) if it["t"] == "sep" else self.rh)
        return hs

    def _rrect(self, x1, y1, x2, y2, r, **kw):
        """真的圆弧圆角：按 1/4 圆取点连多边形，不用 smooth，否则会被拉成椭圆。"""
        r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
        pts = []
        for cx, cy, a0 in ((x2 - r, y1 + r, -90.0), (x2 - r, y2 - r, 0.0),
                           (x1 + r, y2 - r, 90.0), (x1 + r, y1 + r, 180.0)):
            for i in range(9):
                a = math.radians(a0 + i * 90.0 / 8.0)
                pts.extend([cx + r * math.cos(a), cy + r * math.sin(a)])
        return self.cv.create_polygon(pts, smooth=False, **kw)

    def _draw(self):
        self.cv.delete("all")
        b = dpi.px(1)
        self._rrect(b, b, self.W - b, self.H - b, self.rad, fill=BORDER, outline="")
        self._rrect(b * 2, b * 2, self.W - b * 2, self.H - b * 2,
                    max(1, self.rad - b), fill=CARD, outline="")

        y = self.pad_v
        for idx, it in enumerate(self.items):
            t = it["t"]
            if t == "sep":
                self.cv.create_line(self.pad_h - dpi.px(4), y + dpi.px(3),
                                    self.W - self.pad_h + dpi.px(4),
                                    y + dpi.px(3), fill=LINE)
                y += dpi.px(6)
                continue

            if t in ("head", "info"):
                self.cv.create_text(self.pad_h, y + self.rh // 2,
                                    text=it.get("label", ""), anchor="w",
                                    fill=MUTED if t == "info" else "#6B7684",
                                    font=self.f_small)
            else:
                self.cv.create_rectangle(dpi.px(6), y, self.W - dpi.px(6),
                                         y + self.rh, fill=HOVER, outline="",
                                         tags=("hl%d" % idx,), state="hidden")
                prefix = "✓  " if (t == "check" and it["var"].get()) else \
                         ("     " if t == "check" else "")
                self.cv.create_text(self.pad_h, y + self.rh // 2,
                                    text=prefix + it.get("label", ""), anchor="w",
                                    fill=TEXT, font=self.f_items,
                                    tags=("txt%d" % idx,))
                if it.get("sub"):
                    self.cv.create_text(self.W - self.pad_h, y + self.rh // 2,
                                        text="›", anchor="e", fill="#9AA6B2",
                                        font=self.f_items, tags=("txt%d" % idx,))
                elif t == "item" and it.get("hot"):
                    self.cv.create_text(self.W - self.pad_h, y + self.rh // 2,
                                        text=it["hot"], anchor="e", fill=ACCENT,
                                        font=self.f_small, tags=("txt%d" % idx,))

                self.cv.create_rectangle(dpi.px(6), y, self.W - dpi.px(6),
                                         y + self.rh, fill="", outline="",
                                         tags=("hit%d" % idx,))
                for tag in ("hl%d" % idx, "txt%d" % idx, "hit%d" % idx):
                    self.cv.tag_bind(tag, "<Enter>",
                                     lambda e, i=idx: self._enter(i))
                    self.cv.tag_bind(tag, "<Leave>",
                                     lambda e, i=idx: self._leave(i))
                    self.cv.tag_bind(tag, "<Button-1>",
                                     lambda e, i=idx: self._click(i))
            self._rows.append((idx, y, y + self.rh))
            y += self.rh

    # ---------------- 交互 ----------------
    def _row_at(self, idx):
        for i, y1, y2 in self._rows:
            if i == idx:
                return y1, y2
        return None

    def _enter(self, idx):
        if self._sub_job:
            try:
                self.after_cancel(self._sub_job)
            except Exception:
                pass
            self._sub_job = None
        it = self.items[idx]
        if it["t"] in ("head", "info", "sep"):
            return
        self.cv.itemconfigure("hl%d" % idx, state="normal")
        for oid in self.cv.find_withtag("txt%d" % idx):
            self.cv.tag_raise(oid)
        if self.child:                       # 切换到别的项，先收掉旧子菜单
            try:
                self.child.destroy()
            except Exception:
                pass
            self.child = None
        if it.get("sub"):
            self._sub_job = self.after(110, lambda: self._open_sub(idx))

    def _leave(self, idx):
        if self._sub_job:
            try:
                self.after_cancel(self._sub_job)
            except Exception:
                pass
            self._sub_job = None
        try:
            self.cv.itemconfigure("hl%d" % idx, state="hidden")
        except Exception:
            pass

    def _open_sub(self, idx):
        it = self.items[idx]
        r = self._row_at(idx)
        if not r:
            return
        self.child = MenuWindow(self.master, it["sub"],
                                self.winfo_x() + self.W - dpi.px(6),
                                self.winfo_y() + r[0] - self.pad_v,
                                level=self.level + 1, root_menu=self.root_menu)

    def _click(self, idx):
        it = self.items[idx]
        if it["t"] in ("head", "info", "sep"):
            return
        if it.get("sub"):
            self._open_sub(idx)
            return
        if it["t"] == "check":
            it["var"].set(not it["var"].get())
        cmd = it.get("cmd")
        close_all_menus()
        if cmd:
            try:
                cmd()
            except Exception:
                pass

    def close_all(self):
        close_all_menus()


class PopupMenu:
    """统一入口：PopupMenu(root, items).show(event)。"""

    def __init__(self, root, items):
        self.root = root
        self.items = items
        self.win = None

    def show(self, event):
        close_all_menus()
        w = MenuWindow(self.root, self.items, event.x_root, event.y_root)
        w.root_menu = w
        self.win = w
        start_poll(self.root)

    def close(self):
        close_all_menus()
        self.win = None