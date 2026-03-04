# -*- coding: utf-8 -*-
"""DrPufferfish 输赢场次：已关闭仓位按 API 判赢/输；当前持仓中价值为 0（买一价≈0）的未结算订单判为输。"""
import sys
import time
import requests

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 与 ccc.py 中一致
DRPUFFERFISH_ADDR = "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"
VALUE_ZERO_THRESHOLD = 0.01  # 买一价 < 此值视为价值为 0，判负


def get_best_bid(asset_id, session=None):
    """取该 token 的买一价，用于判断当前持仓是否「价值为 0」。"""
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


def main():
    addr = DRPUFFERFISH_ADDR

    # ---------- 1) 已关闭仓位：赢/输 ----------
    closed_all = []
    offset = 0
    limit = 50
    while True:
        r = requests.get(
            "https://data-api.polymarket.com/closed-positions",
            params={"user": addr, "limit": limit, "offset": offset},
            timeout=15,
        )
        if r.status_code != 200:
            break
        data = r.json()
        if not isinstance(data, list) or len(data) == 0:
            break
        closed_all.extend(data)
        if len(data) < limit:
            break
        offset += limit

    closed_wins = []
    closed_losses = []
    for p in closed_all:
        cur = p.get("curPrice")
        pnl = p.get("realizedPnl")
        if cur is not None:
            if cur >= 0.5:
                closed_wins.append(p)
            else:
                closed_losses.append(p)
        elif pnl is not None:
            if pnl > 0:
                closed_wins.append(p)
            else:
                closed_losses.append(p)
        else:
            closed_losses.append(p)

    # ---------- 2) 当前持仓：价值为 0 的判为输 ----------
    r2 = requests.get(
        f"https://data-api.polymarket.com/positions?user={addr}&limit=500",
        timeout=15,
    )
    positions = []
    if r2.status_code == 200:
        data = r2.json()
        positions = (
            data.get("data", [])
            if isinstance(data, dict)
            else (data if isinstance(data, list) else [])
        )

    open_value_zero_losses = []
    # 只检查前 200 个持仓的买一价，避免请求过多超时；若持仓量很大可适当提高
    max_check = 200
    session = requests.Session()
    for i, p in enumerate(positions):
        if i >= max_check:
            break
        if not isinstance(p, dict):
            continue
        size = float(p.get("size", 0))
        if size <= 0:
            continue
        asset_id = p.get("asset") or p.get("tokenID")
        best_bid = get_best_bid(asset_id, session) if asset_id else None
        time.sleep(0.08)
        if best_bid is None or best_bid < VALUE_ZERO_THRESHOLD:
            title = (
                p.get("title")
                or (p.get("market") or {}).get("question", "")
                or ""
            )
            outcome = p.get("outcome", "")
            open_value_zero_losses.append(
                {"title": title, "outcome": outcome, "bid": best_bid}
            )

    # ---------- 汇总输出 ----------
    total_wins = len(closed_wins)
    total_losses = len(closed_losses) + len(open_value_zero_losses)

    print("目标: DrPufferfish")
    print("地址:", addr)
    print("")
    print("【已结算仓位】closed-positions API")
    print("  赢:", len(closed_wins), "场")
    print("  输:", len(closed_losses), "场")
    print("  已关闭合计:", len(closed_all), "场")
    print("")
    print("【当前持仓中价值≈0 的未结算订单】判为输")
    print("  数量:", len(open_value_zero_losses), "场")
    print("  （买一价 < {} 或无买盘）".format(VALUE_ZERO_THRESHOLD))
    print("")
    print("=" * 60)
    print("总赢:", total_wins, "场")
    print("总输:", total_losses, "场")
    print("  （已结算输", len(closed_losses), "+ 未结算价值≈0 判负", len(open_value_zero_losses), "）")
    print("=" * 60)

    if open_value_zero_losses:
        print("")
        print("--- 价值≈0 判负的未结算订单（前 15）---")
        for p in open_value_zero_losses[:15]:
            title = (p.get("title") or "")[:52]
            outcome = p.get("outcome", "")
            bid = p.get("bid")
            bid_str = ("%.2f" % bid) if bid is not None else "无买盘"
            print(" ", title, "|", outcome, "| 买一:", bid_str)


if __name__ == "__main__":
    main()
