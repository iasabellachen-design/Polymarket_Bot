# -*- coding: utf-8 -*-
"""
市场结算判断统一模块
用于所有监控脚本和报告脚本的统一结算判断逻辑
"""
import requests
from datetime import datetime, timezone


def get_market_info(market_slug_or_id, market_id=None):
    """
    获取市场信息（包括结算状态）
    
    Args:
        market_slug_or_id: 市场slug或ID
        market_id: 市场ID（优先使用）
    
    Returns:
        dict: 市场信息，如果查询失败返回None
    """
    if not market_slug_or_id and not market_id:
        return None
    
    # 优先使用market_id查询（更准确）
    if market_id:
        try:
            url = f"https://data-api.polymarket.com/markets/{market_id}"
            resp = requests.get(url, timeout=8)
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    
    # 其次使用slug查询
    if market_slug_or_id:
        try:
            # 方法1: 通过slug查询列表
            url = f"https://data-api.polymarket.com/markets?slug={market_slug_or_id}"
            resp = requests.get(url, timeout=8)
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
                elif isinstance(data, dict) and "data" in data:
                    data_list = data.get("data", [])
                    if len(data_list) > 0:
                        return data_list[0]
            
            # 方法2: 直接通过slug作为ID查询
            url = f"https://data-api.polymarket.com/markets/{market_slug_or_id}"
            resp = requests.get(url, timeout=8)
            if resp.status_code == 200:
                return resp.json()
        except Exception:
            pass
    
    return None


def check_market_resolution(market_info):
    """
    检查市场是否已结算并返回结算结果
    
    Args:
        market_info: 市场信息字典
    
    Returns:
        tuple: (is_resolved: bool, resolved_outcome: str or None)
    """
    if not market_info or not isinstance(market_info, dict):
        return False, None
    
    # 方法1: 检查resolved字段
    is_resolved = market_info.get("resolved", False)
    
    # 方法2: 检查active字段（如果active=False，可能已结算）
    if not is_resolved:
        is_active = market_info.get("active", True)
        if not is_active:
            is_resolved = True
    
    # 方法3: 检查endDate是否已过
    if not is_resolved:
        end_date_str = market_info.get("endDate") or market_info.get("end_date")
        if end_date_str:
            try:
                if 'T' in str(end_date_str):
                    end_dt = datetime.fromisoformat(str(end_date_str).replace('Z', '+00:00'))
                else:
                    end_dt = datetime.fromtimestamp(int(end_date_str), tz=timezone.utc)
                if end_dt < datetime.now(timezone.utc):
                    is_resolved = True
            except Exception:
                pass
    
    # 获取结算结果
    resolved_outcome = None
    if is_resolved:
        # 方法1: 从outcomes中查找winner=True的
        outcomes = market_info.get("outcomes", [])
        if isinstance(outcomes, list):
            for outcome in outcomes:
                if isinstance(outcome, dict):
                    if outcome.get("winner", False) or outcome.get("isWinner", False):
                        resolved_outcome = outcome.get("outcome") or outcome.get("name")
                        break
        
        # 方法2: 检查resolvedOutcome字段
        if not resolved_outcome:
            resolved_outcome = market_info.get("resolvedOutcome") or market_info.get("resolved_outcome")
        
        # 方法3: 检查condition字段
        if not resolved_outcome:
            condition = market_info.get("condition")
            if isinstance(condition, dict):
                resolved_outcome = condition.get("resolvedOutcome")
        
        # 方法4: 检查conditionId（如果condition是字符串ID）
        if not resolved_outcome:
            condition_id = market_info.get("conditionId")
            if condition_id:
                # 尝试通过 conditionId 查询 condition 信息
                try:
                    # 使用 CLOB API 查询 condition
                    url = f"https://clob.polymarket.com/conditions/{condition_id}"
                    resp = requests.get(url, timeout=8)
                    if resp.status_code == 200:
                        condition_data = resp.json()
                        if isinstance(condition_data, dict):
                            resolved_outcome = condition_data.get("resolvedOutcome")
                except Exception:
                    pass
    
    return is_resolved, resolved_outcome


def check_activity_for_redeem(activity_item):
    """
    检查活动记录中是否有REDEEM类型（表示已结算）
    
    Args:
        activity_item: 活动记录字典
    
    Returns:
        tuple: (has_redeem: bool, resolved_outcome: str or None, redeem_amount: float)
    """
    if not isinstance(activity_item, dict):
        return False, None, 0.0
    
    activity_type = str(activity_item.get('type', '')).upper()
    if activity_type == "REDEEM":
        # 从 REDEEM 记录中可以推断出结算结果
        outcome_index = activity_item.get('outcomeIndex', -1)
        resolved_outcome = None
        if outcome_index == 0:
            resolved_outcome = "Yes"
        elif outcome_index == 1:
            resolved_outcome = "No"
        
        amount = float(activity_item.get('usdcSize', 0) or 0)
        if amount == 0:
            amount = float(activity_item.get('size', 0) or 0)
        
        return True, resolved_outcome, amount
    
    return False, None, 0.0


def determine_win_loss(bought_outcomes, resolved_outcome, total_invested, redeem_amount=0.0):
    """
    判断输赢结果
    
    Args:
        bought_outcomes: 买入的方向集合（如 {"Yes", "No"}）
        resolved_outcome: 结算结果（如 "Yes", "No"）
        total_invested: 总投入金额
        redeem_amount: 赎回金额（如果有REDEEM记录）
    
    Returns:
        tuple: (win_status: str, profit_loss: float, status_emoji: str)
            win_status: "赢", "输", "未知"
            profit_loss: 盈利/亏损金额（正数为盈利，负数为亏损）
            status_emoji: 状态表情符号
    """
    if not resolved_outcome:
        return "未知", 0.0, "❓"
    
    resolved_lower = str(resolved_outcome).lower()
    
    # 检查买入方向是否匹配结算结果
    is_win = False
    for bought_outcome in bought_outcomes:
        bought_lower = str(bought_outcome).lower()
        
        # 判断逻辑：
        # 1. 如果买入方向包含"Yes"且结算结果是"Yes"或"Win"，则为赢
        # 2. 如果买入方向包含"No"且结算结果是"No"或"Lose"，则为赢
        # 3. 否则检查是否完全匹配
        
        if "yes" in bought_lower or "买入" in bought_lower:
            if "yes" in resolved_lower or "win" in resolved_lower or "true" in resolved_lower:
                is_win = True
                break
        elif "no" in bought_lower or "卖出" in bought_lower:
            if "no" in resolved_lower or "lose" in resolved_lower or "false" in resolved_lower:
                is_win = True
                break
        else:
            # 模糊匹配
            if resolved_lower in bought_lower or bought_lower in resolved_lower:
                is_win = True
                break
    
    if is_win:
        # 赢：如果有赎回金额，使用赎回金额；否则估算为总投入的1倍（假设1:1结算）
        if redeem_amount > 0:
            profit_loss = redeem_amount - total_invested
        else:
            # 估算：假设1:1结算，盈利 = 总投入
            profit_loss = total_invested
        return "赢", profit_loss, "🎉"
    else:
        # 输：亏损 = 总投入
        profit_loss = -total_invested
        return "输", profit_loss, "❌"
