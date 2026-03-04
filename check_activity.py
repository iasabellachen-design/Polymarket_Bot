# -*- coding: utf-8 -*-
"""检查五个监控目标的活动记录（与 ccc.py TARGETS 一致）"""
import sys
import requests
from datetime import datetime

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

TARGETS = [
    {"name": "DrPufferfish", "address": "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"},
    {"name": "FeatherLeather", "address": "0xd25c72ac0928385610611c8148803dc717334d20"},
    {"name": "BreezeScout", "address": "0xf208326de73e12994c0cd2b641dddc74a319fa74"},
    {"name": "WOMENBESHOPPING", "address": "0x13414a77a4be48988851c73dfd824d0168e70853"},
    {"name": "gmpm", "address": "0x14964aefa2cd7caff7878b3820a690a03c5aa429"},
]

def fetch_activity(target_address, limit=100):
    """获取活动记录"""
    target_address = str(target_address or "").strip().lower()
    if not target_address:
        return []
    url = f"https://data-api.polymarket.com/activity?user={target_address}&limit={limit}"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            print(f"   ⚠️ API返回状态码: {resp.status_code}")
            return []
        data = resp.json()
        if data is None:
            return []
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            inner = data.get("data")
            if isinstance(inner, list):
                return inner
        return []
    except Exception as e:
        print(f"   ❌ 获取活动失败: {e}")
        return []

def format_timestamp(ts):
    """格式化时间戳"""
    if not ts:
        return "未知"
    try:
        if isinstance(ts, (int, float)):
            dt = datetime.fromtimestamp(ts, tz=None)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        elif isinstance(ts, str):
            if 'T' in ts:
                dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                return dt.strftime("%Y-%m-%d %H:%M:%S")
        return str(ts)[:19]
    except Exception:
        return str(ts)[:19] if ts else "未知"

print("=" * 80)
print("检查五个监控目标的活动记录")
print("=" * 80)
print(f"\n检查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

for target in TARGETS:
    name = target.get('name', 'Unknown')
    address = target.get('address', '')
    
    print("-" * 80)
    print(f"目标: {name}")
    print(f"地址: {address}")
    print("-" * 80)
    
    # 获取活动记录
    print("正在获取活动记录...")
    activities = fetch_activity(address, limit=10)
    
    if not activities:
        print("   ⚠️ 未获取到任何活动记录")
        print("   可能原因:")
        print("   1. API服务异常")
        print("   2. 地址错误")
        print("   3. 该地址确实没有活动")
        print()
        continue
    
    print(f"   ✅ 获取到 {len(activities)} 条活动记录\n")
    
    # 显示最近的活动
    print("最近活动记录（前5条）:")
    for i, item in enumerate(activities[:5], 1):
        if not isinstance(item, dict):
            continue
        
        activity_type = item.get('type', 'UNKNOWN')
        title = item.get('title', 'Unknown')
        timestamp = item.get('timestamp') or item.get('createdAt', '')
        amount = item.get('usdcSize', 0) or item.get('size', 0)
        side = item.get('side', '')
        outcome = item.get('outcome', '')
        
        time_str = format_timestamp(timestamp)
        
        print(f"\n  {i}. [{time_str}]")
        print(f"     类型: {activity_type}")
        print(f"     标题: {title[:60]}")
        if side:
            print(f"     方向: {side} {outcome}")
        if amount:
            print(f"     金额: ${float(amount):,.2f}")
    
    # 检查最新活动时间
    if activities:
        latest = activities[0]
        latest_time = latest.get('timestamp') or latest.get('createdAt', '')
        latest_time_str = format_timestamp(latest_time)
        print(f"\n  最新活动时间: {latest_time_str}")
        
        # 计算时间差
        try:
            if isinstance(latest_time, (int, float)):
                latest_dt = datetime.fromtimestamp(latest_time)
                now = datetime.now()
                diff = now - latest_dt
                hours = diff.total_seconds() / 3600
                days = diff.days
                
                if days > 0:
                    print(f"  距离现在: {days} 天 {int(hours % 24)} 小时")
                else:
                    print(f"  距离现在: {int(hours)} 小时 {int((diff.total_seconds() % 3600) / 60)} 分钟")
        except Exception as e:
            print(f"  时间计算失败: {e}")
    
    print()

print("=" * 80)
print("检查完成")
print("=" * 80)
