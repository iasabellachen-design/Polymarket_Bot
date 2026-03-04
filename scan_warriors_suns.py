# -*- coding: utf-8 -*-
"""One-off scan: DrPufferfish Warriors vs Suns - 胜负盘 vs 让分盘"""
import re
import sys
import requests
from datetime import datetime, timezone

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ADDR = "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"
today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

def get_positions():
    r = requests.get(f"https://data-api.polymarket.com/positions?user={ADDR}&limit=500", timeout=15)
    if r.status_code != 200:
        return []
    d = r.json()
    if isinstance(d, dict) and "data" in d:
        return d["data"] or []
    return d if isinstance(d, list) else []

def get_activity():
    r = requests.get(f"https://data-api.polymarket.com/activity?user={ADDR}&limit=100", timeout=15)
    if r.status_code != 200:
        return []
    d = r.json()
    if isinstance(d, dict) and "data" in d:
        return d["data"] or []
    return d if isinstance(d, list) else []

def is_warriors_suns(text):
    """标题/文本里同时出现勇士与太阳 → 胜负盘类（如 Warriors vs. Suns）"""
    if not text:
        return False
    t = text.upper()
    return ("WARRIORS" in t or "勇士" in text) and ("SUNS" in t or "太阳" in text)

def has_warriors_or_suns(text):
    if not text:
        return False
    t = (text or "").upper()
    return "WARRIORS" in t or "勇士" in (text or "") or "SUNS" in t or "太阳" in (text or "")

def is_warriors_suns_related(position):
    """持仓/活动是否与「勇士 vs 太阳」相关。
    满足以下任一则纳入，确保目标下注让分盘时能扫描到：
    1) 标题同时含 Warriors 与 Suns（如 Warriors vs. Suns）；
    2) 让分盘（标题含 Spread/让分或±数字）且标题含一队、outcome 含另一队（如 Spread: Suns (-5.5) + outcome Warriors）。
    持仓与 activity API 均用 title / market.question 与 outcome，结构一致。"""
    title = (position.get("title") or (position.get("market") or {}).get("question", "")) or ""
    outcome = (position.get("outcome") or "") or ""
    if is_warriors_suns(title):
        return True
    if is_spread(title) and has_warriors_or_suns(title) and has_warriors_or_suns(outcome):
        return True
    return False

def is_spread(title):
    """让分盘：标题含 Spread/handicap/让分 或 ±让分数（如 -5.5）。
    目标下注让分盘时，只要 API 返回的 title 符合上述之一，即会被归入让分盘并展示。"""
    if not title:
        return False
    t = title.upper()
    if "SPREAD" in t or "HANDICAP" in t or "让分" in title or "受让" in title:
        return True
    if re.search(r"[+-]\s*\d+\.?\d*", title):
        return True
    return False

def is_moneyline(title):
    """胜负盘：谁赢（不含让分数）。仅「Warriors vs Suns」或含 win/winner/moneyline 视为胜负盘。"""
    if not title:
        return False
    if is_spread(title):
        return False
    t = title.upper()
    if "WIN" in t or "WINNER" in t or "谁赢" in title or "胜负" in title or "MONEYLINE" in t:
        return True
    if is_warriors_suns(title):
        return True
    return False

def main():
    print("Fetching DrPufferfish positions and activity...")
    positions = get_positions()
    activity = get_activity()

    # 从持仓里筛勇士 vs 太阳（含「Spread: Suns (-5.5)」+ outcome Warriors 这类让分盘）
    pos_ws = [p for p in positions if isinstance(p, dict) and is_warriors_suns_related(p)]
    # 从活动里筛勇士 vs 太阳（今日）
    act_ws = []
    for a in activity:
        if not isinstance(a, dict):
            continue
        if not is_warriors_suns_related(a):
            continue
        ts = a.get("timestamp") or a.get("createdAt") or ""
        if ts and today in str(ts)[:10]:
            act_ws.append(a)

    # 按胜负盘 / 让分盘 分类（用 title 或 market.question）
    def get_title(item):
        if item.get("title"):
            return item["title"]
        m = item.get("market")
        if isinstance(m, dict) and m.get("question"):
            return m["question"]
        return ""

    moneyline_pos = []
    spread_pos = []
    other_related_pos = []  # 兜底：与勇士/太阳相关但标题格式未命中 spread/moneyline 的持仓
    for p in pos_ws:
        title = get_title(p)
        size = float(p.get("size", 0))
        avg = float(p.get("avgPrice", 0))
        amt = size * avg
        if amt < 1:
            continue
        outcome = p.get("outcome", "")
        rec = {"title": title, "outcome": outcome, "amount": amt, "size": size, "avgPrice": avg}
        if is_spread(title):
            spread_pos.append(rec)
        elif is_moneyline(title):
            moneyline_pos.append(rec)
        else:
            other_related_pos.append(rec)

    moneyline_act = []
    spread_act = []
    other_related_act = []
    for a in act_ws:
        title = get_title(a)
        amount = float(a.get("usdcSize", 0) or 0)
        if amount == 0:
            amount = float(a.get("size", 0) or 0) * float(a.get("price", 0) or 0)
        if amount < 1:
            continue
        outcome = a.get("outcome", "")
        rec = {"title": title, "outcome": outcome, "amount": amount}
        if is_spread(title):
            spread_act.append(rec)
        elif is_moneyline(title):
            moneyline_act.append(rec)
        else:
            other_related_act.append(rec)

    # 去重合并：同一标题+outcome 可能既有持仓也有活动，这里简单合并展示
    def merge_display(name, pos_list, act_list):
        seen = set()
        rows = []
        for r in pos_list:
            key = (r["title"][:80], r["outcome"])
            if key in seen:
                continue
            seen.add(key)
            rows.append((r["title"], r["outcome"], r["amount"], "持仓"))
        for r in act_list:
            key = (r["title"][:80], r["outcome"])
            if key in seen:
                continue
            seen.add(key)
            rows.append((r["title"], r["outcome"], r["amount"], "今日活动"))
        return rows

    ml_rows = merge_display("胜负盘", moneyline_pos, moneyline_act)
    sp_rows = merge_display("让分盘", spread_pos, spread_act)
    other_rows = merge_display("其他相关", other_related_pos, other_related_act)

    # 让分盘按分数不同分组列出
    spread_by_line = {}
    for title, outcome, amount, src in sp_rows:
        spread_by_line.setdefault((title.strip(), outcome), []).append((amount, src))
    spread_merged = []
    for (title, outcome), amts in spread_by_line.items():
        total = sum(a[0] for a in amts)
        spread_merged.append((title, outcome, total))

    print("\n" + "=" * 60)
    print("DrPufferfish 在「勇士 vs 太阳」相关市场的下注")
    print("=" * 60)

    print("\n【胜负盘】 (谁赢，不含让分)")
    if not ml_rows:
        print("  未发现胜负盘持仓或今日活动。")
    else:
        for title, outcome, amount, src in ml_rows:
            print(f"  标的: {title}")
            print(f"  下注: {outcome}（即选哪队赢）| 金额: ${amount:,.2f} | 来源: {src}")

    print("\n【让分盘】 (按赢球分差投注，如勇士让3.5分、太阳受让3.5分；不同让分数分别列出)")
    if not spread_merged:
        print("  未发现让分盘持仓或今日活动。")
    else:
        for title, outcome, total in spread_merged:
            print(f"  标的: {title}")
            print(f"  下注: {outcome} | 金额: ${total:,.2f}")
            print()

    if other_rows:
        print("\n【其他相关】 (勇士/太阳相关但未识别为胜负盘或让分盘，请检查标题格式)")
        for title, outcome, amount, src in other_rows:
            print(f"  标的: {title or '(无标题)'}")
            print(f"  下注: {outcome} | 金额: ${amount:,.2f} | 来源: {src}")

    # 若只有 activity 里有、positions 没有，也列今日活动
    if act_ws and not pos_ws:
        print("\n[Today activity - Warriors vs Suns]")
        for a in act_ws[:20]:
            title = get_title(a)
            amt = float(a.get("usdcSize", 0) or 0) or float(a.get("size", 0) or 0) * float(a.get("price", 0) or 0)
            side = a.get("side", "")
            outcome = a.get("outcome", "")
            print(f"  {title[:60]} | {side} {outcome} | ${amt:,.2f}")

if __name__ == "__main__":
    main()
