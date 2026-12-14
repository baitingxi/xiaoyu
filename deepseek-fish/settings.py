# -*- coding: utf-8 -*-
"""设置面板 —— Fluent 风：左侧导航 + 右侧白色分组卡片。

从右键菜单「设置…」或 Ctrl+左键点小鱼打开。
改完点右下角「保存」，立即生效（端口/间隔需要重启）。
"""
import os
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

import dpi                      # noqa: E402

ANCHORS = [("br", "右下角"), ("bl", "左下角"), ("tr", "右上角"), ("tl", "左上角")]

SIZES = [160, 200, 240, 280, 320, 360, 400, 440, 480, 560, 640, 720]
SIZE_MIN, SIZE_MAX, SIZE_STEP = 160, 480, 20

DEFAULTS = {
    "fish_size": 240,
    "opacity": 1.0,
    "anchor": "br",
    "offset_x": 40,
    "offset_y": 60,
    "show_balance": True,
    "chatter": True,
    "topmost": True,
    "autostart": False,
    "listen_port": 8977,
    "balance_refresh_seconds": 120,
    "inject_stream_usage": True,
    "gravity": 1.0,
    "elasticity": 0.35,
    "action_freq": 1.0,
    "persona": "",
    "persona_idle": "",
    "recharge_total": 0.0,
}

# 配色（对齐 Fluent / Win11 设置页）
BG = "#F3F4F6"
NAV_BG = "#EDEFF2"
CARD = "#FFFFFF"
BORDER = "#E1E5EA"
TEXT = "#1F2933"
MUTED = "#6B7684"
ACCENT = "#2E7CF6"
ACCENT_D = "#1D6BE0"
NAV_HOVER = "#E3E8EF"
NAV_ON = "#FFFFFF"


def startup_bat_path():
    base = os.path.join(os.environ.get("APPDATA", ""),
                        r"Microsoft\Windows\Start Menu\Programs\Startup")
    return os.path.join(base, "deepseek-fish.bat")


def set_autostart(on):
    """开机自启：往启动文件夹塞一个调 pythonw 的 bat，不写注册表。"""
    path = startup_bat_path()
    try:
        if on:
            pyw = sys.executable
            if pyw.lower().endswith("python.exe"):
                cand = pyw[:-10] + "pythonw.exe"
                pyw = cand if os.path.exists(cand) else pyw
            body = ('@echo off\r\n'
                    'cd /d "%s"\r\n'
                    'start "" "%s" "%s"\r\n'
                    % (BASE_DIR, pyw, os.path.join(BASE_DIR, "fish.py")))
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(body)
        elif os.path.exists(path):
            os.remove(path)
        return True, ""
    except OSError as e:
        return False, str(e)


class SettingsWindow:
    def __init__(self, fish_win):
        self.fw = fish_win
        self.app = fish_win.app
        self.cfg = self.app.cfg
        self.pages = {}
        self._pages_cv = set()
        self.navs = {}
        self.current = None

        self.top = tk.Toplevel(fish_win.root)
        self.top.title("设置")
        self.top.configure(bg=BG)
        self.top.geometry("%dx%d" % (dpi.px(880), dpi.px(640)))
        self.top.minsize(dpi.px(760), dpi.px(560))
        # 设置页就是普通窗口：能被别的应用盖住，也能正常最小化，
        # 只在打开的一瞬间抬到最前面，免得点开还被小鱼挡着
        self.top.attributes("-topmost", False)
        self.top.lift()
        self.top.focus_force()

        style = ttk.Style(self.top)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("TButton", font=("Microsoft YaHei", 9))
        style.configure("TCheckbutton", background=CARD,
                        font=("Microsoft YaHei", 9))
        style.configure("TCombobox", font=("Microsoft YaHei", 9))

        self._vars()
        self._build()
        self.load_from_cfg()
        try:
            self.top.bind_all("<MouseWheel>", self._on_wheel)
        except Exception:
            pass
        self._center()
        self.top.after(120, lambda: self.top.focus_force())

    # ---------------- 变量 ----------------
    def _vars(self):
        self.v_size = tk.IntVar(value=240)
        self.v_opacity = tk.DoubleVar(value=1.0)
        self.v_anchor = tk.StringVar(value="右下角")
        self.v_ox = tk.IntVar(value=40)
        self.v_oy = tk.IntVar(value=60)
        self.v_balance = tk.BooleanVar(value=True)
        self.v_chatter = tk.BooleanVar(value=True)
        self.v_top = tk.BooleanVar(value=True)
        self.v_autostart = tk.BooleanVar(value=False)
        self.v_port = tk.IntVar(value=8977)
        self.v_interval = tk.IntVar(value=120)
        self.v_inject = tk.BooleanVar(value=True)
        self.v_gravity = tk.DoubleVar(value=1.0)
        self.v_elastic = tk.DoubleVar(value=0.35)
        self.v_freq = tk.DoubleVar(value=1.0)
        self.v_recharge = tk.StringVar(value="")
        self.v_key = tk.StringVar(value="")

    def _center(self):
        self.top.update_idletasks()
        w, h = self.top.winfo_width(), self.top.winfo_height()
        sw, sh = self.top.winfo_screenwidth(), self.top.winfo_screenheight()
        if w > sw - 40:
            w = sw - 40
            self.top.geometry("%dx%d" % (w, min(h, sh - 80)))
            self.top.update_idletasks()
            w, h = self.top.winfo_width(), self.top.winfo_height()
        x = max(20, min((sw - w) // 2, sw - w - 20))
        y = max(20, min((sh - h) // 2 - 30, sh - h - 40))
        self.top.geometry("+%d+%d" % (x, y))

    # ---------------- 骨架 ----------------
    def _build(self):
        # 顶部标题条
        head = tk.Frame(self.top, bg=BG, height=dpi.px(54))
        head.pack(fill="x", side="top")
        head.pack_propagate(False)
        tk.Label(head, text="设置", bg=BG, fg=TEXT,
                 font=("Microsoft YaHei", 14, "bold")).pack(side="left",
                                                            padx=dpi.px(18))
        tk.Button(head, text="打开配置文件夹", command=self._open_dir,
                  bg=CARD, fg=TEXT, relief="flat", bd=0, padx=dpi.px(12),
                  pady=dpi.px(4),
                  font=("Microsoft YaHei", 9), cursor="hand2",
                  activebackground=NAV_HOVER).pack(side="right", padx=dpi.px(18))

        body = tk.Frame(self.top, bg=BG)
        body.pack(fill="both", expand=True, padx=dpi.px(14), pady=(0, dpi.px(8)))

        # 左导航
        nav = tk.Frame(body, bg=NAV_BG, width=dpi.px(168))
        nav.pack(side="left", fill="y", padx=(0, dpi.px(12)))
        nav.pack_propagate(False)
        for key, label in (("general", "通用设置"),
                           ("pet", "桌宠配置"),
                           ("look", "外观与位置"),
                           ("billing", "计费与代理"),
                           ("about", "关于")):
            item = tk.Label(nav, text="   " + label, bg=NAV_BG, fg=TEXT,
                            anchor="w", padx=dpi.px(12), pady=dpi.px(9),
                            font=("Microsoft YaHei", 10), cursor="hand2")
            item.pack(fill="x", padx=dpi.px(6), pady=dpi.px(1))
            item.bind("<Button-1>", lambda e, k=key: self._show(k))
            item.bind("<Enter>", lambda e, w=item, k=key:
                      w.config(bg=NAV_ON if self.current == k else NAV_HOVER))
            item.bind("<Leave>", lambda e, w=item, k=key:
                      w.config(bg=NAV_ON if self.current == k else NAV_BG))
            self.navs[key] = item

        # 右侧内容区
        self.holder = tk.Frame(body, bg=BG)
        self.holder.pack(side="left", fill="both", expand=True)

        self._page_general()
        self._page_pet()
        self._page_look()
        self._page_billing()
        self._page_about()
        self._show("general")

        # 底部操作条
        bar = tk.Frame(self.top, bg=BG)
        bar.pack(fill="x", side="bottom", padx=14, pady=(0, 12))
        self.lbl_hint = tk.Label(bar, text="", bg=BG, fg=MUTED, anchor="w",
                                 font=("Microsoft YaHei", 9))
        self.lbl_hint.pack(side="left")
        tk.Button(bar, text="保存", command=self.apply, bg=ACCENT, fg="white",
                  relief="flat", bd=0, padx=22, pady=6, cursor="hand2",
                  font=("Microsoft YaHei", 9, "bold"),
                  activebackground=ACCENT_D,
                  activeforeground="white").pack(side="right")
        tk.Button(bar, text="取消", command=self.top.destroy, bg=CARD, fg=TEXT,
                  relief="flat", bd=0, padx=18, pady=6, cursor="hand2",
                  font=("Microsoft YaHei", 9),
                  activebackground=NAV_HOVER).pack(side="right", padx=8)
        tk.Button(bar, text="恢复默认", command=self.restore, bg=CARD, fg=TEXT,
                  relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
                  font=("Microsoft YaHei", 9),
                  activebackground=NAV_HOVER).pack(side="right", padx=8)

    # ---------------- 组件小工具 ----------------
    def _card(self, parent, title, hint=""):
        box = tk.Frame(parent, bg=CARD, highlightbackground=BORDER,
                       highlightthickness=1)
        box.pack(fill="x", padx=dpi.px(2), pady=(0, dpi.px(10)))
        inner = tk.Frame(box, bg=CARD)
        inner.pack(fill="x", padx=dpi.px(16), pady=dpi.px(12))
        row = tk.Frame(inner, bg=CARD)
        row.pack(fill="x")
        tk.Label(row, text=title, bg=CARD, fg=TEXT,
                 font=("Microsoft YaHei", 10, "bold")).pack(side="left")
        if hint:
            tk.Label(row, text=hint, bg=CARD, fg=MUTED,
                     font=("Microsoft YaHei", 8)).pack(side="left", padx=8)
        tk.Frame(inner, bg=BORDER, height=1).pack(fill="x", pady=(dpi.px(8), 0))
        body = tk.Frame(inner, bg=CARD)
        body.pack(fill="x", pady=(dpi.px(8), 0))
        return body

    def _line(self, parent, text, make, sub=""):
        r = tk.Frame(parent, bg=CARD)
        r.pack(fill="x", pady=dpi.px(4))
        widget = make(r)                    # 控件必须建在这一行里，否则会掉到卡片底部
        widget.pack(side="right")
        col = tk.Frame(r, bg=CARD)
        col.pack(side="left", fill="x", expand=True)
        tk.Label(col, text=text, bg=CARD, fg=TEXT, anchor="w",
                 font=("Microsoft YaHei", 9)).pack(anchor="w")
        if sub:
            tk.Label(col, text=sub, bg=CARD, fg=MUTED, anchor="w",
                     font=("Microsoft YaHei", 8)).pack(anchor="w")
        return r

    def _slider(self, parent, var, lo, hi, step, length=None, cb=None):
        """ttk 滑条 + 吸附到 step 的整数倍（tk 原生滑条的把手是白的，在卡片上看不见）。"""
        s = ttk.Scale(parent, from_=lo, to=hi, orient="horizontal",
                      length=length or dpi.px(520), variable=var,
                      command=lambda v: self._snap(var, v, step, cb))
        return s

    def _snap(self, var, v, step, cb):
        try:
            n = round(float(v) / step) * step
        except Exception:
            return
        n = int(n) if step >= 1 else round(n, 2)
        try:
            same = abs(float(var.get()) - n) < 1e-9
        except Exception:
            same = False
        if not same:
            var.set(n)
        if cb:
            cb(n)

    def _check(self, parent, text, var):
        c = ttk.Checkbutton(parent, text=text, variable=var)
        c.pack(anchor="w", pady=3)
        return c

    def _spin(self, parent, var, a, b, step=1):
        return ttk.Spinbox(parent, from_=a, to=b, increment=step,
                           textvariable=var, width=8,
                           font=("Microsoft YaHei", 9))

    def _page(self, key):
        """每页一个可滚动的画布：卡片多了就往下滚，面板高度不用变。"""
        cv = tk.Canvas(self.holder, bg=BG, highlightthickness=0, bd=0)
        inner = tk.Frame(cv, bg=BG)
        win = cv.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>",
                   lambda e, c=cv: c.configure(scrollregion=c.bbox("all")))
        cv.bind("<Configure>",
                lambda e, c=cv, w=win: c.itemconfigure(w, width=e.width))
        cv.inner = inner
        self._pages_cv.add(cv)
        self.pages[key] = cv
        return inner

    def _on_wheel(self, e):
        try:
            w = self.top.winfo_containing(e.x_root, e.y_root)
        except Exception:
            return
        while w is not None:
            if w in self._pages_cv:
                w.yview_scroll(int(-1 * (e.delta / 120)), "units")
                return
            w = getattr(w, "master", None)

    # ---------------- 各页 ----------------
    def _page_general(self):
        f = self._page("general")
        b = self._card(f, "启动", "开机后自动出现")
        self._check(b, "开机自启（放进启动文件夹，不写注册表）", self.v_autostart)
        self._check(b, "始终显示在其他窗口上方", self.v_top)

        b2 = self._card(f, "提醒", "和花钱有关的小提醒")
        self._check(b2, "显示账户余额", self.v_balance)
        self._check(b2, "点击时碎碎念一句", self.v_chatter)

    def _page_pet(self):
        f = self._page("pet")
        b = self._card(f, "形象", "蓝色鲸鱼娘")
        r = tk.Frame(b, bg=CARD)
        r.pack(fill="x", pady=(0, 6))
        self.lbl_size_prev = tk.Label(r, text="当前 %d px" % self.v_size.get(),
                                      bg=CARD, fg=MUTED,
                                      font=("Microsoft YaHei", 8))
        self.lbl_size_prev.pack(side="left")
        self.lbl_size = tk.Label(r, text="%d" % self.v_size.get(), bg=CARD,
                                 fg=ACCENT, font=("Microsoft YaHei", 10, "bold"))
        self.lbl_size.pack(side="right")
        sc = self._slider(b, self.v_size, SIZE_MIN, SIZE_MAX, SIZE_STEP,
                          cb=self._on_size)
        sc.pack(fill="x", pady=(2, 4))
        tk.Label(b, text="拖动滑条，松手后小鱼立刻换尺寸（%d–%d px）"
                         % (SIZE_MIN, SIZE_MAX),
                 bg=CARD, fg=MUTED, font=("Microsoft YaHei", 8)).pack(anchor="w")

        b2 = self._card(f, "位置", "贴着屏幕的哪个角")
        self._line(b2, "贴哪个角",
                   lambda p: ttk.Combobox(p, textvariable=self.v_anchor,
                                          values=[n for _, n in ANCHORS],
                                          state="readonly", width=10,
                                          font=("Microsoft YaHei", 9)))
        self._line(b2, "水平偏移（px）",
                   lambda p: self._spin(p, self.v_ox, 0, 4000, 10))
        self._line(b2, "垂直偏移（px）",
                   lambda p: self._spin(p, self.v_oy, 0, 4000, 10))
        tk.Button(b2, text="回到右下角", command=self._reset_pos, bg=CARD,
                  fg=ACCENT, relief="flat", bd=0, padx=2, pady=4,
                  font=("Microsoft YaHei", 9), cursor="hand2").pack(anchor="w",
                                                                    pady=(6, 0))

        b3 = self._card(f, "透明度", "")
        r = tk.Frame(b3, bg=CARD)
        r.pack(fill="x")
        self.lbl_op = tk.Label(r, text="100%", bg=CARD, fg=TEXT,
                               font=("Microsoft YaHei", 9))
        self.lbl_op.pack(side="right")
        self._slider(b3, self.v_opacity, 0.40, 1.00, 0.05,
                     cb=lambda n: self.lbl_op.config(
                         text="%d%%" % (float(n) * 100))).pack(fill="x")

        # ---- 物理与动作：照 dsh-pet 那套参数，落到我们自己的窗口上 ----
        b4 = self._card(f, "物理与动作", "自己走路、落地弹跳、多久动一次")
        for text, var, lo, hi, step, fmt in (
                ("重力", self.v_gravity, 0.0, 3.0, 0.1, "%.1f"),
                ("弹性", self.v_elastic, 0.0, 0.9, 0.05, "%.2f"),
                ("动作频率", self.v_freq, 0.3, 3.0, 0.1, "%.1f×")):
            row = tk.Frame(b4, bg=CARD)
            row.pack(fill="x", pady=(dpi.px(2), 0))
            tk.Label(row, text=text, bg=CARD, fg=TEXT, anchor="w",
                     font=("Microsoft YaHei", 9)).pack(side="left")
            val = tk.Label(row, text=fmt % var.get(), bg=CARD, fg=ACCENT,
                           font=("Microsoft YaHei", 9, "bold"))
            val.pack(side="right")
            self._slider(b4, var, lo, hi, step,
                         cb=lambda n, l=val, f=fmt: l.config(text=f % float(n))
                         ).pack(fill="x")
        tk.Label(b4, text="重力 0 就是不会掉下来；松手后按弹性和重力落回地面。",
                 bg=CARD, fg=MUTED, font=("Microsoft YaHei", 8),
                 wraplength=dpi.px(560), justify="left").pack(anchor="w",
                                                              pady=(dpi.px(2), 0))

        # ---- 人设：碎碎念说什么 ----
        b5 = self._card(f, "碎碎念", "每行一句；点它时说「点击」里的，自己冒出来时说「自动」里的")
        tk.Label(b5, text="点击时说（撒娇/俏皮）", bg=CARD, fg=MUTED,
                 font=("Microsoft YaHei", 8)).pack(anchor="w")
        self.txt_persona = tk.Text(b5, height=4, relief="flat", bd=0,
                                   bg="#FBFCFD", fg=TEXT, wrap="char",
                                   font=("Microsoft YaHei", 9),
                                   insertbackground=TEXT,
                                   highlightthickness=1,
                                   highlightbackground=BORDER)
        self.txt_persona.pack(fill="x", pady=(dpi.px(2), dpi.px(6)))
        tk.Label(b5, text="自动冒出来时说（关心/陪伴）", bg=CARD, fg=MUTED,
                 font=("Microsoft YaHei", 8)).pack(anchor="w")
        self.txt_idle = tk.Text(b5, height=4, relief="flat", bd=0,
                                bg="#FBFCFD", fg=TEXT, wrap="char",
                                font=("Microsoft YaHei", 9),
                                insertbackground=TEXT,
                                highlightthickness=1,
                                highlightbackground=BORDER)
        self.txt_idle.pack(fill="x", pady=(dpi.px(2), 0))

    def _page_look(self):
        f = self._page("look")
        b = self._card(f, "大小与位置", "等同「桌宠配置」里的设置")
        self._line(b, "形象大小",
                   lambda p: self._spin(p, self.v_size, SIZE_MIN, SIZE_MAX,
                                        SIZE_STEP), "px")
        self._line(b, "贴哪个角",
                   lambda p: ttk.Combobox(p, textvariable=self.v_anchor,
                                          values=[n for _, n in ANCHORS],
                                          state="readonly", width=10,
                                          font=("Microsoft YaHei", 9)))
        self._line(b, "水平偏移（px）",
                   lambda p: self._spin(p, self.v_ox, 0, 4000, 10))
        self._line(b, "垂直偏移（px）",
                   lambda p: self._spin(p, self.v_oy, 0, 4000, 10))

        b2 = self._card(f, "提示气泡", "头顶说话的那个小框")
        tk.Label(b2, text="单击或记账时出现，约 3 秒自动收起；关掉就不显示文字。",
                 bg=CARD, fg=MUTED, font=("Microsoft YaHei", 8),
                 wraplength=dpi.px(560), justify="left").pack(anchor="w")

    def _page_billing(self):
        f = self._page("billing")
        b = self._card(f, "本地代理", "客户端把 Base URL 指到这里")
        self._line(b, "监听端口",
                   lambda p: self._spin(p, self.v_port, 1024, 65535, 1),
                   "改完要重启")
        self._line(b, "余额刷新间隔",
                   lambda p: self._spin(p, self.v_interval, 30, 3600, 30), "秒")
        self._check(b, "流式对话也抓用量（自动补 include_usage）", self.v_inject)

        b2 = self._card(f, "客户端怎么填", "")
        url = "http://127.0.0.1:%d/v1" % int(self.cfg.get("listen_port", 8977))
        tk.Label(b2, text="Base URL：" + url, bg=CARD, fg=TEXT,
                 font=("Consolas", 9), anchor="w").pack(anchor="w", pady=(0, 2))
        tk.Label(b2, text="API Key：填你自己的 DeepSeek Key（代理会原样转发）",
                 bg=CARD, fg=MUTED, font=("Microsoft YaHei", 8),
                 anchor="w").pack(anchor="w")
        tk.Button(b2, text="复制 Base URL", command=lambda: self._copy(url),
                  bg=CARD, fg=ACCENT, relief="flat", bd=0, padx=2, pady=4,
                  font=("Microsoft YaHei", 9), cursor="hand2").pack(anchor="w",
                                                                   pady=(6, 0))

        # 余额查询用的 Key：存本机 data/key.txt，只用来查余额，不参与转发
        b25 = self._card(f, "API Key（查余额用）",
                         "填一次就存在本机，之后开机自动查余额；清空并保存即删除")
        rk = tk.Frame(b25, bg=CARD)
        rk.pack(fill="x", pady=(2, 0))
        tk.Label(rk, text="Key", bg=CARD, fg=TEXT, anchor="w",
                 font=("Microsoft YaHei", 9)).pack(side="left")
        tk.Entry(rk, textvariable=self.v_key, width=46, relief="flat",
                 bg="#FBFCFD", fg=TEXT, font=("Consolas", 8),
                 highlightthickness=1, highlightbackground=BORDER).pack(
                     side="right", fill="x", expand=True)
        row = tk.Frame(b25, bg=CARD)
        row.pack(fill="x", pady=(dpi.px(6), 0))
        tk.Button(row, text="保存并查一次余额", command=self._save_key,
                  bg=ACCENT, fg="white", relief="flat", bd=0, padx=12, pady=4,
                  font=("Microsoft YaHei", 9), cursor="hand2").pack(side="left")
        self.lbl_key = tk.Label(row, text="", bg=CARD, fg=MUTED,
                                font=("Microsoft YaHei", 8), anchor="w")
        self.lbl_key.pack(side="left", padx=dpi.px(10))

        b3 = self._card(f, "充值总额（可选）",
                        "官方接口不给充值记录；填了它，大屏就显示真实充值，不填就按余额+累计估算")
        r = tk.Frame(b3, bg=CARD)
        r.pack(fill="x", pady=(2, 0))
        tk.Label(r, text="累计充值（元）", bg=CARD, fg=TEXT, anchor="w",
                 font=("Microsoft YaHei", 9)).pack(side="left")
        tk.Entry(r, textvariable=self.v_recharge, width=10, relief="flat",
                 bg="#FBFCFD", fg=TEXT, justify="right",
                 font=("Microsoft YaHei", 9),
                 highlightthickness=1, highlightbackground=BORDER).pack(side="right")

    def _save_key(self):
        try:
            import proxy
            key = self.v_key.get().strip()
            b = self.fw.app.balance
            if key:
                proxy.save_key(key)
                b.remember_key(key, persist=True)
                self.fw.app.refresh_balance_async()
                self.lbl_key.config(text="已保存，正在查余额…", fg=MUTED)
                self.top.after(2600, self._show_bal)
            else:
                b.clear_key()
                self.lbl_key.config(text="已清空，余额不再查询", fg=MUTED)
        except Exception as e:
            self.lbl_key.config(text="保存失败：%s" % e, fg="#D9553F")

    def _show_bal(self):
        try:
            b = self.fw.app.balance
            if b.value:
                self.lbl_key.config(text="余额 ¥%.2f" % b.value[1], fg=ACCENT)
            elif b.error:
                self.lbl_key.config(text=str(b.error), fg="#D9553F")
        except Exception:
            pass

    def _page_about(self):
        f = self._page("about")
        b = self._card(f, "DeepSeek 花费显示器", "v1.1")
        for k, val in (("程序目录", BASE_DIR),
                       ("配置文件", os.path.join(BASE_DIR, "config.json")),
                       ("价格表", os.path.join(BASE_DIR, "pricing.json")),
                       ("账本", os.path.join(BASE_DIR, "data", "usage.jsonl"))):
            r = tk.Frame(b, bg=CARD)
            r.pack(fill="x", pady=2)
            tk.Label(r, text=k, bg=CARD, fg=MUTED, width=10, anchor="w",
                     font=("Microsoft YaHei", 8)).pack(side="left")
            tk.Label(r, text=val, bg=CARD, fg=TEXT, anchor="w",
                     font=("Consolas", 8)).pack(side="left")
        b2 = self._card(f, "说明", "")
        tk.Label(b2, text="形象为同人二创，仅本地自用；程序代码 MIT。",
                 bg=CARD, fg=MUTED, font=("Microsoft YaHei", 8),
                 wraplength=dpi.px(560), justify="left").pack(anchor="w")
        tk.Button(b2, text="打开数据文件夹", command=self._open_data, bg=CARD,
                  fg=ACCENT, relief="flat", bd=0, padx=2, pady=4,
                  font=("Microsoft YaHei", 9), cursor="hand2").pack(anchor="w",
                                                                   pady=(6, 0))

    # ---------------- 切换 ----------------
    def _show(self, key):
        if self.current == key:
            return
        for k, f in self.pages.items():
            f.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.current = key
        for k, w in self.navs.items():
            w.config(bg=NAV_ON if k == key else NAV_BG,
                     fg=ACCENT if k == key else TEXT)

    def _on_size(self, v):
        n = int(float(v))
        self.lbl_size.config(text="%d" % n)
        if hasattr(self, "lbl_size_prev"):
            self.lbl_size_prev.config(text="当前 %d px" % n)

    # ---------------- 动作 ----------------
    def _copy(self, txt):
        self.top.clipboard_clear()
        self.top.clipboard_append(txt)
        self.lbl_hint.config(text="已复制：%s" % txt, fg=ACCENT)

    def _open_dir(self):
        try:
            os.startfile(BASE_DIR)
        except Exception:
            pass

    def _open_data(self):
        try:
            os.startfile(os.path.join(BASE_DIR, "data"))
        except Exception:
            pass

    def _reset_pos(self):
        self.cfg["position"] = None
        self.fw._reset_pos()

    # ---------------- 读写 ----------------
    def load_from_cfg(self):
        c = self.cfg
        self.v_size.set(int(c.get("fish_size", 240) or 240))
        self._on_size(self.v_size.get())
        self.v_opacity.set(float(c.get("opacity", 1.0) or 1.0))
        self.lbl_op.config(text="%d%%" % (self.v_opacity.get() * 100))
        anchor = c.get("anchor", "br")
        self.v_anchor.set(dict(ANCHORS).get(anchor, "右下角"))
        self.v_ox.set(int(c.get("offset_x", 40) or 0))
        self.v_oy.set(int(c.get("offset_y", 60) or 0))
        self.v_balance.set(bool(c.get("show_balance", True)))
        self.v_chatter.set(bool(c.get("chatter", True)))
        self.v_top.set(bool(c.get("topmost", True)))
        self.v_autostart.set(os.path.exists(startup_bat_path()))
        self.v_port.set(int(c.get("listen_port", 8977)))
        self.v_interval.set(int(c.get("balance_refresh_seconds", 120)))
        self.v_inject.set(bool(c.get("inject_stream_usage", True)))
        self.v_gravity.set(float(c.get("gravity", 1.0) or 0.0))
        self.v_elastic.set(float(c.get("elasticity", 0.35) or 0.0))
        self.v_freq.set(float(c.get("action_freq", 1.0) or 1.0))
        if hasattr(self, "txt_persona"):
            self.txt_persona.delete("1.0", "end")
            self.txt_persona.insert("1.0", str(c.get("persona") or ""))
        if hasattr(self, "txt_idle"):
            self.txt_idle.delete("1.0", "end")
            self.txt_idle.insert("1.0", str(c.get("persona_idle") or ""))
        r = c.get("recharge_total")
        self.v_recharge.set("" if not r else "%.2f" % float(r))
        try:
            import proxy
            self.v_key.set(proxy.load_key())
        except Exception:
            self.v_key.set("")

    def apply(self):
        old_port = int(self.cfg.get("listen_port", 8977))
        old_interval = int(self.cfg.get("balance_refresh_seconds", 120))

        # Key 单独存 data/key.txt：跟配置分开放，好找好删
        try:
            import proxy
            new_key = self.v_key.get().strip()
            if new_key != proxy.load_key():
                b = self.fw.app.balance
                if new_key:
                    b.remember_key(new_key, persist=True)
                else:
                    b.clear_key()
                self.fw.app.refresh_balance_async()
        except Exception:
            pass

        name2anchor = {n: a for a, n in ANCHORS}
        size = max(SIZE_MIN, min(SIZE_MAX, int(self.v_size.get())))
        self.cfg.update({
            "fish_size": size,
            "opacity": round(float(self.v_opacity.get()), 2),
            "anchor": name2anchor.get(self.v_anchor.get(), "br"),
            "offset_x": int(self.v_ox.get()),
            "offset_y": int(self.v_oy.get()),
            "show_balance": bool(self.v_balance.get()),
            "chatter": bool(self.v_chatter.get()),
            "topmost": bool(self.v_top.get()),
            "listen_port": int(self.v_port.get()),
            "balance_refresh_seconds": int(self.v_interval.get()),
            "inject_stream_usage": bool(self.v_inject.get()),
            "gravity": round(float(self.v_gravity.get()), 2),
            "elasticity": round(float(self.v_elastic.get()), 2),
            "action_freq": round(float(self.v_freq.get()), 2),
            "persona": self.txt_persona.get("1.0", "end").strip(),
            "persona_idle": self.txt_idle.get("1.0", "end").strip(),
            "recharge_total": (float(self.v_recharge.get())
                               if str(self.v_recharge.get()).strip()
                               else 0.0),
        })

        ok, err = set_autostart(bool(self.v_autostart.get()))
        self.cfg["autostart"] = bool(self.v_autostart.get())
        if not ok:
            self.lbl_hint.config(text="开机自启设置失败：%s" % err, fg="#D9553F")

        try:
            self.fw.apply_settings()
        except Exception as e:
            self.lbl_hint.config(text="应用失败：%s" % e, fg="#D9553F")
            return

        if int(self.v_port.get()) != old_port:
            self.lbl_hint.config(
                text="端口已改为 %d，重启小鱼后生效；客户端 Base URL 记得同步改"
                     % int(self.v_port.get()), fg=MUTED)
        elif int(self.v_interval.get()) != old_interval:
            self.lbl_hint.config(text="余额刷新间隔已保存，重启后生效", fg=MUTED)
        else:
            self.lbl_hint.config(text="已保存并生效", fg=ACCENT)

    def restore(self):
        self.cfg.update(DEFAULTS)
        set_autostart(False)
        self.load_from_cfg()
        self.fw.apply_settings()
        self.lbl_hint.config(text="已恢复默认设置", fg=ACCENT)