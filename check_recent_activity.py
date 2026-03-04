# 检查过去 5 分钟内 5 个监控地址是否有交易
import requests
import time
from datetime import datetime

TARGETS = [
    ("DrPufferfish", "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"),
    ("FeatherLeather", "0xd25c72ac0928385610611c8148803dc717334d20"),
    ("BreezeScout", "0xf208326de73e12994c0cd2b641dddc74a319fa74"),
    ("WOMENBESHOPPING", "0x13414a77a4be48988851c73dfd824d0168e70853"),
    ("gmpm", "0x14964aefa2cd7caff7878b3820a690a03c5aa429"),
]

now = time.time()
cutoff = now - 300  # 5 minutes
print("Check: any trades in last 5 min (cutoff ts = %d)\n" % cutoff)

for name, addr in TARGETS:
    try:
        url = "https://data-api.polymarket.com/activity?user=%s&limit=50" % addr.lower()
        r = requests.get(url, timeout=10)
        data = r.json() if r.status_code == 200 else None
        items = data if isinstance(data, list) else (data.get("data") if isinstance(data, dict) else []) or []
        recent = []
        for i in items or []:
            if not isinstance(i, dict):
                continue
            ts = i.get("timestamp") or i.get("createdAt") or 0
            try:
                t = float(ts)
                if t >= cutoff:
                    typ = i.get("type", "")
                    side = i.get("side", "")
                    title = (i.get("title") or "")[:50]
                    if isinstance(i.get("market"), dict):
                        title = (i.get("market").get("question") or title)[:50]
                    usd = i.get("usdcSize") or i.get("value") or i.get("amount")
                    if usd is None and i.get("size") and i.get("price"):
                        usd = float(i.get("size", 0)) * float(i.get("price", 0))
                    recent.append((t, typ, side, title, usd))
            except (TypeError, ValueError):
                pass
        recent.sort(key=lambda x: -x[0])
        print("%s: total activities %d | in last 5 min: %d" % (name, len(items), len(recent)))
        for t, typ, side, title, usd in recent[:5]:
            dt = datetime.utcfromtimestamp(t).strftime("%H:%M:%S") if t else "?"
            print("   %s  %s %s  %s  %s" % (dt, typ, side, str(usd)[:12], title[:45]))
        if not recent:
            print("   (none)")
        print()
    except Exception as e:
        print("%s: request error %s\n" % (name, e))
