# -*- coding: utf-8 -*-
"""测试结算判断功能"""
import sys
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

print("=" * 80)
print("测试结算判断功能")
print("=" * 80)

# 测试1: 导入模块
print("\n1. 测试模块导入...")
try:
    from market_resolution import (
        check_activity_for_redeem,
        determine_win_loss
    )
    print("   ✅ market_resolution 模块导入成功")
except ImportError as e:
    print(f"   ❌ 导入失败: {e}")
    sys.exit(1)

# 测试2: REDEEM检测
print("\n2. 测试REDEEM检测...")
test_redeem_item = {
    'type': 'REDEEM',
    'outcomeIndex': 1,
    'usdcSize': 1000.0
}
has_redeem, outcome, amount = check_activity_for_redeem(test_redeem_item)
print(f"   输入: type=REDEEM, outcomeIndex=1, usdcSize=1000")
print(f"   结果: has_redeem={has_redeem}, outcome={outcome}, amount={amount}")
if has_redeem and outcome == "No" and amount == 1000.0:
    print("   ✅ REDEEM检测功能正常")
else:
    print("   ❌ REDEEM检测功能异常")

# 测试3: 输赢判断 - 赢的情况
print("\n3. 测试输赢判断 - 赢的情况...")
win_status, profit, emoji = determine_win_loss(
    bought_outcomes={'No'},
    resolved_outcome='No',
    total_invested=500.0,
    redeem_amount=1000.0
)
print(f"   输入: 买入No, 结算No, 投入500, 赎回1000")
print(f"   结果: {emoji} {win_status}, 盈利: ${profit:,.2f}")
if win_status == "赢" and profit == 500.0 and emoji == "🎉":
    print("   ✅ 输赢判断（赢）功能正常")
else:
    print("   ❌ 输赢判断（赢）功能异常")

# 测试4: 输赢判断 - 输的情况
print("\n4. 测试输赢判断 - 输的情况...")
win_status, profit, emoji = determine_win_loss(
    bought_outcomes={'Yes'},
    resolved_outcome='No',
    total_invested=500.0,
    redeem_amount=0.0
)
print(f"   输入: 买入Yes, 结算No, 投入500, 赎回0")
print(f"   结果: {emoji} {win_status}, 亏损: ${abs(profit):,.2f}")
if win_status == "输" and profit == -500.0 and emoji == "❌":
    print("   ✅ 输赢判断（输）功能正常")
else:
    print("   ❌ 输赢判断（输）功能异常")

# 测试5: 检查报告脚本是否使用新函数
print("\n5. 检查报告脚本...")
import breezescout_report
import featherleather_report

# 检查是否导入了函数
if hasattr(breezescout_report, 'check_activity_for_redeem'):
    print("   ✅ breezescout_report.py 已导入 check_activity_for_redeem")
else:
    print("   ❌ breezescout_report.py 未导入 check_activity_for_redeem")

if hasattr(breezescout_report, 'determine_win_loss'):
    print("   ✅ breezescout_report.py 已导入 determine_win_loss")
else:
    print("   ❌ breezescout_report.py 未导入 determine_win_loss")

if hasattr(featherleather_report, 'check_activity_for_redeem'):
    print("   ✅ featherleather_report.py 已导入 check_activity_for_redeem")
else:
    print("   ❌ featherleather_report.py 未导入 check_activity_for_redeem")

if hasattr(featherleather_report, 'determine_win_loss'):
    print("   ✅ featherleather_report.py 已导入 determine_win_loss")
else:
    print("   ❌ featherleather_report.py 未导入 determine_win_loss")

print("\n" + "=" * 80)
print("测试完成")
print("=" * 80)
