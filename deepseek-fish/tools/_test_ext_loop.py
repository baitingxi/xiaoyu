# -*- coding: utf-8 -*-
"""自检：把真实 App 的余额轮询跑几圈，看外部花费能不能记上。

不动真实账本，全部写到临时目录；Key 只放在内存里，不落盘。
"""
import os
import sys
import time
import tempfile
import datetime as dt
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import core          # noqa: E402
import fish as pet   # noqa: E402

tmp = tempfile.mkdtemp(prefix="fishloop_")
core.DATA_DIR = tmp
core.EXT_PATH = os.path.join(tmp, "external.jsonl")
core._LEDGER_PATH = os.path.join(tmp, "usage.jsonl")
pet.EXT_PATH = core.EXT_PATH

app = pet.App()
app.ledger = core.Ledger(os.path.join(tmp, "usage.jsonl"))
app.balance.remember_key("sk-selftest", persist=False)

# 假余额：第一次 1.0000 → 第二次 0.9950（这天代理只花了 0.0020，差额是别的软件花的）
seq = [(1.0000, 0.0), (0.9950, 2.0), (0.9940, 3.0)]
state = {"i": 0}
base = time.time() - 30


def fake_fetch():
    i = min(state["i"], len(seq) - 1)
    val, at = seq[i]
    state["i"] += 1
    app.balance.prev_ts = app.balance.ts
    app.balance.ts = base + at
    app.balance.prev = app.balance.value[1] if app.balance.value else None
    app.balance.value = ("CNY", val)
    return app.balance.value


app.balance.fetch = fake_fetch

# 第一窗里代理记了 0.0020（属于 1.0000→0.9950 这段）
app.ledger.add({"model": "deepseek-flash", "cost": 0.0020, "total_tokens": 100,
                "ts": dt.datetime.fromtimestamp(base + 1.0, core.CN_TZ)
                .isoformat(timespec="seconds")})

calls = {"n": 0}
real_sleep = time.sleep


def fake_sleep(sec):
    calls["n"] += 1
    if calls["n"] >= 3:
        raise SystemExit
    real_sleep(0)


pet.time.sleep = fake_sleep
try:
    app._balance_loop()
except SystemExit:
    pass
finally:
    pet.time.sleep = real_sleep

s = app.ledger.snapshot()
print("余额序列：1.0000 → 0.9950 → 0.9940")
print("代理记账 total = %.4f" % s["total"])
print("外部估算 total = %.4f（条数 %d）" % (s["ext_total"], s["ext_count"]))
print("合计     total = %.4f" % s["all_total"])
# 两窗都是“余额掉了但代理没解释”：第一窗掉 0.0050（代理 0.0020）差 0.0030，
# 第二窗掉 0.0010（代理 0）差 0.0010，合计外部 0.0040
ok1 = abs(s["ext_total"] - 0.0040) < 1e-6
ok2 = abs(s["all_total"] - 0.0060) < 1e-6      # 恰好等于余额从 1.0000 掉到 0.9940
ok3 = abs((s["total"] + s["ext_total"]) - (1.0000 - 0.9940)) < 1e-6   # 账能对平
print("外部估算 0.0040 记上了：%s" % ok1)
print("合计 0.0060 对得上：%s" % ok2)
print("代理 + 外部 = 余额实际减少：%s" % ok3)
print("OK" if (ok1 and ok2 and ok3) else "FAIL")