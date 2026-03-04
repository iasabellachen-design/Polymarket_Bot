# -*- coding: utf-8 -*-
"""Debug: dump raw positions to find Spread Suns (-5.5) structure"""
import json
import sys
import requests

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ADDR = "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"
r = requests.get(f"https://data-api.polymarket.com/positions?user={ADDR}&limit=500", timeout=15)
data = r.json()
positions = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])

def str_any(obj):
    if isinstance(obj, dict):
        return json.dumps(obj, ensure_ascii=False)[:200]
    return str(obj)[:200]

hits = []
for p in positions:
    if not isinstance(p, dict):
        continue
    title = p.get("title") or ""
    market = p.get("market") or {}
    mq = market.get("question", "") if isinstance(market, dict) else ""
    outcome = p.get("outcome", "")
    raw = title + " " + mq + " " + outcome + " " + str_any(market)
    raw_lower = raw.lower()
    if "warrior" in raw_lower or "suns" in raw_lower or "sun " in raw_lower or "spread" in raw_lower or "5.5" in raw:
        size = float(p.get("size", 0))
        avg = float(p.get("avgPrice", 0))
        amt = size * avg
        hits.append({
            "title": title,
            "question": mq,
            "outcome": outcome,
            "amount": amt,
            "size": size,
            "avgPrice": avg,
            "market_keys": list(market.keys()) if isinstance(market, dict) else [],
        })

print("Total positions:", len(positions))
print("Hits (warrior/sun/spread/5.5):", len(hits))
for i, h in enumerate(hits[:25]):
    print("\n---", i + 1)
    print("  title:", h["title"])
    print("  question:", h["question"])
    print("  outcome:", h["outcome"])
    print("  amount:", h["amount"], "size:", h["size"], "avgPrice:", h["avgPrice"])
    if h.get("market_keys"):
        print("  market_keys:", h["market_keys"])
