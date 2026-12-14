# -*- coding: utf-8 -*-
"""DeepSeek 小鱼 —— 入口。

一次启动做两件事：
1. 在 127.0.0.1:8977 起一个计费代理（转发到 api.deepseek.com）
2. 在桌面右下角放一只实时显示花费的鲸鱼娘

用法：
    pythonw fish.py          # 正常用（无控制台）
    python  fish.py --debug  # 排查问题（有控制台和日志）
"""
import argparse
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import traceback
from datetime import datetime
from tkinter import messagebox

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

import dpi                                        # noqa: E402
from core import Billing, Ledger, DATA_DIR, CN_TZ   # noqa: E402
from proxy import (Balance, Proxy, load_key, save_key,          # noqa: E402
                   load_balance_snapshot)
from ui import FishWindow                           # noqa: E402

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
LOG_PATH = os.path.join(DATA_DIR, "fish.log")

DEFAULT_CONFIG = {
    "listen_port": 8977,
    "upstream": "https://api.deepseek.com",
    "balance_refresh_seconds": 120,
    "inject_stream_usage": True,
    "position": None,
    "opacity": 1.0,
    "fish_size": 240,
    "anchor": "br",
    "offset_x": 40,
    "offset_y": 60,
    "show_balance": True,
    "chatter": True,
    "topmost": True,
    "autostart": False,
    "gravity": 1.0,
    "elasticity": 0.35,
    "action_freq": 1.0,
    "persona": "",
    "persona_idle": "",
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update({k: v for k, v in json.load(f).items()
                            if not k.startswith("_")})
        except Exception:
            pass
    return cfg


def log(msg):
    os.makedirs(DATA_DIR, exist_ok=True)
    line = "[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass
    if getattr(sys, "stderr", None):
        try:
            sys.stderr.write(line)
        except Exception:
            pass


class App:
    def __init__(self):
        self.cfg = load_config()
        self.data_dir = DATA_DIR
        os.makedirs(self.data_dir, exist_ok=True)
        self.billing = Billing(os.path.join(BASE_DIR, "pricing.json"))
        self.ledger = Ledger()
        self.upstream = self.cfg["upstream"]
        self.timeout = 300
        self.inject_stream_usage = bool(self.cfg.get("inject_stream_usage", True))
        self.balance = Balance(self.upstream)
        saved = load_key()
        if saved:
            self.balance.remember_key(saved, persist=False)
            b, bts = load_balance_snapshot()      # 上次查到的余额，重启后接着对账
            if b is not None:
                self.balance.value = ("CNY", b)
                self.balance.ts = bts
        self.on_balance_drop = None      # 由界面注册：余额掉钱时弹气泡
        self.events = queue.Queue()
        self.port = int(self.cfg["listen_port"])
        self.root = None
        self.proxy = None
        self._bal_lock = threading.Lock()
        self._ext_credit = 0.0          # 上一窗代理记账多算的部分，带到下一窗抵扣

    @staticmethod
    def now_ms():
        return int(time.time() * 1000)

    def on_record(self, rec):
        self.events.put(rec)

    def refresh_balance_async(self):
        if not self.balance.has_key():
            return
        if not self.cfg.get("show_balance", True):
            return

        def run():
            if not self._bal_lock.acquire(blocking=False):
                return
            try:
                self.balance.fetch()
            finally:
                self._bal_lock.release()
        threading.Thread(target=run, daemon=True).start()

    def save_config(self):
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)
        except OSError as e:
            log("保存配置失败：%s" % e)

    def reload(self):
        """从磁盘重读 config.json 和 pricing.json，不用重启。"""
        fresh = load_config()
        self.cfg.update(fresh)
        self.billing = Billing(os.path.join(BASE_DIR, "pricing.json"))
        self.upstream = self.cfg["upstream"]
        self.inject_stream_usage = bool(self.cfg.get("inject_stream_usage", True))
        self.balance.upstream = self.upstream.rstrip("/")
        log("已重载配置：upstream=%s inject_usage=%s"
            % (self.upstream, self.inject_stream_usage))

    def quit(self):
        self.save_config()
        try:
            if self.proxy:
                self.proxy.stop()
        except Exception:
            pass
        log("小鱼退出")
        if self.root:
            self.root.destroy()

    def _balance_loop(self):
        """定时查余额：不管哪个软件花掉的钱，余额都会掉，这里负责发现。

        余额差里减去账本已经记过的（走本地代理的那部分），剩下的就是
        别的软件直连官方花掉的，单独记到 external.jsonl。
        """
        every = max(20, int(self.cfg.get("balance_refresh_seconds", 120)))
        while True:
            try:
                if self.balance.has_key() and self.cfg.get("show_balance", True):
                    old = self.balance.value[1] if self.balance.value else None
                    old_ts = self.balance.ts
                    if self._bal_lock.acquire(blocking=False):
                        try:
                            self.balance.fetch()
                        finally:
                            self._bal_lock.release()
                    new = self.balance.value[1] if self.balance.value else None
                    new_ts = self.balance.ts
                    if (old is not None and new is not None
                            and new < old - 1e-6):
                        drop = old - new
                        if old_ts and new_ts and new_ts > old_ts:
                            t1 = datetime.fromtimestamp(old_ts, CN_TZ)
                            t2 = datetime.fromtimestamp(new_ts, CN_TZ)
                            proxied = self.ledger.cost_between(t1, t2)
                            # 代理那边记晚了（长请求跨过轮询点）会让这一窗多算，
                            # 差额先存着，下一窗再抵回来
                            ext = drop - proxied + self._ext_credit
                            if ext < 0:
                                self._ext_credit = ext
                            else:
                                self._ext_credit = 0.0
                                if ext > 0.0005:
                                    self.ledger.add_external(ext, drop, proxied)
                                    log("外部花费 +%.4f（余额掉 %.4f，代理记账 %.4f）"
                                        % (ext, drop, proxied))
                        cb = self.on_balance_drop
                        if cb:
                            cb(drop, new)
            except Exception as e:
                log("余额轮询异常：%s" % e)
            time.sleep(every)


def port_in_use(port):
    """有人在这个端口上接客，说明已经有一只小鱼在跑了。"""
    import socket
    s = socket.socket()
    s.settimeout(0.4)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()

    app = App()
    if args.port:
        app.port = args.port

    ok, sc = dpi.enable()          # 必须在 tk.Tk() 之前，否则画面还是会被系统拉伸糊掉
    log("DPI 感知=%s 缩放=%.2f" % (ok, sc))

    root = tk.Tk()
    root.withdraw()

    if port_in_use(app.port):
        log("端口 %d 已被占用，判定为已有实例" % app.port)
        messagebox.showinfo(
            "小鱼已经在跑了",
            "屏幕右下角那只就是它，不用再开一只。\n\n"
            "想重启，先双击「停止小鱼.bat」。")
        return 0

    last = None
    for _ in range(4):                      # 刚被杀掉的实例偶尔还没释放端口，重试几次
        try:
            app.proxy = Proxy(app, app.port, app.upstream)
            app.proxy.start()
            last = None
            break
        except OSError as e:
            last = e
            time.sleep(0.5)
    if last is not None:
        log("代理启动失败：%s" % last)
        messagebox.showerror(
            "小鱼没能下水",
            "端口 %d 起不来，可能是别的程序占着。\n\n"
            "· 把 config.json 里的 listen_port 改成 8978\n"
            "· 客户端的 Base URL 同步改成 http://127.0.0.1:8978/v1\n\n"
            "原始错误：%s" % (app.port, last))
        return 1

    log("代理已启动 http://127.0.0.1:%d -> %s" % (app.port, app.upstream))
    app.root = root
    win = FishWindow(root, app)                      # noqa: F841
    root.protocol("WM_DELETE_WINDOW", app.quit)
    if app.balance.has_key():
        app.refresh_balance_async()                  # 启动就先查一次，不用等客户端发请求
    threading.Thread(target=app._balance_loop, daemon=True).start()

    def _crash(exc, val, tb):
        log("界面异常：%s" % "".join(traceback.format_exception(exc, val, tb)))
    root.report_callback_exception = _crash

    try:
        root.mainloop()
    except KeyboardInterrupt:
        app.quit()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        log("启动失败：\n%s" % traceback.format_exc())
        raise