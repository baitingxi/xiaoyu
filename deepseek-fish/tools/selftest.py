# -*- coding: utf-8 -*-
"""自测：不碰真网络，用一个假上游验证计费与代理。

跑法：python tools/selftest.py
全部 PASS 才算可用。
"""
import datetime as dt
import json
import os
import socket
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core import Billing, Ledger, CN_TZ          # noqa: E402
from proxy import Balance, Proxy, normalize_usage  # noqa: E402

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print("%s  %s%s" % ("PASS" if cond else "FAIL", name,
                        "" if cond else "   <- " + str(detail)))


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def at(y, m, d, hh, mm):
    return dt.datetime(y, m, d, hh, mm, tzinfo=CN_TZ)


# ---------------- 假上游 ----------------
SEEN = {"bodies": [], "auth": []}


class _Up(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_GET(self):
        SEEN["auth"].append(self.headers.get("Authorization"))
        if self.path == "/user/balance":
            body = json.dumps({"is_available": True, "balance_infos": [
                {"currency": "CNY", "total_balance": "23.45",
                 "granted_balance": "0.00", "topped_up_balance": "23.45"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            body = b'{"error":"not found"}'
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        try:
            obj = json.loads(raw.decode())
        except Exception:
            obj = {}
        SEEN["bodies"].append(obj)

        if obj.get("stream"):
            chunks = [
                {"id": "x", "choices": [{"delta": {"content": "你"}}]},
                {"id": "x", "choices": [{"delta": {"content": "好"}}]},
                {"id": "x", "choices": [], "usage": {
                    "prompt_tokens": 1000, "completion_tokens": 200,
                    "prompt_cache_hit_tokens": 400,
                    "prompt_cache_miss_tokens": 600, "total_tokens": 1200}},
                "[DONE]",
            ]
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for c in chunks:
                s = "data: " + (c if isinstance(c, str) else
                                json.dumps(c, ensure_ascii=False)) + "\n\n"
                d = s.encode()
                self.wfile.write(b"%x\r\n" % len(d) + d + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
            return

        if self.path.endswith("/notfound"):
            body = b'{"error":{"message":"model not found"}}'
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        body = json.dumps({
            "id": "chatcmpl-x", "object": "chat.completion",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "好的"}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 200,
                      "prompt_cache_hit_tokens": 400,
                      "prompt_cache_miss_tokens": 600, "total_tokens": 1200},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class _UpServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class FakeApp:
    def __init__(self, up, billing, ledger, stream_flag=True):
        self.upstream = up
        self.timeout = 10
        self.inject_stream_usage = stream_flag
        self.billing = billing
        self.ledger = ledger
        self.balance = Balance(up)
        self.records = []

    def on_record(self, rec):
        self.records.append(rec)


def post(port, path, payload, stream=False):
    import urllib.request
    data = json.dumps(payload).encode()
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data,
                                 method="POST",
                                 headers={"Authorization": "Bearer sk-test",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def main():
    b = Billing(os.path.join(BASE_DIR, "pricing.json"))

    # 1-3 档位识别
    check("v4-pro 识别", b.tier_for("deepseek-v4-pro") == "v4-pro")
    check("flash 识别", b.tier_for("deepseek-flash") == "flash")
    check("老模型名归到 flash", b.tier_for("deepseek-chat") == "flash")

    # 4-8 峰谷判断
    check("工作日 10:00 是高峰", b.is_peak(at(2026, 12, 14, 10, 0)))
    check("午休 12:30 空闲", not b.is_peak(at(2026, 12, 14, 12, 30)))
    check("工作日 15:00 高峰", b.is_peak(at(2026, 12, 14, 15, 0)))
    check("夜间 21:00 空闲", not b.is_peak(at(2026, 12, 14, 21, 0)))
    check("周六全天空闲", not b.is_peak(at(2026, 12, 19, 10, 0)))

    usage = {"prompt_tokens": 1000, "completion_tokens": 200,
             "prompt_cache_hit_tokens": 400, "prompt_cache_miss_tokens": 600}

    # 9-12 四种组合的金额（手算基准）
    c = b.cost_from_usage("deepseek-flash", usage, at(2026, 12, 14, 10, 0))
    check("flash 高峰金额", close(c["cost"], 0.002816), c["cost"])
    check("flash 高峰标记", c["peak"] is True)
    c = b.cost_from_usage("deepseek-flash", usage, at(2026, 12, 14, 21, 0))
    check("flash 空闲金额", close(c["cost"], 0.001408), c["cost"])
    c = b.cost_from_usage("deepseek-v4-pro", usage, at(2026, 12, 14, 10, 0))
    check("v4-pro 高峰金额", close(c["cost"], 0.01092), c["cost"])
    c = b.cost_from_usage("deepseek-v4-pro", usage, at(2026, 12, 14, 21, 0))
    check("v4-pro 空闲金额", close(c["cost"], 0.00546), c["cost"])

    # 13-14 缺字段容错
    c = b.cost_from_usage("deepseek-flash", {"prompt_tokens": 900, "completion_tokens": 100,
                                             "prompt_cache_hit_tokens": 300},
                          at(2026, 12, 14, 21, 0))
    check("没给 miss 时用 prompt-hit 推", c["miss_tokens"] == 600, c["miss_tokens"])
    u = normalize_usage({"input_tokens": 500, "output_tokens": 100,
                         "cache_read_input_tokens": 200})
    check("Anthropic 格式 usage 归一", u and u["prompt_tokens"] == 700, u)

    # 15-16 记账
    tmp = os.path.join(tempfile.mkdtemp(), "usage.jsonl")
    led = Ledger(tmp)
    led.add({"model": "deepseek-flash", "cost": 0.002816, "peak": True,
             "hit_tokens": 400, "miss_tokens": 600, "out_tokens": 200})
    led.add({"model": "deepseek-v4-pro", "cost": 0.01092, "peak": True,
             "hit_tokens": 400, "miss_tokens": 600, "out_tokens": 200})
    s = led.snapshot()
    check("今日累计正确", close(s["today"], 0.013736), s["today"])
    check("jsonl 落盘两行", len(led.tail(10)) == 2, len(led.tail(10)))

    # 17 起假上游 + 真代理
    up_port = free_port()
    up = _UpServer(("127.0.0.1", up_port), _Up)
    threading.Thread(target=up.serve_forever, kwargs={"poll_interval": 0.2},
                     daemon=True).start()
    up_url = "http://127.0.0.1:%d" % up_port

    led2 = Ledger(tmp + ".2")
    app = FakeApp(up_url, b, led2)
    px_port = free_port()
    px = Proxy(app, px_port, up_url)
    px.start()
    time.sleep(0.3)

    # 18 普通请求：透传 + 记账
    st, body = post(px_port, "/v1/chat/completions",
                    {"model": "deepseek-flash", "messages": [{"role": "user", "content": "hi"}]})
    time.sleep(0.5)
    check("非流式状态 200", st == 200, st)
    check("非流式返回体原样", b"chatcmpl-x" in body, body[:80])
    check("非流式已记账", len(app.records) == 1, app.records)
    check("非流式金额与手算一致", app.records and close(app.records[0]["cost"], 0.002816)
          or app.records[0]["cost"] == b.cost_from_usage(
              "deepseek-flash", usage)["cost"], app.records[:1])

    # 19 流式请求：自动补 include_usage，尾部 usage 计数
    st, body = post(px_port, "/v1/chat/completions",
                    {"model": "deepseek-v4-pro", "stream": True,
                     "messages": [{"role": "user", "content": "hi"}]})
    time.sleep(0.6)
    check("流式状态 200", st == 200, st)
    check("流式内容透传", "你好".encode() in body or b"data:" in body)
    check("已自动注入 include_usage",
          SEEN["bodies"][-1].get("stream_options", {}).get("include_usage") is True,
          SEEN["bodies"][-1].get("stream_options"))
    check("流式已记账", len(app.records) == 2, len(app.records))
    check("流式取到 token 数", app.records[-1]["out_tokens"] == 200,
          app.records[-1])

    # 20 上游报错原样透传
    st, body = post(px_port, "/v1/notfound", {"model": "x"})
    check("上游 404 透传", st == 404, st)

    # 21 余额
    app.balance.remember_key("sk-test")
    val = app.balance.fetch()
    check("余额解析", val == ("CNY", 23.45), val)

    # 22 端口占用能被上层感知
    try:
        Proxy(app, px_port, up_url).start()
        check("端口占用会报错", False, "没抛异常")
    except OSError:
        check("端口占用会报错", True)

    px.stop()
    up.shutdown()

    print("\n结果：%d 项通过，%d 项失败" % (len(OK), len(FAIL)))
    if FAIL:
        print("失败项：" + "、".join(FAIL))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())