# -*- coding: utf-8 -*-
"""计费核心：价格表、峰谷时段判断、单次费用计算、用量记账。

价格来源：DeepSeek 官方 API 文档「模型 & 价格」页
（deepseek-flash / deepseek-v4-pro，单位：元 / 百万 tokens）。
官方调价后，直接改 pricing.json 即可，不用动代码。
"""
import datetime as _dt
import json
import os
import threading

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CN_TZ = _dt.timezone(_dt.timedelta(hours=8))   # 一律按北京时间算峰谷
# 不是走本地代理花掉的钱（别的软件直连官方）：只能靠余额差推算，单独记一笔
EXT_PATH = os.path.join(DATA_DIR, "external.jsonl")


def _hm(s):
    h, m = s.split(":")
    return int(h), int(m)


class Billing:
    """价格表 + 峰谷判断。"""

    def __init__(self, pricing_path=None):
        self.path = pricing_path or os.path.join(BASE_DIR, "pricing.json")
        with open(self.path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        self.models = cfg.get("models", {})
        self.peak_ranges = [(_hm(a), _hm(b)) for a, b in cfg.get("peak_hours", [])]
        self.peak_weekdays = set(cfg.get("peak_weekdays", [0, 1, 2, 3, 4]))
        self.holidays = set(cfg.get("holidays", []))

    def tier_for(self, model):
        name = (model or "").lower()
        for tier, spec in self.models.items():
            for pat in spec.get("match", []):
                if pat.lower() in name:
                    return tier
        return "flash"          # 认不出来的按最便宜一档估，日志里会标出来

    def is_peak(self, when=None):
        now = when or _dt.datetime.now(CN_TZ)
        if now.tzinfo is None:
            now = now.replace(tzinfo=CN_TZ)
        if now.weekday() not in self.peak_weekdays:
            return False
        if now.date().isoformat() in self.holidays:
            return False
        hm = (now.hour, now.minute)
        return any(a <= hm < b for a, b in self.peak_ranges)

    def unit_price(self, model, when=None):
        tier = self.tier_for(model)
        peak = self.is_peak(when)
        spec = self.models.get(tier, {})
        table = spec.get("peak" if peak else "offpeak", {})
        return tier, peak, {
            "hit": float(table.get("hit", 0)),
            "miss": float(table.get("miss", 0)),
            "out": float(table.get("out", 0)),
        }

    def cost_from_usage(self, model, usage, when=None):
        usage = usage or {}
        hit = usage.get("prompt_cache_hit_tokens")
        prompt = usage.get("prompt_tokens") or 0
        if hit is None:
            hit = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
        hit = int(hit or 0)
        miss = usage.get("prompt_cache_miss_tokens")
        miss = int(miss) if miss is not None else max(prompt - hit, 0)
        out = int(usage.get("completion_tokens") or 0)
        tier, peak, p = self.unit_price(model, when)
        money = hit / 1e6 * p["hit"] + miss / 1e6 * p["miss"] + out / 1e6 * p["out"]
        return {
            "tier": tier,
            "peak": peak,
            "hit_tokens": hit,
            "miss_tokens": miss,
            "out_tokens": out,
            "total_tokens": int(usage.get("total_tokens") or (hit + miss + out)),
            "cost": round(money, 6),
            "unit": p,
        }


class Ledger:
    """把每次调用落盘成 jsonl，并维护今日 / 本月累计。"""

    def __init__(self, path=None):
        os.makedirs(DATA_DIR, exist_ok=True)
        self.path = path or os.path.join(DATA_DIR, "usage.jsonl")
        self.lock = threading.Lock()
        self.today = 0.0
        self.month = 0.0
        self.total = 0.0
        self.count = 0
        self.today_count = 0
        self.today_tokens = 0
        self.month_tokens = 0
        self.total_tokens = 0
        self.ext_today = 0.0
        self.ext_month = 0.0
        self.ext_total = 0.0
        self.ext_count = 0
        self.last = None
        self.today_key = _dt.datetime.now(CN_TZ).strftime("%Y-%m-%d")
        self.month_key = self.today_key[:7]
        self._load()

    def _load(self):
        self._load_ext()
        if not os.path.exists(self.path):
            return
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                cost = float(rec.get("cost") or 0)
                tok = int(rec.get("total_tokens") or 0)
                self.total += cost
                self.total_tokens += tok
                self.count += 1
                day = str(rec.get("ts", ""))[:10]
                if day == self.today_key:
                    self.today += cost
                    self.today_tokens += tok
                    self.today_count += 1
                if day[:7] == self.month_key:
                    self.month += cost
                    self.month_tokens += tok
                self.last = rec

    def _roll(self, key):
        """跨天/跨月把当日、当月清零。"""
        if key != self.today_key:
            self.today, self.today_count = 0.0, 0
            self.today_tokens = 0
            self.ext_today = 0.0
            self.today_key = key
        if key[:7] != self.month_key:
            self.month = 0.0
            self.month_tokens = 0
            self.ext_month = 0.0
            self.month_key = key[:7]

    def add(self, rec):
        with self.lock:
            now = _dt.datetime.now(CN_TZ)
            key = now.strftime("%Y-%m-%d")
            self._roll(key)
            rec.setdefault("ts", now.isoformat(timespec="seconds"))
            cost = float(rec.get("cost") or 0)
            tok = int(rec.get("total_tokens") or 0)
            self.today += cost
            self.month += cost
            self.total += cost
            self.today_tokens += tok
            self.month_tokens += tok
            self.total_tokens += tok
            self.count += 1
            self.today_count += 1
            self.last = rec
            try:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except OSError:
                pass
        return rec

    def _load_ext(self):
        """读「不是走代理」的那些花费：靠余额差推算出来的。"""
        if not os.path.exists(EXT_PATH):
            return
        with open(EXT_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                cost = float(rec.get("cost") or 0)
                day = str(rec.get("ts", ""))[:10]
                self.ext_total += cost
                self.ext_count += 1
                if day == self.today_key:
                    self.ext_today += cost
                if day[:7] == self.month_key:
                    self.ext_month += cost

    def add_external(self, amount, drop, proxied):
        """余额掉了一截，但代理只解释了其中一部分：差额是别的软件直接花的。"""
        amount = float(amount)
        if amount <= 0.0005:
            return None
        with self.lock:
            now = _dt.datetime.now(CN_TZ)
            key = now.strftime("%Y-%m-%d")
            self._roll(key)
            rec = {"ts": now.isoformat(timespec="seconds"),
                   "cost": round(amount, 6),
                   "balance_drop": round(float(drop), 6),
                   "proxied": round(float(proxied), 6),
                   "kind": "external"}
            self.ext_today += amount
            self.ext_month += amount
            self.ext_total += amount
            self.ext_count += 1
            try:
                with open(EXT_PATH, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except OSError:
                pass
        return rec

    def cost_between(self, t1, t2):
        """账本里 (t1, t2] 这段时间由代理记录的花费，用来跟余额差对账。"""
        total = 0.0
        for r in _read_records():
            try:
                t = _dt.datetime.fromisoformat(str(r.get("ts")))
            except ValueError:
                continue
            if t.tzinfo is None:
                t = t.replace(tzinfo=CN_TZ)
            if t1 < t <= t2:
                total += float(r.get("cost") or 0)
        return total

    def snapshot(self):
        with self.lock:
            return {
                "today": self.today,
                "month": self.month,
                "total": self.total,
                "ext_today": self.ext_today,
                "ext_month": self.ext_month,
                "ext_total": self.ext_total,
                "ext_count": self.ext_count,
                "all_today": self.today + self.ext_today,
                "all_month": self.month + self.ext_month,
                "all_total": self.total + self.ext_total,
                "count": self.count,
                "today_count": self.today_count,
                "today_tokens": self.today_tokens,
                "month_tokens": self.month_tokens,
                "total_tokens": self.total_tokens,
                "last": self.last,
            }

    def tail(self, n=50):
        """取最近 n 条记录，用于明细窗口。"""
        with self.lock:
            if not os.path.exists(self.path):
                return []
            with open(self.path, "r", encoding="utf-8") as f:
                lines = f.readlines()[-n:]
        out = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out


# ---------------- 看板用的聚合（读账本，不改状态） ----------------
_LEDGER_PATH = os.path.join(DATA_DIR, "usage.jsonl")


def today_str():
    return _dt.datetime.now(CN_TZ).strftime("%Y-%m-%d")


def _read_records():
    if not os.path.exists(_LEDGER_PATH):
        return []
    out = []
    with open(_LEDGER_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def daily_series(days=14):
    """最近 N 天每天的花费与 token，缺的天补 0，看板画柱状图用。"""
    today = _dt.datetime.now(CN_TZ).date()
    keys = [(today - _dt.timedelta(days=i)).isoformat()
            for i in range(days - 1, -1, -1)]
    cost = dict((k, 0.0) for k in keys)
    tok = dict((k, 0) for k in keys)
    for rec in _read_records():
        day = str(rec.get("ts", ""))[:10]
        if day in cost:
            cost[day] += float(rec.get("cost") or 0)
            tok[day] += int(rec.get("total_tokens") or 0)
    return [{"day": k, "cost": round(cost[k], 6), "tokens": tok[k]}
            for k in keys]


def model_split():
    """各模型花了多少，画环图用。"""
    agg = {}
    for rec in _read_records():
        name = (rec.get("tier") or "other")
        one = agg.setdefault(name, {"cost": 0.0, "tokens": 0, "count": 0})
        one["cost"] += float(rec.get("cost") or 0)
        one["tokens"] += int(rec.get("total_tokens") or 0)
        one["count"] += 1
    return [{"tier": k, "cost": round(v["cost"], 6),
             "tokens": v["tokens"], "count": v["count"]}
            for k, v in sorted(agg.items(), key=lambda kv: -kv[1]["cost"])]


def peak_state():
    """当前是否高峰 + 下一次切换的时间，给看板和小鱼气泡用。"""
    b = billing()
    now = _dt.datetime.now(CN_TZ)
    peak = b.is_peak(now)
    nxt = None
    for i in range(0, 8 * 24 * 4):                 # 15 分钟粒度往后找
        t = now + _dt.timedelta(minutes=15 * (i + 1))
        if b.is_peak(t) != peak:
            nxt = t
            break
    why = "工作日 9–12、14–18 为高峰，单价翻倍"
    if now.weekday() not in b.peak_weekdays:
        why = "今天是周末，全天按低谷价"
    elif now.date().isoformat() in b.holidays:
        why = "今天是节假日，全天按低谷价"
    when = ""
    if nxt:
        stamp = nxt.strftime("%H:%M")
        if nxt.date() != now.date():
            wk = "一二三四五六日"[nxt.weekday()]
            stamp = "%d/%d 周%s %s" % (nxt.month, nxt.day, wk, stamp)
        when = stamp
    return peak, why, when


_BILLING = None


def billing():
    """全局一份价格表，避免看板每条请求都读盘。"""
    global _BILLING
    if _BILLING is None:
        _BILLING = Billing()
    return _BILLING