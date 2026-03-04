# -*- coding: utf-8 -*-
"""从 Polymarket Data API 拉取某地址的已关闭仓位，按 curPrice/realizedPnl 统计赢/输场次。"""
import sys
import requests

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 本脚本独立使用：按需修改为要统计的地址（与 ccc.py 监控目标无强绑定）
ADDR = "0xc2e7800b5af46e6093872b177b7a5e7f0563be51"


def main():
    all_positions = []
    offset = 0
    limit = 50
    while True:
        r = requests.get(
            "https://data-api.polymarket.com/closed-positions",
            params={"user": ADDR, "limit": limit, "offset": offset},
            timeout=15,
        )
        if r.status_code != 200:
            print("API 错误:", r.status_code)
            break
        data = r.json()
        if not isinstance(data, list) or len(data) == 0:
            break
        all_positions.extend(data)
        if len(data) < limit:
            break
        offset += limit

    wins = []
    losses = []
    for p in all_positions:
        cur = p.get("curPrice")
        pnl = p.get("realizedPnl")
        # curPrice 1 = 该边获胜，0 = 该边失败
        if cur is not None:
            if cur >= 0.5:
                wins.append(p)
            else:
                losses.append(p)
        elif pnl is not None:
            if pnl > 0:
                wins.append(p)
            else:
                losses.append(p)
        else:
            losses.append(p)

    print("地址:", ADDR)
    print("数据来源: Polymarket Data API closed-positions（已结算仓位），非链上原始数据。")
    print("=" * 60)
    print("赢（该边已结算为胜）:", len(wins), "场")
    print("输（该边已结算为负）:", len(losses), "场")
    print("已关闭仓位合计:", len(all_positions), "场")
    if wins:
        print("\n--- 赢的场次（前 10）---")
        for p in wins[:10]:
            title = (p.get("title") or "")[:50]
            outcome = p.get("outcome", "")
            pnl = p.get("realizedPnl")
            print(" ", title, "|", outcome, "| realizedPnl:", pnl)
    if losses:
        print("\n--- 输的场次（前 10）---")
        for p in losses[:10]:
            title = (p.get("title") or "")[:50]
            outcome = p.get("outcome", "")
            pnl = p.get("realizedPnl")
            print(" ", title, "|", outcome, "| realizedPnl:", pnl)


if __name__ == "__main__":
    main()
