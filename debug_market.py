# -*- coding: utf-8 -*-
"""调试市场查询 - 检查实际获取到的市场ID"""
import sys
import requests
import json
from datetime import datetime, timezone

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ADDR = "0xf208326de73e12994c0cd2b641dddc74a319fa74"

def fetch_activities():
    """获取活动记录"""
    activities = []
    for page in range(2):
        offset = page * 100
        url = f"https://data-api.polymarket.com/activity?user={ADDR}&limit=100&offset={offset}"
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, list):
                    activities.extend(data)
                elif isinstance(data, dict) and "data" in data:
                    activities.extend(data.get("data", []))
        except Exception as e:
            print(f"Error: {e}")
            break
    return activities

def main():
    print("获取活动记录...")
    activities = fetch_activities()
    print(f"获取到 {len(activities)} 条记录\n")
    
    # 收集所有市场信息
    markets_seen = {}
    
    for item in activities[:10]:  # 只看前10条
        if not isinstance(item, dict):
            continue
        
        print("\n" + "="*80)
        print("活动记录字段:")
        print(json.dumps(item, indent=2, ensure_ascii=False, default=str)[:1500])
        
        title = item.get('title') or ''
        slug = item.get('slug') or ''
        condition_id = item.get('conditionId') or ''
        activity_type = item.get('type') or ''
        
        print(f"\nTitle: {title}")
        print(f"Type: {activity_type}")
        print(f"Slug: {slug}")
        print(f"Condition ID: {condition_id}")
        
        # 如果类型是 REDEEM，说明市场已结算
        if activity_type == "REDEEM":
            print("⚠️ 发现 REDEEM 类型，说明市场已结算！")
        
        if slug and slug not in markets_seen:
            markets_seen[slug] = {
                'title': title,
                'slug': slug,
                'condition_id': condition_id,
                'has_redeem': activity_type == "REDEEM"
            }
        
        if len(markets_seen) >= 2:
            break
    
    # 查询每个市场的详细信息
    for key, info in markets_seen.items():
        print("\n" + "="*80)
        print(f"市场标题: {info['title']}")
        print(f"Market Slug: {info['slug']}")
        print(f"Condition ID: {info['condition_id']}")
        print(f"Has REDEEM: {info['has_redeem']}")
        
        # 尝试通过slug查询
        if info['slug']:
            try:
                # 方法1: 通过slug查询列表
                url = f"https://data-api.polymarket.com/markets?slug={info['slug']}"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    detailed = None
                    if isinstance(data, list) and len(data) > 0:
                        detailed = data[0]
                    elif isinstance(data, dict) and "data" in data:
                        data_list = data.get("data", [])
                        if len(data_list) > 0:
                            detailed = data_list[0]
                    
                    if detailed:
                        # 检查结算相关字段
                        print("\n结算状态检查:")
                        print(f"  resolved: {detailed.get('resolved')}")
                        print(f"  active: {detailed.get('active')}")
                        print(f"  resolvedOutcome: {detailed.get('resolvedOutcome')}")
                        
                        condition = detailed.get('condition')
                        if condition:
                            if isinstance(condition, dict):
                                print(f"  condition.resolvedOutcome: {condition.get('resolvedOutcome')}")
                                print(f"  condition.resolved: {condition.get('resolved')}")
                            else:
                                print(f"  condition (type: {type(condition)}): {condition}")
                        
                        outcomes = detailed.get('outcomes', [])
                        if outcomes:
                            print(f"  outcomes:")
                            for outcome in outcomes:
                                if isinstance(outcome, dict):
                                    print(f"    - {outcome.get('outcome')}: winner={outcome.get('winner')}, isWinner={outcome.get('isWinner')}")
                        
                        # 打印完整的 condition 字段（如果存在）
                        if condition and isinstance(condition, dict):
                            print(f"\n完整 condition 字段:")
                            print(json.dumps(condition, indent=2, ensure_ascii=False, default=str))
            except Exception as e:
                print(f"查询失败: {e}")
        
        print("\n")

if __name__ == "__main__":
    main()
