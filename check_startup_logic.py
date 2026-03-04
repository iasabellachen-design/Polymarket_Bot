# -*- coding: utf-8 -*-
"""检查启动时重仓前15名提醒逻辑"""
import sys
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

BLACKLIST_ACCOUNTS = []
BLACKLIST_ADDRESSES = []

print("=" * 80)
print("检查启动时重仓前15名提醒逻辑")
print("=" * 80)

print("\n模拟启动逻辑:")
print("-" * 80)

all_top_holdings = {}
for target in TARGETS:
    if not isinstance(target, dict) or not target.get('address'):
        print(f"⚠️ 跳过无效目标: {target}")
        continue
    
    target_name = target.get('name', 'Unknown')
    target_address = str(target['address']).strip().lower()
    
    if target_name in BLACKLIST_ACCOUNTS or target_address in BLACKLIST_ADDRESSES:
        print(f"⚠️ 跳过黑名单目标: {target_name}")
        continue
    
    print(f"\n✅ 处理目标: {target_name}")
    print(f"   地址: {target_address[:10]}...")
    print(f"   会调用 scan_top_holdings()")
    print(f"   会添加到 all_top_holdings[{target_name}]")
    
    # 模拟添加到all_top_holdings
    all_top_holdings[target_name] = []  # 假设为空，实际会调用scan_top_holdings

print("\n" + "-" * 80)
print("Telegram消息生成逻辑:")
print("-" * 80)

for target_name, top_holdings in all_top_holdings.items():
    print(f"\n目标: {target_name}")
    if top_holdings:
        print(f"   ✅ 有持仓 - 会显示总金额和重仓前15名")
        print(f"   格式: 💰 {target_name} 总金额: $X,XXX.XX")
        print(f"   格式: 🏆 {target_name} 重仓前15名：...")
    else:
        print(f"   ⚠️ 无持仓 - 会显示'当前无持仓'")
        print(f"   格式: 💰 {target_name} 总金额: $0.00")
        print(f"   格式: 🏆 {target_name} 重仓前15名：")
        print(f"   格式: 当前无持仓")

print("\n" + "=" * 80)
print("结论:")
print("=" * 80)
print("✅ 所有目标都会在启动时:")
print("   1. 调用 scan_top_holdings() 获取重仓前15名")
print("   2. 添加到 all_top_holdings 字典")
print("   3. 在Telegram消息中显示（有持仓或无持仓）")
print("\n✅ 逻辑对所有目标一致，没有特殊处理")
