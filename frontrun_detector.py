# -*- coding: utf-8 -*-
"""
政治板块总交易量前 N 标的 → 按「顶级持仓者」汇总，只输出在「单场」（单个标的）上下注≥10 万美元的地址。
一键运行：双击 运行检测.bat；或查看 运行说明.txt 获取可复制命令与可选参数。
"""
import argparse
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone

import requests

# 标的英文名 → 中文名 缓存，避免重复翻译
_title_zh_cache = {}

# 与 ccc.py 同步的监控列表（未传 --address 时用）；若同目录可 from ccc import TARGETS
def _default_targets():
    try:
        from ccc import TARGETS
        return list(TARGETS) if TARGETS else []
    except Exception:
        return [
            {"name": "DrPufferfish", "address": "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"},
            {"name": "FeatherLeather", "address": "0xd25c72ac0928385610611c8148803dc717334d20"},
            {"name": "BreezeScout", "address": "0xf208326de73e12994c0cd2b641dddc74a319fa74"},
            {"name": "gmpm", "address": "0x14964aefa2cd7caff7878b3820a690a03c5aa429"},
            {"name": "86shin", "address": "0x1cfc6f041b5b8dad3c14b867be8482a69d45b8e0"},
            {"name": "everton4life", "address": "0x23796015f5159c76921dc869b7f95a7c57e2bf16"},
            {"name": "jtwyslljy", "address": "0x9cb990f1862568a63d8601efeebe0304225c32f2"},
            {"name": "KeyTransporter", "address": "0x94f199fb7789f1aef7fff6b758d6b375100f4c7a"},
            {"name": "WoofMaster", "address": "0x916f7165c2c836aba22edb6453cdbb5f3ea253ba"},
        ]

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# ----------------- 配置 -----------------
GAMMA_EVENTS_URL = "https://gamma-api.polymarket.com/events"
DATA_API_MARKET_URL = "https://data-api.polymarket.com/markets"
DATA_API_TRADES_URL = "https://data-api.polymarket.com/trades"
DATA_API_ACTIVITY_URL = "https://data-api.polymarket.com/activity"
# 每个标的页面的「顶级持仓者」数据（与网页一致）
DATA_API_MARKET_POSITIONS_URL = "https://data-api.polymarket.com/v1/market-positions"
REQUEST_DELAY = 0.25

# 地址「新」的定义：最早一条活动在最近 NEW_ADDRESS_DAYS 天内
NEW_ADDRESS_DAYS = 30

# 每个标的拉取的最大持仓条数（API 单次最多 500）
POSITIONS_PER_MARKET_LIMIT = 500


def _has_chinese(s):
    """判断字符串是否包含中文字符。"""
    if not s:
        return False
    return bool(re.search(r"[\u4e00-\u9fff]", s))


def _translate_with_lib(text):
    """调用 deep_translator 将英文译成中文，失败返回 None。"""
    if not text or len(text) > 4500:
        return None
    try:
        from deep_translator import GoogleTranslator
        t = GoogleTranslator(source="en", target="zh-CN").translate(text)
        return (t and t.strip()) or None
    except Exception:
        return None


def translate_title_to_chinese(title):
    """把标的英文标题译成中文：先规则匹配，仍为英文则自动调用 deep_translator。"""
    if not title or not isinstance(title, str):
        return title or ""
    title = title.strip()
    if not title:
        return title
    if title in _title_zh_cache:
        return _title_zh_cache[title]
    # 2028 民主党总统提名
    m = re.match(r"Will\s+(.+?)\s+win\s+the\s+2028\s+Democratic\s+presidential\b.*", title, re.I | re.DOTALL)
    if m:
        name = m.group(1).strip()
        zh = "2028年民主党总统提名：%s 会胜出吗" % name
        _title_zh_cache[title] = zh
        return zh
    # 2028 共和党总统提名
    m = re.match(r"Will\s+(.+?)\s+win\s+the\s+2028\s+Republican\s+presidential\b.*", title, re.I | re.DOTALL)
    if m:
        name = m.group(1).strip()
        zh = "2028年共和党总统提名：%s 会胜出吗" % name
        _title_zh_cache[title] = zh
        return zh
    # 美联储降息（50+ bps 等）
    if re.search(r"Fed\s+decrease\s+interest\s+rates\s+by\s+50", title, re.I):
        zh = "美联储会在某期限后降息50个基点以上吗"
        _title_zh_cache[title] = zh
        return zh
    if re.search(r"Fed.*(cut|rate|basis\s+point|bps)", title, re.I):
        zh = "美联储利率决定（降息幅度等）"
        _title_zh_cache[title] = zh
        return zh
    # 特朗普收购格陵兰
    if re.search(r"Trump\s+acquire\s+Greenland\s+before\s+2027", title, re.I):
        zh = "特朗普会在2027年前收购格陵兰吗"
        _title_zh_cache[title] = zh
        return zh
    # 伊朗政权倒台
    if re.search(r"Iran(ian)?\s+regime.*collapse|collapse.*Iran", title, re.I):
        zh = "伊朗政权会在规定期限前垮台吗"
        _title_zh_cache[title] = zh
        return zh
    # 俄乌停火等
    if re.search(r"Russia|Ukraine|ceasefire", title, re.I):
        t = _translate_with_lib(title)
        if t:
            _title_zh_cache[title] = t
            return t
        _title_zh_cache[title] = title
        return title
    # 凡仍为英文（无中文）则自动机翻
    if not _has_chinese(title) and (title.startswith("Will ") or "?" in title or re.search(r"\b(the|and|by|before|after)\b", title, re.I)):
        t = _translate_with_lib(title)
        if t:
            _title_zh_cache[title] = t
            return t
    _title_zh_cache[title] = title
    return title


def get_top_markets_by_volume(tag_slug="politics", top_n=10, debug=False):
    """
    从 Gamma 拉取指定板块（如政治）按「总交易量」排序的前 N 个事件，与网页「政治-总交易量」排名一致。
    每个事件只取 1 个代表市场，保证前 N 个对应网页上的 N 张卡片（民主党提名、总统获胜者、共和党提名、美联储等）。
    返回 [(condition_id, title), ...]，最多 top_n 条。
    """
    params = {
        "closed": "false",
        "active": "true",
        "limit": max(50, top_n * 3),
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

    # 与网页一致：按「总交易量」取前 top_n 个「事件」，每个事件只取 1 个代表市场（避免同一事件下多个子市场占满名单）
    out = []
    seen_cid = set()
    for ev in events:
        if len(out) >= top_n:
            break
        vol = float(ev.get("volume") or ev.get("volumeNum") or 0)
        for m in ev.get("markets") or []:
            if m.get("closed") is True:
                continue
            cid = (m.get("conditionId") or m.get("condition_id") or "").strip()
            if not cid or cid in seen_cid:
                continue
            seen_cid.add(cid)
            title = (m.get("question") or m.get("title") or ev.get("title") or cid)[:120]
            out.append((cid, title))
            break  # 每个事件只取 1 个市场，对应网页上一张「总交易量」卡片
    return out


def get_trades_for_market(condition_id, limit=2000):
    try:
        r = requests.get(
            DATA_API_TRADES_URL,
            params={"market": condition_id, "limit": limit},
            timeout=12,
        )
        if r.status_code != 200:
            return []
        data = r.json()
        trades = data if isinstance(data, list) else (data.get("data", []) or data.get("trades", []))
        return trades if isinstance(trades, list) else []
    except Exception:
        return []


def get_market_positions(condition_id, limit=POSITIONS_PER_MARKET_LIMIT):
    """
    拉取单个标的的「顶级持仓者」数据（与网页「顶级持仓者」一致）。
    返回 (by_addr, addr_to_name, addr_outcome_vols)：addr_outcome_vols[addr] = {"Yes": v1, "No": v2} 该标的下注方向与金额。
    """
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
        addr_outcome_vols = defaultdict(lambda: {"Yes": 0.0, "No": 0.0})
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
            outcome = (block.get("outcome") or "").strip()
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
                direction = (pos.get("outcome") or outcome or "").strip()
                d = direction.upper() if direction else ""
                if d in ("YES", "Y") or direction == "是":
                    addr_outcome_vols[addr]["Yes"] += val
                elif d in ("NO", "N") or direction == "否":
                    addr_outcome_vols[addr]["No"] += val
                else:
                    idx = pos.get("outcomeIndex", 0)
                    if idx == 0:
                        addr_outcome_vols[addr]["Yes"] += val
                    else:
                        addr_outcome_vols[addr]["No"] += val
        return dict(by_addr), dict(addr_to_name), dict(addr_outcome_vols)
    except Exception:
        return {}, {}, {}


def is_new_address(addr, days=NEW_ADDRESS_DAYS):
    """拉取该地址近期活动，若最早一条在 days 天内则视为新地址。"""
    if not addr or len(addr) < 40:
        return False
    try:
        r = requests.get(
            DATA_API_ACTIVITY_URL,
            params={"user": addr.lower(), "limit": 50, "sortBy": "TIMESTAMP", "sortDirection": "ASC"},
            timeout=8,
        )
        if r.status_code != 200:
            return False
        data = r.json()
        items = data if isinstance(data, list) else (data.get("data", []) or [])
        if not items:
            return True
        ts_list = []
        for it in items:
            ts = it.get("timestamp") or it.get("createdAt")
            if ts is not None:
                try:
                    ts_list.append(int(float(ts)))
                except Exception:
                    pass
        if not ts_list:
            return True
        oldest = min(ts_list)
        now = time.time()
        return (now - oldest) <= days * 24 * 3600
    except Exception:
        return False


def get_address_volume_on_market(trades, target_address):
    """从该市场成交中统计指定地址的 BUY 投注总量（USD）。"""
    target = (target_address or "").strip().lower()
    if not target or len(target) < 40:
        return 0.0
    total = 0.0
    for t in trades:
        side = (t.get("side") or "").upper()
        if "BUY" not in side and side != "YES":
            continue
        addr = (t.get("proxyWallet") or t.get("maker_address") or t.get("owner") or "").strip().lower()
        if addr != target:
            continue
        size = float(t.get("size") or 0)
        price = float(t.get("price") or 0)
        size_usd = size * price if price else size
        if size_usd >= MIN_TRADE_SIZE_USD:
            total += size_usd
    return total


def collect_all_addresses_from_trades(trades):
    """从该市场成交中提取所有 BUY 的地址及其金额，返回 {addr: total_usd}。"""
    by_addr = defaultdict(float)
    for t in trades:
        side = (t.get("side") or "").upper()
        if "BUY" not in side and side != "YES":
            continue
        addr = (t.get("proxyWallet") or t.get("maker_address") or t.get("owner") or "").strip().lower()
        if not addr or len(addr) < 40:
            continue
        size_usd = None
        if t.get("value") is not None:
            size_usd = float(t.get("value"))
        if size_usd is None and (t.get("usdcSize") or t.get("size")) is not None:
            size = float(t.get("usdcSize") or t.get("size") or 0)
            price = float(t.get("price") or 0)
            size_usd = size * price if price else size
        if size_usd is None or size_usd <= 0:
            continue
        by_addr[addr] += size_usd
    return dict(by_addr)


def main():
    parser = argparse.ArgumentParser(description="政治投注总金额前10的标的 → 找出总投注≥10万的ID/地址")
    parser.add_argument("--tag", default="politics", help="板块: politics, economics, all")
    parser.add_argument("--top-markets", type=int, default=10, help="政治投注总金额前 N 名的标的（默认 10）")
    parser.add_argument("--min-amount", type=float, default=100000, help="只显示「单场下注」≥此金额的地址（USD，默认 10 万）")
    parser.add_argument("--exclude-known", action="store_true", help="排除 ccc.py TARGETS，只显示新发现的地址")
    parser.add_argument("--debug", action="store_true", help="打印调试信息")
    args = parser.parse_args()

    tag = args.tag or "politics"
    top_n = max(1, args.top_markets)
    min_k = args.min_amount / 10000
    # 首行：一目了然看到本次在看什么
    print("")
    print("【本次】政治板块 总交易量前 %d 个标的 | 仅显示「单场下注」≥ %.0f 万美元的地址（任一标的下注≥门槛即入选）" % (top_n, min_k))
    print("")
    markets = get_top_markets_by_volume(tag_slug=tag, top_n=top_n, debug=args.debug)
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
                ov = outcome_vols.get(addr, {"Yes": 0.0, "No": 0.0})
                detail_by_addr[addr].append((title, ov.get("Yes", 0.0), ov.get("No", 0.0)))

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
    # 筛选：至少有一个「单场」（单个标的）下注金额 ≥ 门槛才显示
    def max_single_bet(addr):
        rows = detail_by_addr.get(addr, [])
        return max((r[1] + r[2] for r in rows), default=0)
    show_list = [(addr, total) for addr, total in all_sorted
                 if max_single_bet(addr) >= args.min_amount][: 50]

    print("=" * 60)
    if not show_list:
        print("结果：在这 %d 个标的中，无人「单场下注」达到 %.0f 万美元。" % (top_n, args.min_amount / 10000))
        print("可尝试：--min-amount 50000 降低门槛后重跑。")
        return
    print("结果：至少在一个标的上单场下注 ≥ %.0f 万美元的地址（共 %d 人）" % (args.min_amount / 10000, len(show_list)))
    print("=" * 60)
    for i, (addr, total) in enumerate(show_list, 1):
        print("\n【%d】%s" % (i, addr))
        uid = addr_to_name.get(addr) or "-"
        print("    用户ID: %s" % uid)
        print("    总投注: $%.2f" % total)
        rows = detail_by_addr.get(addr, [])
        rows.sort(key=lambda x: -(x[1] + x[2]))
        print("    投了哪些标的:")
        for title, vol_yes, vol_no in rows:
            title_zh = translate_title_to_chinese(title)
            t_short = (title_zh[:48] + "..." if len(title_zh) > 48 else title_zh)
            parts = []
            if vol_yes > 0:
                parts.append("是 $%.2f" % vol_yes)
            if vol_no > 0:
                parts.append("否 $%.2f" % vol_no)
            dir_str = "  ".join(parts) if parts else "$0"
            print("      %s  %s" % (t_short, dir_str))


if __name__ == "__main__":
    main()
