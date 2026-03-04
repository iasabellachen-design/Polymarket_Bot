# -*- coding: utf-8 -*-
"""查询指定地址在 Polymarket 上的活跃持仓，并拉取当前盘口作为「当前市场隐含胜率」。"""
import sys
import requests

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 本脚本独立使用：按需修改为要查询的地址（与 ccc.py 监控目标无强绑定）
ADDR = "0xc2e7800b5af46e6093872b177b7a5e7f0563be51"


def get_market_bid_ask(asset_id):
    """与 ccc.py 一致：取该 token 的买一/卖一，用于算当前市场隐含胜率。"""
    if not asset_id:
        return None, None
    try:
        url = f"https://clob.polymarket.com/book?token_id={asset_id}"
        resp = requests.get(url, timeout=5)
        if resp.status_code != 200:
            return None, None
        data = resp.json()
        if not isinstance(data, dict):
            return None, None
        bids = data.get("bids") if isinstance(data.get("bids"), list) else []
        asks = data.get("asks") if isinstance(data.get("asks"), list) else []
        best_bid = best_ask = None
        if bids and isinstance(bids[0], dict):
            best_bid = float(bids[0].get("price") or 0)
        elif bids and isinstance(bids[0], (list, tuple)) and len(bids[0]) >= 1:
            best_bid = float(bids[0][0])
        if asks and isinstance(asks[0], dict):
            best_ask = float(asks[0].get("price") or 0)
        elif asks and isinstance(asks[0], (list, tuple)) and len(asks[0]) >= 1:
            best_ask = float(asks[0][0])
        if best_bid is not None and best_ask is not None and best_bid > 0:
            return best_bid, best_ask
        return None, None
    except Exception:
        return None, None


def main():
    r = requests.get(
        f"https://data-api.polymarket.com/positions?user={ADDR}&limit=500",
        timeout=15,
    )
    data = r.json()
    positions = (
        data.get("data", [])
        if isinstance(data, dict)
        else (data if isinstance(data, list) else [])
    )
    rows = []
    for p in positions:
        if not isinstance(p, dict):
            continue
        size = float(p.get("size", 0))
        avg = float(p.get("avgPrice", 0))
        amt = size * avg
        if amt < 10:
            continue
        title = (
            p.get("title")
            or (p.get("market") or {}).get("question", "")
            or ""
        )
        outcome = p.get("outcome", "")
        asset_id = p.get("asset") or p.get("tokenID")
        rows.append((amt, title, outcome, size, avg, asset_id))
    rows.sort(key=lambda x: -x[0])

    print("地址:", ADDR)
    print("活跃下注 + 当前市场隐含胜率（Polymarket 盘口买一/卖一/中间价）")
    print("说明：程序内「真实胜率」为外部博彩接口（DraftKings/Bet365），当前未接入，此处仅展示 Polymarket 市场价。")
    print("=" * 70)
    for i, (amt, title, outcome, size, avg, asset_id) in enumerate(rows[:80], 1):
        bid, ask = get_market_bid_ask(asset_id) if asset_id else (None, None)
        mid = (bid + ask) / 2.0 if (bid is not None and ask is not None) else None
        prob_str = "—"
        if mid is not None:
            prob_str = f"买一 {bid:.2%} / 卖一 {ask:.2%} / 中间价(当前隐含胜率) {mid:.2%}"
        elif bid is not None:
            prob_str = f"买一 {bid:.2%} (无卖盘)"
        elif ask is not None:
            prob_str = f"卖一 {ask:.2%} (无买盘)"
        print(f"{i:2}. [{outcome}] {title[:55]}")
        print(f"    份额: {size:,.0f} @ 成本 {avg:.2%} | 约 ${amt:,.2f}")
        print(f"    当前市场隐含胜率: {prob_str}")
        print()
    print(f"共 {len(rows)} 笔有效持仓")

if __name__ == "__main__":
    main()
