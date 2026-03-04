# -*- coding: utf-8 -*-
"""诊断 ccc.py 为什么没有消息"""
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

ALERT_THRESHOLD = 1000
MIN_AMOUNT_PROCESS = 1

def fetch_activity(target_address, limit=20):
    """获取活动记录"""
    target_address = str(target_address or "").strip().lower()
    if not target_address:
        return []
    url = f"https://data-api.polymarket.com/activity?user={target_address}&limit={limit}"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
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
        return str(ts)[:19]
    except Exception:
        return str(ts)[:19] if ts else "未知"

print("=" * 80)
print("诊断 ccc.py 为什么没有消息")
print("=" * 80)
print(f"\n检查时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
print(f"报警阈值: ${ALERT_THRESHOLD:,.2f}")
print(f"最小处理金额: ${MIN_AMOUNT_PROCESS:,.2f}\n")

for target in TARGETS:
    name = target.get('name', 'Unknown')
    address = target.get('address', '')
    
    print("-" * 80)
    print(f"目标: {name}")
    print("-" * 80)
    
    activities = fetch_activity(address, limit=20)
    
    if not activities:
        print("   ⚠️ 未获取到任何活动记录\n")
        continue
    
    print(f"   获取到 {len(activities)} 条活动记录\n")
    
    # 分析活动记录
    trade_count = 0
    redeem_count = 0
    alert_count = 0
    skipped_count = 0
    
    print("   活动分析:")
    for i, item in enumerate(activities[:10], 1):
        if not isinstance(item, dict):
            continue
        
        activity_type = str(item.get('type', '')).upper()
        amount = float(item.get('usdcSize', 0) or 0)
        if amount == 0:
            amount = float(item.get('size', 0) or 0) * float(item.get('price', 0) or 0)
        
        timestamp = item.get('timestamp') or item.get('createdAt', '')
        time_str = format_timestamp(timestamp)
        title = item.get('title', 'Unknown')[:50]
        side = item.get('side', '')
        
        # 检查是否会被跳过
        will_skip = False
        skip_reason = ""
        
        if activity_type == "REDEEM":
            redeem_count += 1
            will_skip = True
            skip_reason = "REDEEM类型（已跳过）"
        elif amount < MIN_AMOUNT_PROCESS:
            skipped_count += 1
            will_skip = True
            skip_reason = f"金额太小（${amount:,.2f} < ${MIN_AMOUNT_PROCESS}）"
        else:
            trade_count += 1
            if amount >= ALERT_THRESHOLD:
                alert_count += 1
        
        status = "❌ 跳过" if will_skip else ("🔔 会报警" if amount >= ALERT_THRESHOLD else "📋 不报警")
        
        print(f"   {i}. [{time_str}] {status}")
        print(f"      类型: {activity_type} | 金额: ${amount:,.2f} | {title}")
        if skip_reason:
            print(f"      原因: {skip_reason}")
        if side:
            print(f"      方向: {side}")
        print()
    
    print(f"   统计:")
    print(f"   - 交易记录: {trade_count} 条")
    print(f"   - REDEEM记录: {redeem_count} 条（会被跳过）")
    print(f"   - 金额过小: {skipped_count} 条（会被跳过）")
    print(f"   - 会触发报警: {alert_count} 条（金额 >= ${ALERT_THRESHOLD:,.2f}）")
    print()

print("=" * 80)
print("诊断完成")
print("=" * 80)
print("\n可能的原因:")
print("1. 最新活动是REDEEM类型，会被ccc.py跳过")
print("2. 交易金额低于报警阈值（$1000）")
print("3. ccc.py可能没有运行")
print("4. 活动记录已经被处理过（在processed_ids中）")
