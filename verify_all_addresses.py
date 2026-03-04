# -*- coding: utf-8 -*-
"""验证所有监控目标的地址：拉取 activity/positions，并与 Polymarket 搜索 API 返回的 profile 地址对比"""
import sys
import requests
from datetime import datetime

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 与 ccc.py 完全一致
TARGETS = [
    {"name": "DrPufferfish", "address": "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"},
    {"name": "FeatherLeather", "address": "0xd25c72ac0928385610611c8148803dc717334d20"},
    {"name": "BreezeScout", "address": "0xf208326de73e12994c0cd2b641dddc74a319fa74"},
    {"name": "WOMENBESHOPPING", "address": "0x13414a77a4be48988851c73dfd824d0168e70853"},
    {"name": "gmpm", "address": "0x14964aefa2cd7caff7878b3820a690a03c5aa429"},
]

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

def fetch_positions(addr):
    addr = str(addr or "").strip().lower()
    if not addr:
        return [], None
    url = f"https://data-api.polymarket.com/positions?user={addr}&limit=500"
    try:
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            return [], r.status_code
        data = r.json()
        if isinstance(data, list):
            return data, None
        if isinstance(data, dict):
            inner = data.get("data")
            if isinstance(inner, list):
                return inner, None
        return [], None
    except Exception as e:
        return [], str(e)

def search_profile(query):
    """Gamma 搜索 API：按名称/用户名查 profile，返回 proxyWallet"""
    try:
        url = "https://gamma-api.polymarket.com/public-search"
        r = requests.get(url, params={"query": query}, timeout=10)
        if r.status_code != 200:
            return None
        data = r.json()
        profiles = data.get("profiles") if isinstance(data, dict) else []
        if not profiles:
            return None
        # 取第一个匹配的 profile，返回 proxyWallet（小写便于比较）
        p = profiles[0]
        pw = (p.get("proxyWallet") or p.get("proxy_wallet") or "").strip().lower()
        name = p.get("name") or p.get("pseudonym") or ""
        return {"proxyWallet": pw, "name": name} if pw else None
    except Exception:
        return None

def main():
    print("=" * 80)
    print("监控地址验证：Activity API + Positions API + 搜索 API 对比")
    print("=" * 80)
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    for t in TARGETS:
        name = t.get("name", "Unknown")
        addr = t.get("address", "").strip().lower()
        print("-" * 80)
        print(f"ID: {name}")
        print(f"配置地址: {addr}")

        # 1) Activity
        activities, err = fetch_activity(addr)
        n_act = len(activities) if isinstance(activities, list) else 0
        if err is not None:
            print(f"  Activity API: 错误 {err}")
        else:
            print(f"  Activity API: 拉取到 {n_act} 条活动")
            if activities and isinstance(activities[0], dict):
                first = activities[0]
                pw = (first.get("proxyWallet") or "").strip().lower()
                if pw:
                    match = "✅ 一致" if pw == addr else f"❌ 不一致（返回 proxyWallet: {pw[:18]}...）"
                    print(f"  首条活动 proxyWallet 与配置: {match}")

        # 2) Positions
        positions, err = fetch_positions(addr)
        n_pos = len(positions) if isinstance(positions, list) else 0
        if err is not None:
            print(f"  Positions API: 错误 {err}")
        else:
            print(f"  Positions API: 拉取到 {n_pos} 条持仓")

        # 3) 搜索 API 用「用户名」查到的官方 proxyWallet（仅作参考；搜不到不代表地址错）
        search_queries = [name]
        if name == "WOMENBESHOPPING":
            search_queries = ["WOMENBESHOPPING", "womenbeshopping", "WomenBeShopping", "WOMENBE SHOPPING"]
        prof = None
        tried_query = name
        for q in search_queries:
            tried_query = q
            prof = search_profile(q)
            if prof:
                break
        if prof:
            api_wallet = (prof.get("proxyWallet") or "").strip().lower()
            api_name = prof.get("name") or ""
            print(f"  搜索 API (query={tried_query}): 找到 profile, proxyWallet={api_wallet[:18]}..., name={api_name}")
            if api_wallet and api_wallet != addr:
                print(f"  ⚠️ 配置地址与搜索得到的 proxyWallet 不一致！建议将配置改为: {api_wallet}")
        else:
            print(f"  搜索 API (query={tried_query}): 未找到 profile")
            if n_act > 0 or n_pos > 0:
                print(f"  ℹ️ 若上方 Activity/Positions 有数据，说明当前配置地址有效；搜索可能未收录该用户名。")

        print()
    print("=" * 80)

if __name__ == "__main__":
    main()
