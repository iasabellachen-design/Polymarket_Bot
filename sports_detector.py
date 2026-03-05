# -*- coding: utf-8 -*-
"""
体育板块总交易量前 N 标的 → 按「顶级持仓者」汇总，只输出在「单场」（单个标的）上下注≥10 万美元的地址。
逻辑与政治版一致：取体育板块总交易量前 N 个事件，每事件 1 个代表标的，汇总每个地址在这些标的内总持仓，只显示≥门槛的地址。
一键运行：双击 运行体育.bat；或查看 运行说明-体育.txt。
"""
import argparse
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta

import requests

_title_zh_cache = {}


def _default_targets():
    try:
        from ccc import TARGETS
        return list(TARGETS) if TARGETS else []
    except Exception:
        return []


if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

GAMMA_EVENTS_URL = "https://gamma-api.polymarket.com/events"
DATA_API_MARKET_POSITIONS_URL = "https://data-api.polymarket.com/v1/market-positions"
REQUEST_DELAY = 0.25
POSITIONS_PER_MARKET_LIMIT = 500


def _has_chinese(s):
    if not s:
        return False
    return bool(re.search(r"[\u4e00-\u9fff]", s))


def _translate_with_lib(text):
    if not text or len(text) > 4500:
        return None
    try:
        from deep_translator import GoogleTranslator
        t = GoogleTranslator(source="en", target="zh-CN").translate(text)
        return (t and t.strip()) or None
    except Exception:
        return None


def _outcome_label_to_chinese(label):
    """把 outcome 名称（如 Kraken、Islanders）译成中文，并统一为「X胜」格式。"""
    if not label:
        return ""
    if _has_chinese(label):
        if label.endswith("胜"):
            return label
        return label + "胜"
    t = _translate_with_lib(label.replace(" S", "").strip())
    out = (t and t.strip()) or label
    if out and not out.endswith("胜"):
        out = out + "胜"
    return out


def _sports_outcome_label(title_zh, raw_label):
    """体育盘：若 raw_label 为 是/否 且标题含 vs，则解析为「X胜」/「Y胜」。"""
    if raw_label and raw_label not in ("是", "否"):
        return raw_label
    if not title_zh or " vs" not in title_zh.lower():
        return raw_label if raw_label else "是"
    m = re.search(r"^(.+?)\s+vs\.?\s+(.+?)(?:\s|$|\)|（|:)", title_zh.strip(), re.I | re.DOTALL)
    if not m:
        m = re.search(r"^(.+?)\s+vs\.?\s+(.+)", title_zh.strip(), re.I)
    if m:
        a, b = m.group(1).strip(), m.group(2).strip()
        if a and b:
            if raw_label == "是":
                return "%s胜" % a
            if raw_label == "否":
                return "%s胜" % b
    return raw_label if raw_label else "是"


def translate_title_to_chinese(title):
    """标的英文标题译成中文，体育类以机翻为主。"""
    if not title or not isinstance(title, str):
        return title or ""
    title = title.strip()
    if not title:
        return title
    if title in _title_zh_cache:
        return _title_zh_cache[title]
    if _has_chinese(title):
        _title_zh_cache[title] = title
        return title
    t = _translate_with_lib(title)
    if t:
        _title_zh_cache[title] = t
        return t
    _title_zh_cache[title] = title
    return title


def _parse_end_date_days_ahead(obj):
    """从 event 或 market 中解析 endDate，返回「距今天数」（未来为正），解析失败返回 None。"""
    end_raw = (obj.get("endDate") or obj.get("end_date") or "").strip()
    if not end_raw:
        return None
    try:
        if "T" in str(end_raw):
            dt = datetime.fromisoformat(str(end_raw).replace("Z", "+00:00").replace("+00:00", ""))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        else:
            ts = int(float(end_raw))
            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        now = datetime.now(timezone.utc)
        return (dt - now).days
    except Exception:
        return None


def get_top_markets_by_volume(tag_slug="sports", top_n=10, debug=False, max_days_ahead=None, markets_per_event=3):
    """从 Gamma 拉取指定板块按「总交易量」排序的事件，每事件取最多 markets_per_event 个市场，凑满 top_n 个标的；有 max_days_ahead 时只保留结束日在该天数内的标的。"""
    event_limit = max(150, top_n * 5) if max_days_ahead else max(50, top_n * 3)
    params = {
        "closed": "false",
        "active": "true",
        "limit": event_limit,
        "order": "volume",
        "ascending": "false",
    }
    if tag_slug and tag_slug.lower() != "all":
        params["tag_slug"] = tag_slug.strip()
    try:
        r = requests.get(GAMMA_EVENTS_URL, params=params, timeout=15)
        if debug:
            print("[调试] Gamma URL: %s" % r.url, file=sys.stderr)
        if r.status_code != 200:
            return []
        data = r.json()
        events = data if isinstance(data, list) else (data.get("data", []) or data.get("events", []))
        if not isinstance(events, list):
            events = []
    except Exception as e:
        print("拉取 Gamma events 失败:", e, file=sys.stderr)
        return []

    out = []
    seen_cid = set()
    for ev in events:
        if len(out) >= top_n:
            break
        taken = 0
        for m in ev.get("markets") or []:
            if taken >= markets_per_event:
                break
            if m.get("closed") is True:
                continue
            cid = (m.get("conditionId") or m.get("condition_id") or "").strip()
            if not cid or cid in seen_cid:
                continue
            if max_days_ahead is not None and max_days_ahead > 0:
                days = _parse_end_date_days_ahead(m) or _parse_end_date_days_ahead(ev)
                if days is not None and (days > max_days_ahead or days < 0):
                    continue
            seen_cid.add(cid)
            title = (m.get("question") or m.get("title") or ev.get("title") or cid)[:120]
            out.append((cid, title))
            taken += 1
    return out


def get_market_positions(condition_id, limit=POSITIONS_PER_MARKET_LIMIT):
    """拉取单个标的的顶级持仓，返回 (by_addr, addr_to_name, addr_outcome_vols)。"""
    try:
        r = requests.get(
            DATA_API_MARKET_POSITIONS_URL,
            params={
                "market": condition_id,
                "status": "OPEN",
                "sortBy": "TOKENS",
                "sortDirection": "DESC",
                "limit": limit,
            },
            timeout=15,
        )
        if r.status_code != 200:
            return {}, {}, {}
        data = r.json()
        if not isinstance(data, list):
            return {}, {}, {}
        by_addr = {}
        addr_to_name = {}
        # 按「具体 outcome 名称」汇总（体育盘常为队伍/选手名），无名称时用 是/否
        addr_outcome_vols = defaultdict(lambda: defaultdict(float))
        for block in data:
            if not isinstance(block, dict):
                continue
            positions = block.get("positions")
            if isinstance(positions, list):
                pos_list = positions
            elif block.get("proxyWallet") or block.get("owner"):
                pos_list = [block]
            else:
                continue
            outcome_label = (block.get("outcome") or "").strip()
            for pos in pos_list:
                addr = (pos.get("proxyWallet") or pos.get("owner") or "").strip()
                if not addr or len(addr) < 40:
                    continue
                addr = addr.lower()
                name = (pos.get("name") or pos.get("username") or "").strip()
                if name and addr not in addr_to_name:
                    addr_to_name[addr] = name
                total_bought = pos.get("totalBought")
                if total_bought is not None:
                    val = float(total_bought)
                else:
                    curr = pos.get("currentValue")
                    if curr is not None:
                        val = float(curr)
                    else:
                        size = float(pos.get("size") or 0)
                        avg = float(pos.get("avgPrice") or 0)
                        val = size * avg if avg else size
                if val <= 0:
                    continue
                by_addr[addr] = by_addr.get(addr, 0) + val
                label = (pos.get("outcome") or outcome_label or "").strip()
                if not label or label.upper() in ("YES", "NO", "Y", "N"):
                    idx = pos.get("outcomeIndex", 0)
                    label = "是" if idx == 0 else "否"
                addr_outcome_vols[addr][label] += val
        outcome_plain = {a: dict(v) for a, v in addr_outcome_vols.items()}
        return dict(by_addr), dict(addr_to_name), outcome_plain
    except Exception:
        return {}, {}, {}


def main():
    parser = argparse.ArgumentParser(description="体育板块总交易量前10的标的 → 找出单场下注≥10万的ID/地址")
    parser.add_argument("--tag", default="sports", help="板块: sports（默认）, politics, economics, all")
    parser.add_argument("--top-markets", type=int, default=40, help="总交易量前 N 名的标的（默认 40，场次多样本才够）")
    parser.add_argument("--min-amount", type=float, default=100000, help="只显示「单场下注」≥此金额的地址（USD，默认 10 万）")
    parser.add_argument("--max-days", type=int, default=7, help="只统计结束日在未来 N 天内的标的（默认 7=一周内，场次更多；2=仅两天内）")
    parser.add_argument("--markets-per-event", type=int, default=5, help="每个事件取几个标的（默认 5，同赛事多场都算进来）")
    parser.add_argument("--exclude-known", action="store_true", help="排除 ccc.py TARGETS")
    parser.add_argument("--debug", action="store_true", help="调试")
    args = parser.parse_args()

    tag = args.tag or "sports"
    top_n = max(1, args.top_markets)
    min_k = args.min_amount / 10000
    max_days = getattr(args, "max_days", 7)
    if max_days is None or max_days <= 0:
        max_days = None
    per_ev = max(1, getattr(args, "markets_per_event", 5))
    print("")
    if max_days:
        print("【本次】体育板块 总交易量前 %d 个标的（仅结束日在未来 %d 天内）| 每事件最多 %d 个标的 | 单场下注 ≥ %.0f 万美元" % (top_n, max_days, per_ev, min_k))
    else:
        print("【本次】体育板块 总交易量前 %d 个标的（每事件最多 %d 个）| 单场下注 ≥ %.0f 万美元" % (top_n, per_ev, min_k))
    print("")
    markets = get_top_markets_by_volume(tag_slug=tag, top_n=top_n, debug=args.debug, max_days_ahead=max_days, markets_per_event=per_ev)
    print("正在拉取 %d 个标的的顶级持仓并汇总…\n" % len(markets))

    total_by_addr = defaultdict(float)
    detail_by_addr = defaultdict(list)
    addr_to_name = {}
    for cid, title in markets:
        time.sleep(REQUEST_DELAY)
        by_addr, names, outcome_vols = get_market_positions(cid)
        for addr, name in names.items():
            if name and (addr not in addr_to_name or not addr_to_name.get(addr)):
                addr_to_name[addr] = name
        for addr, vol in by_addr.items():
            total_by_addr[addr] += vol
            if vol > 0:
                ov = outcome_vols.get(addr, {})
                detail_by_addr[addr].append((title, dict(ov)))

    exclude_known = getattr(args, "exclude_known", False)
    known = set()
    if exclude_known:
        for t in _default_targets():
            a = (t.get("address") or "").strip().lower()
            if a and len(a) >= 40:
                known.add(a)
    all_sorted = [(addr, total) for addr, total in total_by_addr.items()
                  if not exclude_known or addr not in known]
    all_sorted.sort(key=lambda x: -x[1])
    def max_single_bet(addr):
        rows = detail_by_addr.get(addr, [])
        return max((sum(r[1].values()) for r in rows), default=0)
    show_list = [(addr, total) for addr, total in all_sorted
                 if max_single_bet(addr) >= args.min_amount][:50]

    print("=" * 60)
    if not show_list:
        print("结果：在这 %d 个标的中，无人「单场下注」达到 %.0f 万美元。" % (top_n, args.min_amount / 10000))
        print("可尝试：--min-amount 50000 降低门槛后重跑。")
        return
    print("结果：至少在一个标的上单场下注 ≥ %.0f 万美元的地址（共 %d 人）" % (args.min_amount / 10000, len(show_list)))
    print("=" * 60)
    for i, (addr, total) in enumerate(show_list, 1):
        print("\n【%d】%s" % (i, addr))
        print("    用户ID: %s" % (addr_to_name.get(addr) or "-"))
        print("    总投注: $%.2f" % total)
        rows = detail_by_addr.get(addr, [])
        rows.sort(key=lambda x: -sum(x[1].values()))
        print("    投了哪些标的:")
        for title, outcome_vols in rows:
            title_zh = translate_title_to_chinese(title)
            t_short = (title_zh[:44] + "..." if len(title_zh) > 44 else title_zh)
            for label, vol in sorted(outcome_vols.items(), key=lambda x: -x[1]):
                if vol <= 0:
                    continue
                display_label = _sports_outcome_label(title_zh, label)
                display_label = _outcome_label_to_chinese(display_label)
                print("      %s  押 %s $%.2f" % (t_short, display_label, vol))


def build_sports_whale_report(
    top_markets=60,
    markets_per_event=6,
    max_days=7,
    min_amount=100000,
    max_entries=15,
    max_bets_per_addr=5,
):
    """跑一遍体育大户统计，返回用于电报推送的 HTML 文本。供 ccc.py 每小时调用。"""
    try:
        tag = "sports"
        top_n = max(1, top_markets)
        per_ev = max(1, markets_per_event)
        min_k = min_amount / 10000
        max_days_ahead = None if max_days is None or max_days <= 0 else max_days
        markets = get_top_markets_by_volume(
            tag_slug=tag, top_n=top_n, debug=False,
            max_days_ahead=max_days_ahead, markets_per_event=per_ev,
        )
        if not markets:
            return "🏀 <b>体育大户（每小时）</b>\n\n暂无符合条件标的或拉取失败。"
        total_by_addr = defaultdict(float)
        detail_by_addr = defaultdict(list)
        addr_to_name = {}
        for cid, title in markets:
            time.sleep(REQUEST_DELAY)
            by_addr, names, outcome_vols = get_market_positions(cid)
            for addr, name in names.items():
                if name and (addr not in addr_to_name or not addr_to_name.get(addr)):
                    addr_to_name[addr] = name
            for addr, vol in by_addr.items():
                total_by_addr[addr] += vol
                if vol > 0:
                    ov = outcome_vols.get(addr, {})
                    detail_by_addr[addr].append((title, dict(ov)))
        all_sorted = [(addr, total) for addr, total in total_by_addr.items()]
        all_sorted.sort(key=lambda x: -x[1])
        def max_single_bet(addr):
            rows = detail_by_addr.get(addr, [])
            return max((sum(r[1].values()) for r in rows), default=0)
        show_list = [
            (addr, total) for addr, total in all_sorted
            if max_single_bet(addr) >= min_amount
        ][:max_entries]
        now_time = __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            "🏀 <b>体育大户（每小时推送）</b>",
            "⏰ <b>时间:</b> %s" % now_time,
            "📋 一周内、60 标的/每事件 6 个，单场下注 ≥ 10 万美元，共 %d 人\n" % len(show_list),
        ]
        for i, (addr, total) in enumerate(show_list, 1):
            uid = addr_to_name.get(addr) or "-"
            lines.append("<b>【%d】</b> %s" % (i, uid))
            lines.append("   💵 总投注: $%s" % ("%.2f" % total))
            rows = detail_by_addr.get(addr, [])
            rows.sort(key=lambda x: -sum(x[1].values()))
            for title, outcome_vols in rows[:max_bets_per_addr]:
                title_zh = translate_title_to_chinese(title)
                t_short = (title_zh[:36] + "…" if len(title_zh) > 36 else title_zh)
                for label, vol in sorted(outcome_vols.items(), key=lambda x: -x[1]):
                    if vol <= 0:
                        continue
                    display_label = _sports_outcome_label(title_zh, label)
                    display_label = _outcome_label_to_chinese(display_label)
                    lines.append("   • %s 押 %s $%.2f" % (t_short, display_label, vol))
            if len(rows) > max_bets_per_addr:
                lines.append("   … 余 %d 个标的" % (len(rows) - max_bets_per_addr))
            lines.append("")
        return "\n".join(lines)
    except Exception as e:
        return "🏀 <b>体育大户（每小时）</b>\n\n生成失败: %s" % str(e)


if __name__ == "__main__":
    main()
