# -*- coding: utf-8 -*-
"""测试市场结算状态查询"""
import sys
import requests
import json
from datetime import datetime, timezone

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 这两个市场的标题
markets_to_check = [
    "Will Athletic Club win on 2026-02-01?",
    "Will AS Monaco FC win on 2026-01-31?"
]

def search_market_by_title(title):
    """通过标题搜索市场"""
    url = f"https://data-api.polymarket.com/markets?question={title}"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                return data[0]
            elif isinstance(data, dict) and "data" in data:
                data_list = data.get("data", [])
                if len(data_list) > 0:
                    return data_list[0]
    except Exception as e:
        print(f"查询失败: {e}")
    return None

def check_market_details(market_info):
    """详细检查市场信息"""
    if not market_info:
        return
    
    print("\n" + "="*80)
    print("市场详细信息:")
    print("="*80)
    print(json.dumps(market_info, indent=2, ensure_ascii=False, default=str))
    
    # 检查关键字段
    print("\n关键字段检查:")
    print(f"  resolved: {market_info.get('resolved')}")
    print(f"  active: {market_info.get('active')}")
    print(f"  endDate: {market_info.get('endDate')}")
    print(f"  resolvedOutcome: {market_info.get('resolvedOutcome')}")
    
    # 检查 condition 字段
    condition = market_info.get('condition')
    if condition:
        print(f"\ncondition 字段:")
        if isinstance(condition, dict):
            print(f"  resolvedOutcome: {condition.get('resolvedOutcome')}")
            print(f"  resolved: {condition.get('resolved')}")
        else:
            print(f"  {condition}")
    
    # 检查 outcomes
    outcomes = market_info.get('outcomes', [])
    if outcomes:
        print(f"\noutcomes 字段:")
        for i, outcome in enumerate(outcomes):
            if isinstance(outcome, dict):
                print(f"  [{i}] outcome: {outcome.get('outcome')}, winner: {outcome.get('winner')}, isWinner: {outcome.get('isWinner')}")
            else:
                print(f"  [{i}] {outcome}")

def main():
    print("正在查询市场结算状态...")
    
    for title in markets_to_check:
        print(f"\n{'='*80}")
        print(f"查询市场: {title}")
        print(f"{'='*80}")
        
        market_info = search_market_by_title(title)
        if market_info:
            check_market_details(market_info)
            
            # 尝试通过 market_id 或 slug 再次查询
            market_id = market_info.get('id')
            market_slug = market_info.get('slug')
            
            if market_id:
                print(f"\n通过 market_id ({market_id}) 查询:")
                try:
                    url = f"https://data-api.polymarket.com/markets/{market_id}"
                    resp = requests.get(url, timeout=10)
                    if resp.status_code == 200:
                        detailed_info = resp.json()
                        check_market_details(detailed_info)
                except Exception as e:
                    print(f"查询失败: {e}")
        else:
            print("未找到市场信息")

if __name__ == "__main__":
    main()
