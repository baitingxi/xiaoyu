# -*- coding: utf-8 -*-
"""桌面悬浮鲸鱼娘 —— 只有一个小人，不常驻面板。

交互：
  单击        冒一句话 + 报本次花了多少
  双击        刷新余额
  右键        多级功能菜单
  拖动        换位置（可在菜单里锁定）

外观和行为都在「设置面板」里调（右键 → 设置…）。
"""
import math
import os
import random
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser

import dpi
import core
from menu import PopupMenu

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# 透明色用「品红」：系统按精确值抠色，品红又绝对不会出现在人物配色里，
# 所以只要把人物图的透明处提前涂成品红（见 tools/prepare_fish.py），
# 窗口里除了人物就只剩品红，被整块抠掉，不会再有深色底框。
TRANSPARENT = "#FF00FF"
BUBBLE_BG = "#FFFDF8"
BUBBLE_LINE = "#C6D9EA"
INK = "#5D6E80"
ACCENT = "#D9553F"
BLUE = "#3C7CB5"

# 设置面板滑条在这些档位间吸附（与 tools/prepare_fish.py 的 LADDER 一致）
# 后面的 560/640/720 是给高 DPI 屏用的：150% 缩放下 480 档要画 720 物理像素
SIZES = [160, 200, 240, 280, 320, 360, 400, 440, 480, 560, 640, 720]


def nearest_size(v):
    try:
        v = int(v)
    except Exception:
        v = 240
    return min(SIZES, key=lambda s: abs(s - v))

FISH_NAMES = ("fish", "fish_sq1", "fish_sq2", "fish_st1", "fish_st2",
              "fish_m1", "fish_m2", "fish_nap",
              "fish_w1", "fish_w2", "fish_w3", "fish_w4")

# 走路：左脚落地 → 右脚抬起经过 → 右脚落地 → 左脚抬起经过，
# 四张真姿势循环，左右脚和手臂都是交替的
WALK_CYCLE = ("fish_w1", "fish_w2", "fish_w3", "fish_w4")
WALK_FRAME_MS = 90          # 一帧 90ms ≈ 11 fps，比原来 160ms 顺很多
BOUNCE = [("fish_sq1", 130), ("fish_sq2", 110), ("fish", 90),
          ("fish_st1", 115), ("fish_st2", 105), ("fish", 115),
          ("fish_sq2", 95), ("fish", 140)]
IDLE = [("fish_sq2", 180), ("fish_st2", 180), ("fish", 220)]

# 蹲下去：站 → 轻轻被压一下 → 压得更狠 → 浅蹲 → 深蹲 → 睡着
# 用挤压帧当过渡，是因为挤压帧本来就是同一张图的等比形变，切过去看不出接缝；
# 两张不同姿势叠化会变半透明重影，反而更假。
# 蹲下去：站 → 压一下 → 再压低一档 → 浅蹲 → 深蹲 → 睡着。
# 只用真姿势和挤压帧，不做叠化——两张不同姿势叠在一起会透出后面的手脚。
DOWN = [("fish", 90), ("fish_sq2", 80), ("fish_sq1", 80),
        ("fish_m1", 90), ("fish_m2", 90), ("fish_nap", 130)]
# 起来：原路倒回去，最后用挤压帧弹回站立。
# 注意别接 fish_st1/st2，那两张比站立帧更高更大，会看起来先胖一圈再缩小。
WAKE = [("fish_nap", 110), ("fish_m2", 90), ("fish_m1", 90),
        ("fish_sq1", 80), ("fish_sq2", 80), ("fish", 120)]

# 打盹时头顶飘的 z：越往上越淡（Canvas 没有透明度，用颜色近似）
ZZZ_COLORS = ("#8FB0CE", "#AEC6DC", "#CBDBE9", "#E4EDF5")
# z 用 5×5 点阵拼：在这块品红抠色的窗口上，Canvas 文字的抗锯齿会
# 把背景品红混进笔画，边缘发紫；小方块是硬边，颜色干净
Z_DOTS = ((0, 0), (1, 0), (2, 0), (3, 0), (4, 0),
          (3, 1), (2, 2), (1, 3),
          (0, 4), (1, 4), (2, 4), (3, 4), (4, 4))

PHRASES = [
    "我在盯着你的 token 呢",
    "又花了一点点，不心疼",
    "记得开缓存，能省一半",
    "谷时再跑大批量，便宜",
    "我有在好好记账哦",
]


def tok(v):
    """token 数量：过万折成 k / M，一行塞得下。"""
    v = float(v or 0)
    if v >= 1e6:
        return "%.2fM" % (v / 1e6)
    if v >= 1e4:
        return "%.1fk" % (v / 1e3)
    return "%d" % int(v)


def money(v):
    """小额自动加精度：几分钱也要看得见。"""
    v = float(v or 0)
    if v == 0:
        return "¥0.00"
    if v < 0.01:
        return "¥%.4f" % v
    if v < 1:
        return "¥%.3f" % v
    return "¥%.2f" % v


class FishWindow:
    def __init__(self, root, app):
        self.root = root
        self.app = app
        self.cfg = app.cfg
        self.size = nearest_size(self.cfg.get("fish_size", 240))
        self._resize_geom()
        self.phase = 0.0
        self.bubbles = []
        self.zzz = []                   # 打盹时头顶飘着的那串 z
        self._zzz_id = 0
        self._napping = False
        self._nap_job = None
        self._zzz_acc = 0
        self._anim = None
        self._bubble_timer = None
        self._dx = self._dy = 0
        self._last_x = self._last_y = None
        self._moved = 0
        self._dragging = False
        self._locked = False

        root.withdraw()
        root.overrideredirect(True)
        root.configure(bg=TRANSPARENT)
        try:
            root.wm_attributes("-transparentcolor", TRANSPARENT)
        except tk.TclError:
            pass

        self.cv = tk.Canvas(root, width=self.W, height=self.H, bg=TRANSPARENT,
                            highlightthickness=0)
        self.cv.pack()

        self._load_fish()
        self._place_window()

        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._drag)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Double-Button-1>", self._double_click)
        self.cv.bind("<Button-3>", self._menu)

        self._layout()

        root.deiconify()
        root.attributes("-topmost", bool(self.cfg.get("topmost", True)))
        root.lift()
        root.after(60, self._apply_layered)
        root.after(400, self._raise)
        root.after(1500, self._raise)
        self._watch_key()

        self._tick()
        self._poll_events()
        self.root.after(4000, self._watch_peak)
        self._chatter_job = self.root.after(
            int(random.uniform(45000, 90000)), self._chatter_loop)
        self.facing = 1                  # 1 朝右，-1 朝左
        self._walk_job = None
        self._walk_bob = 0               # 走路时的一点点上下起伏
        self._fall_job = None
        self._act_job = None
        self._hop_job = None
        self._peak_last = None
        self.app.on_balance_drop = self._balance_dropped
        self._schedule_action()

    # ---------------- 外观 ----------------
    def _resize_geom(self):
        """窗口跟着形象尺寸走：头顶留出气泡的位置。

        尺寸阶梯是「逻辑像素」，真正画的时候要乘 DPI 缩放，
        否则 150% 的屏上人物会被系统放大 1.5 倍、边缘糊成一团。
        """
        self.disp = nearest_size(self.size * dpi.SC)
        self.W = max(dpi.px(340), self.disp + dpi.px(100))
        self.TOP_SPACE = max(dpi.px(130), int(self.disp * 0.58))
        self.H = self.disp + self.TOP_SPACE

    def _apply_layered(self):
        """颜色键 + 透明度一起设，避免背景色变成黑框。

        不透明度 100% 时只挂颜色键（和 Tk 自己的 -transparentcolor 一致），
        只有用户调低透明度时才加 LWA_ALPHA，避免多余的分层状态干扰抠色。
        """
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetAncestor(self.root.winfo_id(), 2)
            hexc = TRANSPARENT
            r = int(hexc[1:3], 16)
            g = int(hexc[3:5], 16)
            b = int(hexc[5:7], 16)
            colorref = (b << 16) | (g << 8) | r
            op = float(self.cfg.get("opacity", 1.0) or 1.0)
            LWA_COLORKEY, LWA_ALPHA = 1, 2
            if op < 0.995:
                flags = LWA_COLORKEY | LWA_ALPHA
                alpha = int(max(0.05, min(0.99, op)) * 255)
            else:
                flags, alpha = LWA_COLORKEY, 255
            user32.SetLayeredWindowAttributes(hwnd, colorref, alpha, flags)
            key, a2, fl = ctypes.c_uint(), ctypes.c_ubyte(), ctypes.c_uint()
            ok = user32.GetLayeredWindowAttributes(
                hwnd, ctypes.byref(key), ctypes.byref(a2), ctypes.byref(fl))
            self.layered_state = (bool(ok), "0x%06X" % key.value, a2.value,
                                  fl.value)
        except Exception as e:
            self.layered_state = ("err", str(e))

    def _watch_key(self):
        """每秒核对一次透明色键，被系统或 Tk 改掉就立刻补回来。

        黑框的成因就是颜色键丢了：窗口整块变成底色，看起来就是人物被一个
        深色矩形包住。这里做自愈，比每次靠人肉排查靠谱。
        """
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetAncestor(self.root.winfo_id(), 2)
            key, a2, fl = ctypes.c_uint(), ctypes.c_ubyte(), ctypes.c_uint()
            ok = user32.GetLayeredWindowAttributes(
                hwnd, ctypes.byref(key), ctypes.byref(a2), ctypes.byref(fl))
            want = 0x00FF00FF
            if not ok or key.value != want or not (fl.value & 1):
                self._apply_layered()
                if self._fix_count < 99:
                    self._fix_count = getattr(self, "_fix_count", 0) + 1
                    self._log_layered()
        except Exception:
            pass
        self.root.after(1000, self._watch_key)

    def _log_layered(self):
        """把分层窗口的真实状态写进日志：以后再有黑框，一眼能看出是钥匙不对还是没生效。"""
        try:
            p = os.path.join(BASE_DIR, "data", "fish.log")
            with open(p, "a", encoding="utf-8") as f:
                f.write("[%s] 分层窗口 %s（期望颜色键 0x000000，flags=3 表示颜色键+透明度都生效）\n"
                        % (__import__("time").strftime("%Y-%m-%d %H:%M:%S"),
                           self.layered_state))
        except Exception:
            pass

    def _size_dir(self):
        d = os.path.join(BASE_DIR, "assets", "s%d" % getattr(self, "disp", self.size))
        return d if os.path.isdir(d) else os.path.join(BASE_DIR, "assets")

    def _load_fish(self):
        self.frames = {}
        # 每一帧都要连镜像一起读进来，不然朝右走时拿不到 _L 帧、只能平移
        for name in FISH_NAMES:
            for key in (name, name + "_L"):
                try:
                    self.frames[key] = tk.PhotoImage(
                        file=os.path.join(self._size_dir(), key + ".png"))
                except Exception:
                    pass

    # ---------------- 位置 ----------------
    def anchor_xy(self):
        """按 角落 + 偏移 算窗口坐标。"""
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        ox = int(self.cfg.get("offset_x", 40) or 0)
        oy = int(self.cfg.get("offset_y", 60) or 0)
        anchor = self.cfg.get("anchor", "br")
        x = ox if "l" in anchor else sw - self.W - ox
        y = oy if "t" in anchor else sh - self.H - oy
        return max(0, x), max(0, y)

    def _place_window(self):
        # 旧版本存的是「逻辑坐标」，现在按物理像素画，老坐标要乘一次缩放比
        pos = self.cfg.get("position")
        saved = float(self.cfg.get("dpi_scale") or 1.0)
        if isinstance(pos, list) and len(pos) == 2:
            if abs(saved - dpi.SC) > 0.01:
                k = dpi.SC / max(0.1, saved)
                x, y = int(pos[0] * k), int(pos[1] * k)
            else:
                x, y = int(pos[0]), int(pos[1])
        else:
            x, y = self.anchor_xy()
        self.cfg["dpi_scale"] = dpi.SC
        self.cfg["position"] = [x, y]
        self.root.geometry("%dx%d+%d+%d" % (self.W, self.H, x, y))

    def _layout(self):
        self.cv.delete("all")
        self.zzz = []                   # 画布重建了，飘着的 z 也一并清掉
        # 自己铺一块满画布的透明色：不能指望窗口自动填底，
        # 空白处但凡不是精确的透明色，系统就抠不掉，屏幕上看就是一块底色框。
        self.cv.create_rectangle(0, 0, self.W, self.H, fill=TRANSPARENT,
                                 outline="", tags="bgfill")
        self.fish_y = self.H - dpi.px(30)
        if self.frames:
            self.fish_item = self.cv.create_image(
                self.W // 2, self.fish_y, image=self.frames["fish"], anchor="s")
        else:
            self.fish_item = self.cv.create_text(self.W // 2, self.fish_y - 40,
                                                 text="🐟",
                                                 font=("Segoe UI Emoji", 56))
        if self._napping:               # 改尺寸时正好在打盹，保持蹲姿
            self._set_frame("fish_nap")

    @staticmethod
    def _rrect(cv, x1, y1, x2, y2, r, **kw):
        # 真圆弧：沿 1/4 圆取点连多边形。用 smooth 的话曲率会被摊平，角变成胶囊形。
        r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
        pts = []
        for cx, cy, a0 in ((x2 - r, y1 + r, -90.0), (x2 - r, y2 - r, 0.0),
                           (x1 + r, y2 - r, 90.0), (x1 + r, y1 + r, 180.0)):
            for i in range(9):
                a = math.radians(a0 + i * 90.0 / 8.0)
                pts.extend([cx + r * math.cos(a), cy + r * math.sin(a)])
        return cv.create_polygon(pts, smooth=False, **kw)

    def _card(self, x1, y1, x2, y2, r=14, fill=BUBBLE_BG, line=BUBBLE_LINE):
        """双多边形描边：平滑多边形的 outline 会出毛刺，只好叠两层。"""
        r = dpi.px(r)
        b = dpi.px(1)
        self._rrect(self.cv, x1 - b, y1 - b, x2 + b, y2 + b, r + b,
                    fill=line, outline="", tags="bubble")
        self._rrect(self.cv, x1, y1, x2, y2, r,
                    fill=fill, outline="", tags="bubble")

    # ---------------- 设置生效 ----------------
    def apply_settings(self):
        """设置面板点「保存」后调用：换尺寸、调透明度、重定位。"""
        new_size = nearest_size(self.cfg.get("fish_size", 240))
        if new_size != self.size:
            self.size = new_size
            self._resize_geom()
            self._load_fish()
            self.cv.configure(width=self.W, height=self.H)
            self._layout()
            self.cfg["fish_size"] = new_size
        try:
            self.root.attributes("-topmost", bool(self.cfg.get("topmost", True)))
        except tk.TclError:
            pass
        self._apply_layered()
        self.cfg["position"] = None                 # 按新锚点重算位置
        x, y = self.anchor_xy()
        self.root.geometry("%dx%d+%d+%d" % (self.W, self.H, x, y))
        self.cfg["position"] = [x, y]
        self.app.save_config()
        self.show_bubble("设置已生效")

    # ---------------- 对话气泡 ----------------
    def _wrap(self, text, per=14, max_lines=2):
        text = str(text)
        lines = [text[i:i + per] for i in range(0, len(text), per)] or [""]
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1][:per - 1] + "…"
        return lines

    def show_bubble(self, text, extra=None, ms=2800, lines=None):
        """在头顶说一句话；extra 是金额行，整行显示不拆分。"""
        self._clear_bubble()
        if lines:
            rows = list(lines)
        else:
            rows = [(ln, 11, "bold") for ln in self._wrap(text)]
            if extra:
                rows.append((str(extra), 9, "normal"))

        pad_x, pad_y, lh = dpi.px(16), dpi.px(12), dpi.px(21)
        max_w = self.W - dpi.px(56)
        for _ in range(3):
            fonts = [tkfont.Font(family="Microsoft YaHei", size=s)
                     for _, s, _ in rows]
            widest = max(f.measure(r[0]) for f, r in zip(fonts, rows))
            if widest <= max_w - pad_x * 2 or rows[0][1] <= 8:
                break
            rows = [(t, s - 1, w) for t, s, w in rows]

        bw = min(max(widest + pad_x * 2, dpi.px(150)), self.W - dpi.px(40))
        bh = pad_y * 2 + lh * len(rows)
        cx = self.W // 2
        x1, y1 = cx - bw // 2, dpi.px(8)
        x2, y2 = x1 + bw, y1 + bh

        self._card(x1, y1, x2, y2, 14)
        t9, t13, t7, t9b = (dpi.px(v) for v in (9, 13, 7, 9))
        self.cv.create_polygon(cx - t9, y2 - dpi.px(2), cx + t9, y2 - dpi.px(2),
                               cx, y2 + t13,
                               fill=BUBBLE_LINE, outline="", tags="bubble")
        self.cv.create_polygon(cx - t7, y2 - dpi.px(3), cx + t7, y2 - dpi.px(3),
                               cx, y2 + t9b,
                               fill=BUBBLE_BG, outline="", tags="bubble")
        for i, (txt, size, weight) in enumerate(rows):
            self.cv.create_text(cx, y1 + pad_y + lh * i + lh // 2 - dpi.px(2),
                                text=txt,
                                fill=ACCENT if i == 0 else INK,
                                font=("Microsoft YaHei", size,
                                      "bold" if weight == "bold" else "normal"),
                                tags="bubble")

        if self._bubble_timer:
            try:
                self.root.after_cancel(self._bubble_timer)
            except Exception:
                pass
        self._bubble_timer = self.root.after(ms, self._clear_bubble)

    def _clear_bubble(self):
        self.cv.delete("bubble")
        self._bubble_timer = None

    # ---------------- 动画 ----------------
    def _set_frame(self, name):
        if self.facing < 0 and (name + "_L") in self.frames:
            name = name + "_L"          # 朝左用镜像帧，形象本身不变
        if name in self.frames:
            self.cv.itemconfigure(self.fish_item, image=self.frames[name])

    def _play(self, seq, hold=None, after=None):
        """按序播一串帧（每帧自带停留毫秒），播完停在 hold 指定的那一帧。"""
        if self._anim:
            try:
                self.root.after_cancel(self._anim)
            except Exception:
                pass
            self._anim = None

        def step(i):
            if i >= len(seq):
                self._anim = None
                if hold:
                    self._set_frame(hold)
                if after:
                    after()
                return
            name, ms = seq[i]
            self._set_frame(name)
            self._anim = self.root.after(ms, lambda: step(i + 1))

        step(0)

    def _run(self, seq):
        if self._anim:
            try:
                self.root.after_cancel(self._anim)
            except Exception:
                pass
            self._anim = None

        def step(i):
            if i >= len(seq):
                self._set_frame("fish")
                self._anim = None
                return
            name, ms = seq[i]
            self._set_frame(name)
            self._anim = self.root.after(ms, lambda: step(i + 1))

        step(0)

    def bounce(self):
        self._hop(dpi.px(7), 620)

    def bounce3(self):
        self._hop3()

    def soft_bounce(self):
        self._hop(dpi.px(3), 1100)

    # ---------------- 位移缓动：动作全靠窗口移动，不硬切帧 ----------------
    def _hop(self, h=None, dur=620, after=None):
        """原地轻轻起落一次：正弦缓动，两端速度为 0，看起来才是软的。"""
        if self._hop_job or self._dragging:
            if after:
                after()
            return
        h = h if h else dpi.px(7)
        x0, y0 = self.root.winfo_x(), self.root.winfo_y()
        t0 = time.monotonic()

        def step():
            t = (time.monotonic() - t0) / (dur / 1000.0)
            if t >= 1.0:
                self.root.geometry("+%d+%d" % (x0, y0))
                self._hop_job = None
                if after:
                    after()
                return
            off = math.sin(math.pi * t) * h
            self.root.geometry("+%d+%d" % (x0, int(y0 - off)))
            self._hop_job = self.root.after(16, step)
        step()

    def _hop3(self):
        """连着轻轻起落三下，一下比一下矮，收得干净。"""
        def once(i):
            if i >= 3:
                return
            self._hop(max(dpi.px(3), dpi.px(8) - i * dpi.px(2)), 520,
                      after=lambda: once(i + 1))
        once(0)

    # ---------------- 动作调度（概率链，参考 dsh-pet） ----------------
    # 每个动作播完就抽一次：30% 待机 / 10% 转身 / 40% 动作 / 20% 走动
    def _action_interval(self):
        f = float(self.cfg.get("action_freq", 1.0) or 1.0)
        base = 16000.0 / max(0.3, min(3.0, f))
        return int(random.uniform(0.6, 1.4) * base)

    def _schedule_action(self):
        if self._act_job:
            try:
                self.root.after_cancel(self._act_job)
            except Exception:
                pass
        self._act_job = self.root.after(self._action_interval(), self._next_action)

    def _busy(self):
        return bool(self._walk_job or self._fall_job or self._dragging
                    or self._napping)

    def _next_action(self):
        self._act_job = None
        if self._busy():
            self._schedule_action()
            return
        r = random.random()
        if r < 0.30:
            self.soft_bounce()
            if random.random() < 0.35:        # 闲着的时候偶尔自己嘀咕一句
                self._idle_say()
        elif r < 0.40:
            self._turn()
        elif r < 0.80:
            self._do_action()
        else:
            self._walk()
        self._schedule_action()

    def _turn(self):
        self.facing = -self.facing
        self._set_frame("fish")
        self.soft_bounce()

    def _do_action(self):
        name = random.choice(("hop", "hop3", "bubbles", "turn", "nap"))
        if name == "hop":
            self.bounce()
        elif name == "hop3":
            self.bounce3()
        elif name == "bubbles":
            self.blow_bubbles()
        elif name == "nap":
            self.nap(random.uniform(4.0, 8.0))
        else:
            self._turn()

    def _set_walk_frame(self, name):
        """走路帧本身朝左，要往右走就用镜像帧（形象本身不变）。"""
        if self.facing > 0:
            name = name + "_L"
        if name in self.frames:
            self.cv.itemconfigure(self.fish_item, image=self.frames[name])

    def _walk(self):
        """先转向，再甩着胳膊迈腿走一小段；打盹、睡觉时一步都不走。"""
        if self._napping or self._dragging:
            return
        sw = self.root.winfo_screenwidth()
        x0 = self.root.winfo_x()
        y0 = self.root.winfo_y()
        room = (sw - x0 - self.W) if self.facing > 0 else x0
        if room < dpi.px(30):                   # 贴边了就掉头
            self._turn()
            return
        dist = min(room, random.randint(dpi.px(50), dpi.px(160)))
        x_end = x0 + dist * self.facing
        dur = max(0.7, dist / float(dpi.px(70)))     # 70 逻辑像素/秒
        t0 = time.monotonic()
        frame_s = WALK_FRAME_MS / 1000.0         # 每 90ms 换一个步伐
        self._walk_i = 0
        self._walk_pos = [x0, y0]

        def step():
            t = (time.monotonic() - t0) / dur
            if t >= 1.0:
                self.root.geometry("+%d+%d" % (int(x_end), y0))
                self._set_frame("fish")         # 停下回到正面站姿
                self.cfg["position"] = [int(x_end), y0]
                self._walk_pos = [int(x_end), y0]
                self._walk_job = None
                self._walk_bob = 0
                return
            e = 0.5 - 0.5 * math.cos(math.pi * t)       # ease-in-out
            self.root.geometry("+%d+%d" % (int(x0 + (x_end - x0) * e), y0))
            phase = t * dur / frame_s
            idx = int(phase) % len(WALK_CYCLE)
            self._set_walk_frame(WALK_CYCLE[idx])
            # 每迈一步身子轻轻起伏：过渡帧抬高，落地帧落回
            self._walk_bob = -abs(math.sin(math.pi * phase)) * dpi.px(2)
            self._walk_job = self.root.after(16, step)

        self._set_walk_frame(WALK_CYCLE[0])     # 起步先转成侧面
        step()

    def _drop(self):
        """松手后按重力落到地面，弹性系数决定弹几下。"""
        g = float(self.cfg.get("gravity", 1.0) or 0.0)
        if g <= 0.01:
            return
        e = max(0.0, min(0.9, float(self.cfg.get("elasticity", 0.35) or 0.0)))
        floor = self.root.winfo_screenheight() - self.H - dpi.px(
            int(self.cfg.get("offset_y", 60) or 0))
        x = self.root.winfo_x()
        y = float(self.root.winfo_y())
        if y >= floor - 1:
            return
        v = 0.0
        acc = 2.4 * g * dpi.SC

        def step():
            nonlocal y, v
            v += acc
            y += v
            if y >= floor:
                y = float(floor)
                v = -v * e
                if abs(v) < 3.5 * dpi.SC:
                    self.root.geometry("+%d+%d" % (x, int(floor)))
                    self.cfg["position"] = [x, int(floor)]
                    self._fall_job = None
                    self.bounce()
                    return
            self.root.geometry("+%d+%d" % (x, int(y)))
            self._fall_job = self.root.after(16, step)
        step()

    # ---------------- 打盹 ----------------
    def nap(self, sec=6.0, say=True):
        """打盹：蹲下来慢慢呼吸，头顶飘 Zzz，到点伸个懒腰醒来。

        菜单「打盹」、自主动作和「睡一会儿」都走这里。
        """
        if self._dragging:
            return
        self._end_nap()
        if self._act_job:                 # 打盹期间别突然蹦起来
            try:
                self.root.after_cancel(self._act_job)
            except Exception:
                pass
            self._act_job = None
        if self._walk_job:                # 走一半趴下会滑出去，先停脚
            try:
                self.root.after_cancel(self._walk_job)
            except Exception:
                pass
            self._walk_job = None
        self._napping = True
        self._zzz_acc = 0
        self._play(DOWN, hold="fish_nap")   # 慢慢蹲下去，停在睡觉那一帧
        if say and self.cfg.get("chatter", True):
            self.show_bubble("呼…打个小盹", ms=1600)
        sec = max(1.5, float(sec))
        self._nap_job = self.root.after(int(sec * 1000), self._wake)

    def _wake(self):
        """睡醒：把蹲下的过程倒着播完，最后抖两下当伸懒腰。"""
        self._end_nap()
        self._play(WAKE, hold="fish")
        self.soft_bounce()
        if self.cfg.get("chatter", True):
            self.show_bubble(random.choice(("唔…醒了", "刚才梦到一条大鱼",
                                            "伸个懒腰～")), ms=2000)
        self._schedule_action()

    def _end_nap(self):
        """收掉打盹状态和头顶的 z：被点醒、拖动、重新开始都要经过这里。"""
        if self._nap_job:
            try:
                self.root.after_cancel(self._nap_job)
            except Exception:
                pass
            self._nap_job = None
        self._napping = False
        self._zzz_acc = 0
        self.zzz = []
        self.cv.delete("zzz")

    def _spawn_zzz(self):
        """从头顶飘出一个小 z（比之前小一半），往上慢慢飘散。"""
        cell = max(2, int(round(dpi.px(1))))   # 一个点阵格子，2px 左右
        step = cell * 2
        # 蹲姿只占画面高度的 80%，头比站姿低，z 跟着往下落一点
        top = self.fish_y - int(self.disp * 0.80)
        x = self.W // 2 - dpi.px(8) + dpi.px(random.randint(0, 10))
        y = top + dpi.px(random.randint(0, 6))
        self._zzz_id += 1
        tag = "zzz%d" % self._zzz_id
        for cx, cy in Z_DOTS:
            x1, y1 = x + cx * step, y + cy * step
            self.cv.create_rectangle(x1, y1, x1 + cell, y1 + cell,
                                     fill=ZZZ_COLORS[0], outline="",
                                     tags=("zzz", tag))
        life = random.randint(26, 38)
        self.zzz.append({"tag": tag, "life": life, "max": life,
                         "stage": 0,
                         "vx": random.uniform(0.25, 0.7) * dpi.SC,
                         "vy": random.uniform(0.6, 1.1) * dpi.SC})

    def _sleep(self, sec=30):
        """睡一会儿：一直打盹，到点自己醒。"""
        self.show_bubble("睡了…", "%d 秒后自己醒" % sec, ms=2200)
        self.nap(sec, say=False)

    def _tick(self):
        # 呼吸 + 摆尾：一个很慢的正弦，纵向轻轻起伏，横向微微左右摆
        # 打盹时把节奏放慢、幅度加大，看起来像困得直点头
        nap = self._napping
        self.phase += 0.012 if nap else 0.035
        dy = math.sin(self.phase) * (2.8 if nap else 1.5) * dpi.SC
        if getattr(self, "_walk_bob", 0):    # 走路时跟着步伐起伏，别像贴纸平移
            dy += self._walk_bob
            self._walk_bob *= 0.9
            if abs(self._walk_bob) < 0.3:
                self._walk_bob = 0
        dx = math.sin(self.phase * 0.75 + 0.6) * dpi.SC * (0.35 if nap else 0.9)
        self.cv.coords(self.fish_item, self.W // 2 + dx, self.fish_y + dy)
        for b in list(self.bubbles):
            b["y"] -= 3.0
            b["x"] += b["dx"]
            b["life"] -= 1
            if b["life"] <= 0 or b["y"] < 0:
                self.cv.delete(b["id"])
                self.bubbles.remove(b)
            else:
                r = b["r"]
                self.cv.coords(b["id"], b["x"] - r, b["y"] - r,
                               b["x"] + r, b["y"] + r)
        if nap:
            self._zzz_acc += 1
            if self._zzz_acc >= 14:              # 约 1 秒冒一个 z，一打盹就有动静
                self._zzz_acc = 0
                self._spawn_zzz()
        for z in list(self.zzz):
            z["life"] -= 1
            if z["life"] <= 0:
                self.cv.delete(z["tag"])
                self.zzz.remove(z)
                continue
            self.cv.move(z["tag"], z["vx"], -z["vy"])
            stage = 2 - min(2, int(z["life"] / float(z["max"]) * 3))
            if stage != z["stage"]:
                z["stage"] = stage
                for item in self.cv.find_withtag(z["tag"]):
                    self.cv.itemconfigure(item, fill=ZZZ_COLORS[stage])
        self.root.after(60, self._tick)

    def blow_bubbles(self):
        for _ in range(6):
            x = self.W // 2 + random.randint(-dpi.px(52), dpi.px(52))
            y = self.fish_y - self.disp // 2
            r = random.randint(max(2, dpi.px(2)), max(3, dpi.px(5)))
            item = self.cv.create_oval(x - r, y - r, x + r, y + r,
                                       fill="#CFE6F7", outline="")
            self.bubbles.append({"id": item, "x": x, "y": y, "r": r,
                                 "dx": random.uniform(-0.9, 0.9) * dpi.SC,
                                 "life": random.randint(22, 36)})

    # ---------------- 状态文字 ----------------
    def _last_line(self):
        last = (self.app.ledger.snapshot().get("last") or {})
        if last.get("cost") is None:
            return "还没花过钱"
        name = (last.get("model") or "").replace("deepseek-", "").strip()
        seg = " · %s %s" % (name, "峰" if last.get("peak") else "谷") if name else ""
        return "本次 %s%s" % (money(last.get("cost")), seg)

    def _balance_line(self):
        b = self.app.balance
        if b.value:
            cur, val = b.value
            return "余额 %s%s" % ("¥" if cur == "CNY" else "$", "%.2f" % val)
        return "余额 — 待获取" if not b.has_key() else (b.error or "查询中…")

    def _pool(self, key):
        """把配置里的一行一句拆成列表。"""
        return [ln.strip() for ln in
                str(self.cfg.get(key) or "").splitlines() if ln.strip()]

    def _phrase(self):
        """单击说的话：优先用设置里的「碎碎念」。"""
        mine = self._pool("persona")
        if mine:
            return random.choice(mine)
        s = self.app.ledger.snapshot()
        if self.cfg.get("show_balance", True) and self.app.balance.value \
                and self.app.balance.value[1] < 5:
            return "余额只剩 %.2f 了，省着点花～" % self.app.balance.value[1]
        if s["today"] > 1:
            return "今天已经 %s 了，有点心疼" % money(s["today"])
        return random.choice(PHRASES)

    def _idle_phrase(self):
        """自己冒出来的话：用「自动碎碎念」那一栏。"""
        mine = self._pool("persona_idle")
        if mine:
            return random.choice(mine)
        return random.choice(PHRASES)

    def _idle_say(self):
        if not self.cfg.get("chatter", True) or self._napping or self._dragging:
            return
        self.show_bubble(self._idle_phrase(), None, ms=7000)

    def _chatter_loop(self):
        """隔一两分钟自己冒一句，像旁边真的有人陪着。"""
        self._chatter_job = None
        self._idle_say()
        self._chatter_job = self.root.after(
            int(random.uniform(90000, 240000)), self._chatter_loop)

    # ---------------- 交互 ----------------
    def _press(self, e):
        self._dx, self._dy = e.x, e.y
        self._moved = 0
        self._dragging = True
        self._last_x = self._last_y = None
        if self._napping:                 # 点一下就醒，别让交互打断在半路
            self._end_nap()
            self._set_frame("fish")
            self._schedule_action()
        if self._walk_job:                # 手一碰就别走了
            try:
                self.root.after_cancel(self._walk_job)
            except Exception:
                pass
            self._walk_job = None
            self._set_frame("fish")
        if self._hop_job:                 # 起落中被打断就落回原位
            try:
                self.root.after_cancel(self._hop_job)
            except Exception:
                pass
            self._hop_job = None

    def _drag(self, e):
        if not self._dragging or self._locked:
            return
        nx, ny = e.x_root - self._dx, e.y_root - self._dy
        if self._last_x is not None:
            self._moved += abs(nx - self._last_x) + abs(ny - self._last_y)
        self._last_x, self._last_y = nx, ny
        self.root.geometry("+%d+%d" % (nx, ny))
        self.cfg["position"] = [nx, ny]

    def _release(self, e):
        self._dragging = False
        if self._moved >= 6:              # 拖过就撒手：按重力往下掉，落地弹一弹
            self._drop()
        if self._moved < 6:
            if getattr(e, "state", 0) & 0x0004:   # Ctrl+左键 → 直接开设置
                self._open_settings()
                return
            self.bounce()
            self._say()                   # 单击：撒娇/碎碎念，不再每次都弹用量卡
        self._last_x = self._last_y = None

    def _say(self):
        """单击说一句；设置里关掉「碎碎念」就安静。"""
        if not self.cfg.get("chatter", True):
            return
        self.show_bubble(self._phrase(), self._last_line(), ms=7000)

    def _double_click(self, e=None):
        """双击才看用量卡（单击只说话，免得一点就盖住小鱼）。"""
        self.bounce()
        self._summary()
        if not self.app.balance.value:
            self._refresh_balance()

    def _raise(self):
        try:
            self.root.attributes("-topmost", True)
            self.root.lift()
        except tk.TclError:
            pass

    def _summary(self):
        """一键用量卡：余额 / 今日 / 本月 / 累计，顺手算占余额的百分比。"""
        s = self.app.ledger.snapshot()
        b = self.app.balance
        bal = b.value[1] if b.value else None
        # 今日/本月/累计都算「代理记账 + 外部估算」，不然只统计 Qoder 那些走代理的
        et = float(s.get("ext_today") or 0)
        em = float(s.get("ext_month") or 0)
        ea = float(s.get("ext_total") or 0)
        d_today = float(s["today"]) + et
        d_month = float(s["month"]) + em
        d_total = float(s["total"]) + ea
        ext_note = ("　外部 %s" % money(ea)) if ea > 0.0005 else ""

        def pct(x):
            if not bal or bal <= 0:
                return ""
            v = float(x) / float(bal) * 100.0
            return "　占余额 %.2f%%" % (v if v >= 0.01 else 0.0)

        if bal is None:
            rows = [("余额还没拿到", 11, "bold"),
                    ("今日 %s ｜ %s tok" % (money(d_today),
                                          tok(s.get("today_tokens"))), 9, "normal"),
                    ("本月 %s ｜ %s tok" % (money(d_month),
                                          tok(s.get("month_tokens"))), 9, "normal"),
                    ("累计 %s ｜ %d 次%s" % (money(d_total), s["count"],
                                           ext_note),
                     9, "normal"),
                    ("点右键 → 刷新余额", 8, "normal")]
        else:
            rows = [("余额 ¥%.2f" % bal, 11, "bold"),
                    ("今日 %s%s ｜ %s tok" % (money(d_today),
                                             pct(d_today),
                                             tok(s.get("today_tokens"))),
                     9, "normal"),
                    ("本月 %s%s ｜ %s tok" % (money(d_month),
                                             pct(d_month),
                                             tok(s.get("month_tokens"))),
                     9, "normal"),
                    ("累计 %s ｜ %d 次%s" % (money(d_total), s["count"],
                                           ext_note),
                     9, "normal")]
        try:
            peak, _why, nxt = core.peak_state()
        except Exception:
            peak, nxt = False, ""
        if peak:
            rows.append(("⚠ 高峰中 · 单价 2 倍%s" % (
                " · %s 回落" % nxt if nxt else ""), 8, "normal"))
        else:
            rows.append(("低谷价 · 半价%s" % (
                " · %s 起涨价" % nxt if nxt else " · 全天"), 8, "normal"))
        self.show_bubble("", lines=rows, ms=6500)
        if bal is None and b.has_key():
            try:
                self.app.refresh_balance_async()
            except Exception:
                pass

    def _balance_dropped(self, drop, now_bal):
        """余额掉了：不管哪个软件花的，都在这儿说一声。"""
        def show():
            self.show_bubble("余额掉了 %s" % money(drop),
                             "现在剩 ¥%.2f · 有软件在用这个账号" % now_bal,
                             ms=5000)
        try:
            self.root.after(0, show)
        except Exception:
            pass

    def _open_dash(self):
        """用量大屏：本地代理的 /dash 页面，浏览器打开。"""
        port = int(self.cfg.get("listen_port", 8977) or 8977)
        webbrowser.open("http://127.0.0.1:%d/dash" % port)

    def _watch_peak(self):
        """峰谷切换时在气泡里提醒一次（只在状态变化时说，不啰嗦）。"""
        try:
            peak, _why, _nxt = core.peak_state()
        except Exception:
            self.root.after(120000, self._watch_peak)
            return
        if self._peak_last is None:
            self._peak_last = peak
            if peak and self.cfg.get("chatter", True):
                self.show_bubble("现在收高价", "9–12 / 14–18 是高峰，能等就等等", ms=5000)
        elif peak != self._peak_last:
            self._peak_last = peak
            if self.cfg.get("chatter", True):
                if peak:
                    self.show_bubble("高峰时段到了",
                                     "接下来单价翻倍，能等就等等", ms=6000)
                else:
                    self.show_bubble("回到低谷价了",
                                     "现在跑便宜一半", ms=5000)
        self.root.after(60000, self._watch_peak)

    def _refresh_balance(self):
        if not self.app.balance.has_key():
            self.show_bubble("还没填 API Key",
                             "右键 → 设置 → 计费与代理，填一次就记住", ms=6000)
            return
        self.show_bubble("正在查余额…", ms=1500)
        self.app.refresh_balance_async()

    def _copy_stats(self):
        s = self.app.ledger.snapshot()
        ea = float(s.get("ext_total") or 0)
        txt = "今日 %s｜本月 %s｜累计 %s｜共 %d 次" % (
            money(float(s["today"]) + float(s.get("ext_today") or 0)),
            money(float(s["month"]) + float(s.get("ext_month") or 0)),
            money(float(s["total"]) + ea), s["count"])
        if ea > 0.0005:
            txt += "｜外部软件 %s（估算）" % money(ea)
        self.root.clipboard_clear()
        self.root.clipboard_append(txt)
        self.show_bubble("统计已复制", txt)

    def _open_path(self, path):
        try:
            os.startfile(path)
        except Exception as e:
            self.show_bubble("打不开这个文件", str(e))

    def _open_data(self):
        self._open_path(self.app.data_dir)

    def _open_config(self):
        self._open_path(os.path.join(BASE_DIR, "config.json"))

    def _open_pricing(self):
        self._open_path(os.path.join(BASE_DIR, "pricing.json"))

    def _reload(self):
        try:
            self.app.reload()
            self.show_bubble("配置已重载", "价格表和端口按新文件来了")
        except Exception as e:
            self.show_bubble("重载失败", str(e))

    def _reset_pos(self):
        self.cfg["position"] = None
        x, y = self.anchor_xy()
        self.root.geometry("%dx%d+%d+%d" % (self.W, self.H, x, y))
        self.cfg["position"] = [x, y]
        self.app.save_config()
        self.show_bubble("回到老位置了")

    def _show_pos(self):
        x, y = self.root.winfo_x(), self.root.winfo_y()
        self.show_bubble("我在这儿", "x=%d  y=%d" % (x, y))

    def _toggle_top(self):
        v = bool(self.var_top.get())
        self.root.attributes("-topmost", v)
        self.cfg["topmost"] = v
        self.app.save_config()

    def _toggle_lock(self):
        self._locked = bool(self.var_lock.get())
        self.show_bubble("位置锁住了" if self._locked else "可以随便拖了")

    def _set_opacity(self, v):
        self.cfg["opacity"] = float(v)
        self._apply_layered()
        self.app.save_config()
        self.var_opacity.set(float(v))

    def _open_settings(self):
        from settings import SettingsWindow
        w = SettingsWindow(self)
        w.top._sw = w          # 给自动化截图用
        return w

    def _detail(self):
        win = tk.Toplevel(self.root)
        win.title("小鱼的账本")
        win.geometry("640x380")
        win.configure(bg=BUBBLE_BG)
        txt = tk.Text(win, bg=BUBBLE_BG, fg="#41505F", font=("Consolas", 9),
                      relief="flat", padx=10, pady=8)
        txt.pack(fill="both", expand=True)
        rows = self.app.ledger.tail(80)
        lines = ["%-17s %-16s %9s %9s %8s %10s" %
                 ("时间", "模型", "命中", "未命中", "输出", "花费")]
        for r in reversed(rows):
            lines.append("%-17s %-16s %9d %9d %8d %10s" % (
                str(r.get("ts", ""))[5:16].replace("T", " "),
                str(r.get("model", ""))[:16],
                int(r.get("hit_tokens") or 0), int(r.get("miss_tokens") or 0),
                int(r.get("out_tokens") or 0), money(r.get("cost"))))
        if len(lines) == 1:
            lines.append("还没有记录，去客户端里发一句话试试～")
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")

    # ---------------- 右键菜单 ----------------
    def _menu(self, e):
        self._init_menu_vars()
        self._popup = PopupMenu(self.root, self.build_menu())
        self._popup.show(e)

    def _init_menu_vars(self):
        if not hasattr(self, "var_top"):
            self.var_top = tk.BooleanVar(value=bool(self.cfg.get("topmost", True)))
            self.var_lock = tk.BooleanVar(value=False)
            self.var_opacity = tk.DoubleVar(
                value=float(self.cfg.get("opacity", 1.0) or 1.0))
        self.var_top.set(bool(self.cfg.get("topmost", True)))
        self.var_lock.set(bool(self._locked))
        self.var_opacity.set(float(self.cfg.get("opacity", 1.0) or 1.0))

    def build_menu(self):
        """返回自绘菜单的节点树，结构对齐 dsh-pet 的 modern-default-v1。"""
        self._init_menu_vars()
        s = self.app.ledger.snapshot()
        bal = self.app.balance.value
        bal_txt = ("余额 %s%.2f" % ("¥" if bal[0] == "CNY" else "$", bal[1])
                   if bal else "余额 — 待获取")

        opacity_sub = [
            {"t": "head", "label": "不透明度"},
            {"t": "item", "label": "100%", "hot": "●" if self.var_opacity.get() >= 0.99 else "",
             "cmd": lambda: self._set_opacity(1.0)},
            {"t": "item", "label": "90%", "hot": "●" if 0.85 <= self.var_opacity.get() < 0.99 else "",
             "cmd": lambda: self._set_opacity(0.9)},
            {"t": "item", "label": "75%", "hot": "●" if 0.7 <= self.var_opacity.get() < 0.85 else "",
             "cmd": lambda: self._set_opacity(0.75)},
            {"t": "item", "label": "60%", "hot": "●" if self.var_opacity.get() < 0.7 else "",
             "cmd": lambda: self._set_opacity(0.60)},
        ]

        size_sub = [{"t": "head", "label": "形象大小"}]
        for n in SIZES:
            size_sub.append({
                "t": "item", "label": "%d px" % n,
                "hot": "●" if n == self.size else "",
                "cmd": lambda n=n: self._quick_size(n)})

        return [
            {"t": "head", "label": "🐟  DeepSeek 花费"},
            {"t": "item", "label": "📊 用量大屏（浏览器）", "cmd": self._open_dash},
            {"t": "item", "label": "用量卡（点我 / 单击也能看）", "cmd": self._summary},
            {"t": "info", "label": bal_txt},
            {"t": "info", "label": "今日 %s ｜ 本月 %s ｜ 共 %d 次" % (
                money(float(s["today"]) + float(s.get("ext_today") or 0)),
                money(float(s["month"]) + float(s.get("ext_month") or 0)),
                s["count"])},
            {"t": "sep"},
            {"t": "item", "label": "刷新余额", "cmd": self._refresh_balance},
            {"t": "item", "label": "去充值",
             "cmd": lambda: webbrowser.open("https://platform.deepseek.com/top_up")},
            {"t": "item", "label": "用量页面",
             "cmd": lambda: webbrowser.open("https://platform.deepseek.com/usage")},
            {"t": "item", "label": "调用明细", "cmd": self._detail, "sub": [
                {"t": "info", "label": "累计 %s ｜ 本月 %s" % (
                    money(s["total"]), money(s["month"]))},
                {"t": "sep"},
                {"t": "item", "label": "打开明细窗口…", "cmd": self._detail},
                {"t": "item", "label": "复制统计", "cmd": self._copy_stats},
                {"t": "item", "label": "打开账本文件夹", "cmd": self._open_data},
            ]},
            {"t": "item", "label": "动作", "sub": [
                {"t": "item", "label": "弹一下", "cmd": self.bounce},
                {"t": "item", "label": "连弹三下", "cmd": self.bounce3},
                {"t": "item", "label": "冒泡泡", "cmd": self.blow_bubbles},
                {"t": "item", "label": "打盹（Zzz）", "cmd": self.nap},
                {"t": "item", "label": "睡一会儿", "cmd": self._sleep},
                {"t": "item", "label": "碎碎念一句",
                 "cmd": lambda: self.show_bubble(self._phrase(), self._last_line())},
            ]},
            {"t": "item", "label": "显示位置", "sub": [
                {"t": "item", "label": "回到右下角", "cmd": self._reset_pos},
                {"t": "item", "label": "当前位置", "cmd": self._show_pos},
                {"t": "sep"},
                {"t": "item", "label": "大小", "sub": size_sub},
                {"t": "item", "label": "不透明度", "sub": opacity_sub},
            ]},
            {"t": "sep"},
            {"t": "check", "label": "始终置顶", "var": self.var_top, "cmd": self._toggle_top},
            {"t": "check", "label": "锁定位置", "var": self.var_lock, "cmd": self._toggle_lock},
            {"t": "sep"},
            {"t": "item", "label": "设置…", "cmd": self._open_settings, "hot": "Ctrl+左键"},
            {"t": "item", "label": "重载配置", "cmd": self._reload},
            {"t": "sep"},
            {"t": "item", "label": "退出小鱼", "cmd": self.app.quit},
        ]

    def _quick_size(self, n):
        self.cfg["fish_size"] = n
        self.apply_settings()

    # ---------------- 轮询 ----------------
    def _poll_events(self):
        rec = None
        while True:
            try:
                rec = self.app.events.get_nowait()
            except Exception:
                break
        if rec is not None:
            if self._napping:             # 有钱进账，先醒一醒
                self._end_nap()
                self._schedule_action()
            self.bounce()
            self.blow_bubbles()
            s = self.app.ledger.snapshot()
            name = (rec.get("model") or "").replace("deepseek-", "").strip()
            detail = []
            if name:
                detail.append("%s %s" % (name, "峰" if rec.get("peak") else "谷"))
            detail.append("今日 %s" % money(s["today"]))
            if self.cfg.get("show_balance", True):
                detail.append(self._balance_line().replace("余额 ", ""))
            self.show_bubble("花了 %s" % money(rec.get("cost")),
                             " ｜ ".join(detail), ms=3000)
        self.root.after(600, self._poll_events)