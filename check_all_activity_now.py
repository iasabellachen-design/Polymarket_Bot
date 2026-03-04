# -*- coding: utf-8 -*-
"""检查所有监控地址当前是否有交易（按地址拉 activity），结果发到电报，时间统一为巴西圣保罗时间"""
import sys
import requests
from datetime import datetime, timezone, timedelta

# 统一时间标准：巴西圣保罗时间 (UTC-3)
TZ_SAO_PAULO = timezone(timedelta(hours=-3))

# 电报配置（与 ccc.py 一致）
TG_TOKEN = "8513197399:AAGmlWd-oM1UbTR3tA7b2z_mf02RvrVpXPg"
TG_CHAT_ID = "6765917042"
TG_MAX_LEN = 4000

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

TARGETS = [
    {"name": "DrPufferfish", "address": "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"},
    {"name": "FeatherLeather", "address": "0xd25c72ac0928385610611c8148803dc717334d20"},
    {"name": "BreezeScout", "address": "0xf208326de73e12994c0cd2b641dddc74a319fa74"},
    {"name": "WOMENBESHOPPING", "address": "0x13414a77a4be48988851c73dfd824d0168e70853"},
    {"name": "gmpm", "address": "0x14964aefa2cd7caff7878b3820a690a03c5aa429"},
]

def send_telegram(text):
    try:
        url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
        payload = {"chat_id": TG_CHAT_ID, "text": text, "parse_mode": "HTML"}
        requests.post(url, json=payload, timeout=10)
    except Exception:
        pass

def send_report_to_telegram(full_text):
    """将报告分段发送到电报（每段不超过 TG_MAX_LEN）"""
    if not full_text or not full_text.strip():
        return
    # 电报 HTML 模式，避免 < > 被当作标签
    safe = full_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if len(safe) <= TG_MAX_LEN:
        send_telegram(f"<pre>{safe}</pre>")
        return
    parts = []
    buf = ""
    for line in safe.split("\n"):
        if len(buf) + len(line) + 1 > TG_MAX_LEN and buf:
            parts.append(buf)
            buf = line
        else:
            buf = buf + ("\n" if buf else "") + line
    if buf:
        parts.append(buf)
    for p in parts:
        send_telegram(f"<pre>{p}</pre>")

def fetch_activity(addr, limit=100):
    addr = str(addr or "").strip().lower()
    if not addr:
        return [], None
    url = f"https://data-api.polymarket.com/activity?user={addr}&limit={limit}"
    try:
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            return [], r.status_code
        data = r.json()
        if isinstance(data, list):
            return data, None
        if isinstance(data, dict):
            for key in ("data", "activities", "items", "results"):
                inner = data.get(key)
                if isinstance(inner, list):
                    return inner, None
        return [], None
    except Exception as e:
        return [], str(e)

def format_ts(ts):
    """统一转为巴西圣保罗时间 (UTC-3) 显示"""
    if ts is None:
        return "未知"
    try:
        if isinstance(ts, (int, float)):
            dt_utc = datetime.fromtimestamp(int(ts), tz=timezone.utc)
            dt_sp = dt_utc.astimezone(TZ_SAO_PAULO)
            return dt_sp.strftime("%Y-%m-%d %H:%M:%S 圣保罗")
        return str(ts)[:19]
    except Exception:
        return str(ts)[:19] if ts else "未知"

# 收集所有输出，用于打印 + 发电报
lines = []

def out(s=""):
    lines.append(s)
    print(s)

out("=" * 72)
out("检查所有人地址：是否产生任何交易（按地址拉取 activity）")
out("=" * 72)
out("时间标准: 巴西圣保罗时间 (UTC-3)")
out(f"检查时间: {datetime.now(TZ_SAO_PAULO).strftime('%Y-%m-%d %H:%M:%S 圣保罗')}")
out()

for t in TARGETS:
    name = t.get("name", "Unknown")
    addr = t.get("address", "").strip().lower()
    out("-" * 72)
    out(f"ID: {name}")
    out(f"地址: {addr}")

    activities, err = fetch_activity(addr)
    if err is not None:
        out(f"  Activity API 错误: {err}")
        out()
        continue

    n = len(activities) if isinstance(activities, list) else 0
    out(f"  活动总数（本次拉取）: {n} 条")

    if not activities or not isinstance(activities, list):
        out("  最近交易: 无")
        out()
        continue

    by_type = {}
    for a in activities:
        if isinstance(a, dict):
            ty = str(a.get("type") or "UNKNOWN").upper()
            by_type[ty] = by_type.get(ty, 0) + 1
    if by_type:
        out(f"  类型分布: {by_type}")

    trades = [a for a in activities if isinstance(a, dict) and str(a.get("type") or "").upper() == "TRADE"]
    redeems = [a for a in activities if isinstance(a, dict) and str(a.get("type") or "").upper() == "REDEEM"]
    out(f"  其中 TRADE(买卖): {len(trades)} 条, REDEEM(结算): {len(redeems)} 条")

    recent = activities[:5]
    out("  最近 5 条活动:")
    for i, a in enumerate(recent, 1):
        if not isinstance(a, dict):
            continue
        ty = a.get("type") or "?"
        side = a.get("side") or "?"
        ts = a.get("timestamp")
        amt = a.get("usdcSize") or (float(a.get("size") or 0) * float(a.get("price") or 0))
        title = (a.get("title") or "")[:45]
        out(f"    {i}. [{format_ts(ts)}] {ty} {side} | ${amt:,.2f} | {title}...")

    if trades:
        out("  结论: 有交易（TRADE）记录")
    else:
        out("  结论: 当前拉取范围内无 TRADE，仅有其他类型或无活动")
    out()

out("=" * 72)

# 发送到电报
full_report = "\n".join(lines)
send_report_to_telegram(full_report)
print("\n已发送到电报。")
