# -*- coding: utf-8 -*-
"""本地计费代理。

Qoder / Cherry Studio 等客户端把 Base URL 指向 http://127.0.0.1:8977，
请求原样转发给 https://api.deepseek.com，回来后从响应里的 usage 字段
读 token 数，按 pricing.json 算出这次花了多少钱。

- 不落盘 API Key（只在内存里留一份给余额查询）
- 强制 Accept-Encoding: identity，保证能解析响应体
- 流式请求自动补 stream_options.include_usage，让最后的 usage 块回来
"""
import http.server
import json
import os
import socket
import socketserver
import threading
import time
import urllib.error
import urllib.request

import core

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SKIP_REQ_HEADERS = {"host", "content-length", "accept-encoding", "connection",
                    "transfer-encoding", "keep-alive", "proxy-connection"}
SKIP_RESP_HEADERS = {"content-length", "transfer-encoding", "connection",
                     "keep-alive", "content-encoding", "server", "date"}


def normalize_usage(usage):
    """把 OpenAI 风格和 Anthropic 风格的 usage 统一成一套字段。"""
    if not isinstance(usage, dict):
        return None
    if "input_tokens" in usage or "output_tokens" in usage:      # Anthropic 格式
        cache_read = int(usage.get("cache_read_input_tokens") or 0)
        cache_write = int(usage.get("cache_creation_input_tokens") or 0)
        prompt = int(usage.get("input_tokens") or 0) + cache_read + cache_write
        out = int(usage.get("output_tokens") or 0)
        return {"prompt_tokens": prompt, "completion_tokens": out,
                "total_tokens": prompt + out,
                "prompt_cache_hit_tokens": cache_read,
                "prompt_cache_miss_tokens": prompt - cache_read}
    if not any(k in usage for k in ("prompt_tokens", "completion_tokens")):
        return None
    return usage


KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "key.txt")
BAL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "balance.json")


def _save_balance_snapshot(balance, ts):
    """把最近一次查到的余额落盘，重启后还能接着跟账本对账。"""
    try:
        os.makedirs(os.path.dirname(BAL_FILE), exist_ok=True)
        with open(BAL_FILE, "w", encoding="utf-8") as f:
            json.dump({"balance": float(balance), "ts": float(ts)}, f)
    except OSError:
        pass


def load_balance_snapshot():
    try:
        with open(BAL_FILE, "r", encoding="utf-8") as f:
            obj = json.load(f)
        return float(obj.get("balance")), float(obj.get("ts"))
    except (OSError, ValueError, TypeError):
        return None, None


def load_key():
    """读本机保存的 API Key（只用来查余额，不参与转发）。"""
    try:
        with open(KEY_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def save_key(key):
    key = (key or "").strip()
    try:
        os.makedirs(os.path.dirname(KEY_FILE), exist_ok=True)
        if not key:
            if os.path.exists(KEY_FILE):
                os.remove(KEY_FILE)
            return ""
        with open(KEY_FILE, "w", encoding="utf-8") as f:
            f.write(key)
    except OSError:
        pass
    return key


class Balance:
    """余额查询：Key 由设置页填入或从客户端请求里学来，落盘到 data/key.txt。"""

    def __init__(self, upstream):
        self.upstream = upstream.rstrip("/")
        self._key = ""
        self.value = None          # (currency, total_balance)
        self.prev = None           # 上一次的余额，用来算“掉了多少”
        self.ts = None             # 本次余额的时间戳，用来跟账本对账
        self.prev_ts = None
        self.error = None
        self._lock = threading.Lock()

    def remember_key(self, key, persist=True):
        key = (key or "").strip()
        if not key:
            return
        with self._lock:
            if key == self._key:
                return
            self._key = key
            self.value = None          # 换 Key 就作废旧余额，避免误报“掉钱”
            self.prev = None
        if persist:
            save_key(key)

    def clear_key(self):
        with self._lock:
            self._key = ""
            self.value = None
            self.prev = None
        save_key("")

    def has_key(self):
        return bool(self._key)

    def fetch(self):
        with self._lock:
            key = self._key
        if not key:
            return None
        req = urllib.request.Request(
            self.upstream + "/user/balance",
            headers={"Authorization": "Bearer " + key, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                obj = json.loads(r.read().decode("utf-8"))
            infos = obj.get("balance_infos") or []
            if infos:
                old = self.value
                self.prev_ts = self.ts
                self.ts = time.time()
                self.value = (infos[0].get("currency", "CNY"),
                              float(infos[0].get("total_balance") or 0))
                self.prev = old[1] if old else None
                self.error = None
                _save_balance_snapshot(self.value[1], self.ts)
                return self.value
            self.error = "余额接口没返回数据"
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                self.error = "Key 无效或无权限（HTTP %s）" % e.code
            else:
                self.error = "余额查询失败 HTTP %s" % e.code
        except Exception as e:
            self.error = "余额查询失败：%s" % e
        return None


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "DeepSeekFish/1.0"
    sys_version = ""

    def log_message(self, fmt, *args):          # 不打日志、不打印请求头
        pass

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def _send_json(self, status, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self._cors()
        self.end_headers()
        self.wfile.write(data)

    def _write_chunk(self, data):
        self.wfile.write(b"%x\r\n" % len(data) + data + b"\r\n")
        self.wfile.flush()

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")

    def do_DELETE(self):
        self._handle("DELETE")

    def _serve_dash(self):
        app = self.server.app
        try:
            with open(os.path.join(BASE_DIR, "dash.html"), "rb") as f:
                html = f.read()
        except OSError as e:
            return self._send_json(500, {"error": str(e)})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(html)
        except Exception:
            pass

    def _serve_stats(self):
        """看板用的聚合数据：余额、今日/本月/累计、每日曲线、高峰状态。"""
        app = self.server.app
        s = app.ledger.snapshot()
        bal = app.balance.value[1] if app.balance.value else None
        today = core.today_str()
        peak, why, next_change = core.peak_state()
        # 不是走本地代理的花费（别的软件直连官方）只能靠余额差推算，单独列出来
        ext_today = round(float(s.get("ext_today") or 0), 6)
        ext_month = round(float(s.get("ext_month") or 0), 6)
        ext_total = round(float(s.get("ext_total") or 0), 6)
        # 充值总额：API 不提供充值记录，配置里填了就用填的，
        # 没填就按「当前余额 + 累计花费」估一个，并在页面上标注“估算”
        recharge = float(app.cfg.get("recharge_total") or 0) or None
        if recharge is None and bal is not None:
            recharge = round(float(bal) + float(s["total"]) + ext_total, 2)
        self._send_json(200, {
            "balance": bal,
            "today": round(float(s["today"]) + ext_today, 6),
            "month": round(float(s["month"]) + ext_month, 6),
            "total": round(float(s["total"]) + ext_total, 6),
            "proxy_today": round(float(s["today"]), 6),
            "proxy_month": round(float(s["month"]), 6),
            "proxy_total": round(float(s["total"]), 6),
            "ext_today": ext_today,
            "ext_month": ext_month,
            "ext_total": ext_total,
            "count": s["count"],
            "today_tokens": s.get("today_tokens", 0),
            "month_tokens": s.get("month_tokens", 0),
            "total_tokens": s.get("total_tokens", 0),
            "recharge": recharge,
            "recharge_estimated": not bool(app.cfg.get("recharge_total")),
            "peak": peak,
            "peak_reason": why,
            "next_change": next_change,
            "today_str": today,
            "days": core.daily_series(14),
            "models": core.model_split(),
            "ts": int(time.time()),
        })

    def _handle(self, method):
        app = self.server.app
        # 本地看板：/stats 给数据，/dash 给页面，都不转发到上游
        if method == "GET" and self.path.split("?")[0] in ("/dash", "/dash/",
                                                          "/dash.html"):
            return self._serve_dash()
        if method == "GET" and self.path.split("?")[0] == "/stats":
            return self._serve_stats()

        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""

        auth = self.headers.get("Authorization") or ""
        if auth.lower().startswith("bearer "):
            app.balance.remember_key(auth[7:].strip())

        payload, stream, model = None, False, ""
        if body:
            try:
                payload = json.loads(body.decode("utf-8"))
            except Exception:
                payload = None
        if isinstance(payload, dict):
            model = payload.get("model") or ""
            stream = bool(payload.get("stream"))
            if stream and app.inject_stream_usage:
                opts = payload.get("stream_options")
                if not isinstance(opts, dict):
                    opts = {}
                if "include_usage" not in opts:
                    opts["include_usage"] = True
                    payload["stream_options"] = opts
                    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(app.upstream + self.path,
                                     data=body if body else None,
                                     method=method)
        for k, v in self.headers.items():
            if k.lower() in SKIP_REQ_HEADERS:
                continue
            req.add_header(k, v)
        req.add_header("Accept-Encoding", "identity")

        try:
            resp = urllib.request.urlopen(req, timeout=app.timeout)
            status, hdrs = resp.status, resp.headers
        except urllib.error.HTTPError as e:      # 上游 4xx/5xx 原样透传
            resp, status, hdrs = e, e.code, e.headers
        except Exception as e:
            self._send_json(502, {"error": {
                "message": "小鱼连不上 DeepSeek（%s），检查网络或代理设置" % e,
                "type": "fish_proxy_error"}})
            return

        ctype = (hdrs.get("Content-Type") or "").lower()
        is_sse = stream or "event-stream" in ctype
        try:
            if is_sse:
                self._relay_stream(resp, status, hdrs, model)
            else:
                self._relay_plain(resp, status, hdrs, model)
        finally:
            try:
                resp.close()
            except Exception:
                pass

    def _relay_plain(self, resp, status, hdrs, model):
        data = resp.read()
        usage = None
        try:
            obj = json.loads(data.decode("utf-8"))
            usage = normalize_usage(obj.get("usage"))
        except Exception:
            pass
        self.send_response(status)
        for k, v in hdrs.items():
            if k.lower() in SKIP_RESP_HEADERS:
                continue
            self.send_header(k, v)
        if not hdrs.get("Content-Type"):
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self._cors()
        self.end_headers()
        self.wfile.write(data)
        self._bill(model, usage, self.path)

    def _relay_stream(self, resp, status, hdrs, model):
        self.send_response(status)
        for k, v in hdrs.items():
            if k.lower() in SKIP_RESP_HEADERS:
                continue
            self.send_header(k, v)
        if not hdrs.get("Content-Type"):
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Cache-Control", "no-cache")
        self._cors()
        self.end_headers()

        buf = bytearray()
        usage = None
        aborted = False
        try:
            while True:
                line = resp.readline()
                if not line:
                    break
                self._write_chunk(line)
                buf.extend(line)
                if b'"usage"' in line:
                    u = self._usage_from_sse_line(line)
                    if u:
                        usage = u
        except (BrokenPipeError, ConnectionResetError):
            aborted = True                      # 用户点了「停止生成」
        finally:
            if not aborted:
                try:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                except Exception:
                    pass
            if usage is None:
                usage = self._usage_from_sse_bytes(buf)
            self._bill(model, usage, self.path)

    @staticmethod
    def _usage_from_sse_line(line):
        s = line.decode("utf-8", "ignore").strip()
        if not s.startswith("data:"):
            return None
        s = s[5:].strip()
        if not s or s == "[DONE]":
            return None
        try:
            obj = json.loads(s)
        except Exception:
            return None
        u = normalize_usage(obj.get("usage")) if isinstance(obj, dict) else None
        if u and (u.get("completion_tokens") or u.get("prompt_tokens")):
            return u
        return None

    @classmethod
    def _usage_from_sse_bytes(cls, buf):
        found = None
        for line in bytes(buf).splitlines():
            u = cls._usage_from_sse_line(line)
            if u:
                found = u
        return found

    def _bill(self, model, usage, path):
        if not usage:
            return
        info = self.server.app.billing.cost_from_usage(model, usage)
        rec = {"model": model, "path": path, "kind": "chat"}
        rec.update(info)
        self.server.app.ledger.add(rec)
        try:
            self.server.app.on_record(rec)
        except Exception:
            pass


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    # Windows 下 SO_REUSEADDR 允许两个进程抢同一端口，
    # 第二个实例会静默启动并把请求分走，所以这里必须独占
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            try:
                self.socket.setsockopt(socket.SOL_SOCKET,
                                       socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        super().server_bind()


class Proxy:
    def __init__(self, app, port, upstream):
        self.app = app
        self.port = port
        self.upstream = upstream.rstrip("/")
        self.httpd = None
        self.thread = None

    def start(self):
        """绑定失败会抛 OSError（端口被占），交给上层提示。"""
        self.httpd = _Server(("127.0.0.1", self.port), _Handler)
        self.httpd.app = self.app
        self.thread = threading.Thread(target=self.httpd.serve_forever,
                                       kwargs={"poll_interval": 0.3}, daemon=True)
        self.thread.start()

    def stop(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()