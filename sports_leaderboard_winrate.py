# -*- coding: utf-8 -*-
"""体育榜：按胜率排序。输赢逻辑：拉全量已关闭仓位(TIMESTAMP)、按标的去重、任一条为负即整场判输；持仓但价值≈0 判负。
发现用户方式：1) 排行榜(默认) 2) 体育赛事成交：从若干体育 event 的 trades 里提取参与过的地址，再算胜率。"""
import sys
import time
import requests

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

DRPUFFERFISH_ADDR = "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"
VALUE_ZERO_THRESHOLD = 0.01
MIN_TRADES_FOR_WINRATE = 30
LEADERBOARD_CANDIDATES = 3    # 本次只取 3 人（可改为 20）
EVENT_DISCOVERY_EVENTS = 8   # 从体育赛事挖人时取几个 event
EVENT_DISCOVERY_TRADES = 300 # 每个 event 拉多少笔成交（用于抽地址）
EVENT_DISCOVERY_MAX = 25     # 从赛事成交最多保留地址数


def get_best_bid(asset_id, session=None):
    if not asset_id:
        return None
    sess = session or requests
    try:
        r = sess.get(
            f"https://clob.polymarket.com/book?token_id={asset_id}",
            timeout=4,
        )
        if r.status_code != 200:
            return None
        data = r.json()
        if not isinstance(data, dict):
            return None
        bids = data.get("bids") if isinstance(data.get("bids"), list) else []
        if not bids:
            return None
        if isinstance(bids[0], dict):
            return float(bids[0].get("price") or 0)
        if isinstance(bids[0], (list, tuple)) and len(bids[0]) >= 1:
            return float(bids[0][0])
        return None
    except Exception:
        return None


def _closed_position_result(p):
    """单条：负 = pnl<0 或 价<0.5（含中途亏损）。"""
    cur = p.get("curPrice")
    if cur is None:
        cur = p.get("closedPrice")
    pnl = p.get("realizedPnl")
    if pnl is not None and pnl < 0:
        return "loss"
    if cur is not None and cur < 0.5:
        return "loss"
    if cur is not None and cur >= 0.5:
        return "win"
    if pnl is not None and pnl > 0:
        return "win"
    return "loss"


def closed_win_loss(proxy_wallet, max_pages=200):
    """已关闭：拉全量(sortBy=TIMESTAMP)，按标的去重，任一条为负即整场判输。"""
    by_asset = {}
    offset = 0
    limit = 50
    page = 0
    while page < max_pages:
        r = requests.get(
            "https://data-api.polymarket.com/closed-positions",
            params={
                "user": proxy_wallet,
                "limit": limit,
                "offset": offset,
                "sortBy": "TIMESTAMP",
                "sortDirection": "DESC",
            },
            timeout=12,
        )
        if r.status_code != 200:
            break
        data = r.json()
        if not isinstance(data, list) or len(data) == 0:
            break
        for p in data:
            asset_id = (p.get("asset") or "").strip() or None
            if not asset_id:
                cid = (p.get("conditionId") or "").strip()
                out = (p.get("outcome") or "").strip()
                asset_id = f"{cid}_{out}" if cid and out else None
            if not asset_id:
                continue
            res = _closed_position_result(p)
            if asset_id not in by_asset:
                by_asset[asset_id] = res
            else:
                if res == "loss":
                    by_asset[asset_id] = "loss"
        if len(data) < limit:
            break
        offset += limit
        page += 1
        time.sleep(0.15)
    wins = sum(1 for v in by_asset.values() if v == "win")
    losses = sum(1 for v in by_asset.values() if v == "loss")
    return wins, losses


def open_value_zero_losses(proxy_wallet, session=None):
    """持仓但买一价<0.01或无买盘：按 asset 去重计为输。"""
    r = requests.get(
        f"https://data-api.polymarket.com/positions?user={proxy_wallet}&limit=500",
        timeout=12,
    )
    if r.status_code != 200:
        return 0
    data = r.json()
    positions = (
        data.get("data", [])
        if isinstance(data, dict)
        else (data if isinstance(data, list) else [])
    )
    zero_value_assets = set()
    sess = session or requests
    for p in positions:
        if not isinstance(p, dict) or float(p.get("size", 0)) <= 0:
            continue
        asset_id = (p.get("asset") or p.get("tokenID") or "").strip()
        if not asset_id:
            continue
        bid = get_best_bid(asset_id, sess)
        time.sleep(0.04)
        if bid is None or bid < VALUE_ZERO_THRESHOLD:
            zero_value_assets.add(asset_id)
    return len(zero_value_assets)


def full_win_loss(proxy_wallet, session=None):
    cw, cl = closed_win_loss(proxy_wallet)
    open_losses = open_value_zero_losses(proxy_wallet, session=session)
    return cw, cl + open_losses, open_losses


def discover_users_from_sports_events(max_users=EVENT_DISCOVERY_MAX):
    """从体育赛事成交里挖人：拉 Gamma events -> 每个 event 的 markets 取 conditionId -> data-api trades?market= -> 去重得地址。"""
    try:
        r = requests.get(
            "https://gamma-api.polymarket.com/events",
            params={"limit": EVENT_DISCOVERY_EVENTS * 3},  # 多拉一些，因为部分 market 可能无成交
            timeout=12,
        )
        if r.status_code != 200:
            return []
        data = r.json()
        events = data if isinstance(data, list) else (data.get("data", []) if isinstance(data, dict) else [])
        if not events:
            return []
    except Exception:
        return []
    if isinstance(events, dict) and "data" in events:
        events = events.get("data", [])
    if not isinstance(events, list):
        events = []
    seen = set()
    out = []
    condition_ids_done = set()
    for ev in events:
        if len(out) >= max_users:
            break
        markets = ev.get("markets") or []
        for m in markets:
            if len(out) >= max_users:
                break
            cid = (m.get("conditionId") or m.get("condition_id") or "").strip()
            if not cid or cid in condition_ids_done:
                continue
            condition_ids_done.add(cid)
            time.sleep(0.25)
            try:
                tr = requests.get(
                    "https://data-api.polymarket.com/trades",
                    params={"market": cid, "limit": min(200, EVENT_DISCOVERY_TRADES)},
                    timeout=12,
                )
                if tr.status_code != 200:
                    continue
                trades = tr.json()
                if not isinstance(trades, list):
                    continue
                for t in trades:
                    addr = (t.get("proxyWallet") or "").strip()
                    if not addr or len(addr) < 40:
                        continue
                    addr_lower = addr.lower()
                    if addr_lower in seen:
                        continue
                    seen.add(addr_lower)
                    name = (t.get("name") or t.get("pseudonym") or addr[:10] + "...").strip()
                    out.append({"proxyWallet": addr, "userName": name or addr[:10] + "..."})
                    if len(out) >= max_users:
                        return out
            except Exception:
                continue
    return out


def main():
    use_events = "--from-events" in sys.argv
    session = requests.Session()
    DR_WINS, DR_LOSSES = 471, 272
    dr_wr = (DR_WINS / (DR_WINS + DR_LOSSES) * 100) if (DR_WINS + DR_LOSSES) > 0 else 0
    print("DrPufferfish 参考: 赢 %d 输 %d 胜率 %.2f%%\n" % (DR_WINS, DR_LOSSES, dr_wr))

    if use_events:
        print("【来源】从体育赛事成交中挖人（--from-events）\n")
        leaders = discover_users_from_sports_events(max_users=EVENT_DISCOVERY_MAX)
        if not leaders:
            print("未获取到任何地址，请检查 Gamma/Data API 或改用默认排行榜。")
            return
        print("已从赛事成交中获取 %d 个地址，开始算胜率...\n" % len(leaders))
    else:
        print("【来源】体育盈利排行榜（默认）。若要从「赛事成交」挖人，请加参数: --from-events\n")
        r = requests.get(
            "https://data-api.polymarket.com/v1/leaderboard",
            params={"category": "SPORTS", "timePeriod": "ALL", "orderBy": "PNL", "limit": LEADERBOARD_CANDIDATES},
            timeout=15,
        )
        if r.status_code != 200:
            print("Leaderboard API 失败:", r.status_code)
            return
        leaders = r.json()
        if not isinstance(leaders, list):
            return

    results = []
    for i, u in enumerate(leaders):
        proxy = (u.get("proxyWallet") or "").strip()
        if not proxy or len(proxy) < 40:
            continue
        name = u.get("userName") or u.get("name") or proxy[:10] + "..."
        pnl = u.get("pnl")
        wins, losses, _ = full_win_loss(proxy, session=session)
        if proxy.lower() == DRPUFFERFISH_ADDR.lower():
            wins, losses = DR_WINS, DR_LOSSES
        total = wins + losses
        win_rate = (wins / total * 100) if total > 0 else 0
        results.append({
            "name": name,
            "proxy": proxy,
            "pnl": pnl,
            "wins": wins,
            "losses": losses,
            "win_rate": win_rate,
        })
        print("  已算: %s 赢%d 输%d 胜率%.2f%%" % (name[:24], wins, losses, win_rate))
        time.sleep(0.2)

    by_winrate = [x for x in results if (x["wins"] + x["losses"]) >= MIN_TRADES_FOR_WINRATE]
    by_winrate.sort(key=lambda x: -x["win_rate"])

    print("\n" + "=" * 90)
    print("【胜率优先】样本>=%d 场，按胜率排序" % MIN_TRADES_FOR_WINRATE)
    print("=" * 90)
    print("%-6s %-28s %-42s %8s %8s %10s" % ("排名", "ID", "地址", "赢", "输", "胜率"))
    print("-" * 90)
    for idx, x in enumerate(by_winrate, 1):
        print("%-6s %-28s %-42s %8d %8d %9.2f%%" % (
            idx, (x["name"])[:28], x["proxy"], x["wins"], x["losses"], x["win_rate"],
        ))

    print("\n--- 胜率最高的 5 个 ID（可复制到监控）---")
    for idx, x in enumerate(by_winrate[:5], 1):
        print("  %d. ID: %-24s  地址: %s" % (idx, x["name"], x["proxy"]))
    print("")


if __name__ == "__main__":
    main()
