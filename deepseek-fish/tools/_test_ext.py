# -*- coding: utf-8 -*-
"""自检：外部软件花费（余额差 - 代理记账）能不能正确算进今日/本月/累计。"""
import os
import sys
import tempfile
import datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import core  # noqa: E402

tmp = tempfile.mkdtemp(prefix="fishext_")
core.DATA_DIR = tmp
core.EXT_PATH = os.path.join(tmp, "external.jsonl")
core._LEDGER_PATH = os.path.join(tmp, "usage.jsonl")

led = core.Ledger(os.path.join(tmp, "usage.jsonl"))
led.add({"model": "deepseek-flash", "cost": 0.02, "total_tokens": 1000})

t1 = dt.datetime.now(core.CN_TZ) - dt.timedelta(seconds=30)
t2 = dt.datetime.now(core.CN_TZ) + dt.timedelta(seconds=1)
proxied = led.cost_between(t1, t2)
assert abs(proxied - 0.02) < 1e-9, proxied

drop = 0.07
led.add_external(drop - proxied, drop, proxied)

s = led.snapshot()
print("代理记账 today = %.4f" % s["today"])
print("外部估算 today = %.4f" % s["ext_today"])
print("合计     today = %.4f" % s["all_today"])
print("外部记录条数 = %d" % s["ext_count"])
assert abs(s["all_today"] - 0.07) < 1e-6
assert abs(s["ext_total"] - 0.05) < 1e-6

# 重新加载一遍，确认落盘后能恢复
led2 = core.Ledger(os.path.join(tmp, "usage.jsonl"))
s2 = led2.snapshot()
print("重载后合计 today = %.4f / 外部 %.4f" % (s2["all_today"], s2["ext_today"]))
assert abs(s2["all_today"] - 0.07) < 1e-6

# 金额太小不记
assert led.add_external(0.0001, 0.0001, 0) is None

print("OK 外部花费链路正常")