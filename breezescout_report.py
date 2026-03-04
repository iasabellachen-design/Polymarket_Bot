# -*- coding: utf-8 -*-
"""BreezeScout 交易记录完整报告"""
import sys
import requests
import time
from datetime import datetime, timezone
from collections import defaultdict
import re
# 导入统一的结算判断模块
try:
    from market_resolution import (
        get_market_info,
        check_market_resolution,
        check_activity_for_redeem,
        determine_win_loss
    )
except ImportError:
    # 如果导入失败，使用本地定义的函数（向后兼容）
    def get_market_info(market_slug_or_id, market_id=None):
        """获取市场信息（包括结算状态）- 改进版"""
        if not market_slug_or_id and not market_id:
            return None
        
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
        
        if market_slug_or_id:
            try:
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
                
                url = f"https://data-api.polymarket.com/markets/{market_slug_or_id}"
                resp = requests.get(url, timeout=8)
                if resp.status_code == 200:
                    return resp.json()
            except Exception:
                pass
        
        return None
    
    def check_market_resolution(market_info):
        """检查市场是否已结算并返回结算结果"""
        if not market_info or not isinstance(market_info, dict):
            return False, None
        
        is_resolved = market_info.get("resolved", False)
        
        if not is_resolved:
            is_active = market_info.get("active", True)
            if not is_active:
                is_resolved = True
        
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
        
        resolved_outcome = None
        if is_resolved:
            outcomes = market_info.get("outcomes", [])
            if isinstance(outcomes, list):
                for outcome in outcomes:
                    if isinstance(outcome, dict):
                        if outcome.get("winner", False) or outcome.get("isWinner", False):
                            resolved_outcome = outcome.get("outcome") or outcome.get("name")
                            break
            
            if not resolved_outcome:
                resolved_outcome = market_info.get("resolvedOutcome") or market_info.get("resolved_outcome")
            
            if not resolved_outcome:
                condition = market_info.get("condition")
                if isinstance(condition, dict):
                    resolved_outcome = condition.get("resolvedOutcome")
        
        return is_resolved, resolved_outcome
    
    def check_activity_for_redeem(activity_item):
        """检查活动记录中是否有REDEEM类型"""
        if not isinstance(activity_item, dict):
            return False, None, 0.0
        
        activity_type = str(activity_item.get('type', '')).upper()
        if activity_type == "REDEEM":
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
        """判断输赢结果"""
        if not resolved_outcome:
            return "未知", 0.0, "❓"
        
        resolved_lower = str(resolved_outcome).lower()
        is_win = False
        
        for bought_outcome in bought_outcomes:
            bought_lower = str(bought_outcome).lower()
            
            if "yes" in bought_lower or "买入" in bought_lower:
                if "yes" in resolved_lower or "win" in resolved_lower or "true" in resolved_lower:
                    is_win = True
                    break
            elif "no" in bought_lower or "卖出" in bought_lower:
                if "no" in resolved_lower or "lose" in resolved_lower or "false" in resolved_lower:
                    is_win = True
                    break
            else:
                if resolved_lower in bought_lower or bought_lower in resolved_lower:
                    is_win = True
                    break
        
        if is_win:
            if redeem_amount > 0:
                profit_loss = redeem_amount - total_invested
            else:
                profit_loss = total_invested
            return "赢", profit_loss, "🎉"
        else:
            profit_loss = -total_invested
            return "输", profit_loss, "❌"

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ADDR = "0xf208326de73e12994c0cd2b641dddc74a319fa74"
NAME = "BreezeScout"

TRANSLATE_DICT = {
    "Presidential Election": "总统大选",
    "Super Bowl": "超级碗",
    "Championship": "锦标赛",
    "Conference": "联盟",
    "Trump": "特朗普",
    "Harris": "哈里斯",
    "Biden": "拜登",
    "Republican": "共和党",
    "Democrat": "民主党",
    "Chiefs": "酋长",
    "Eagles": "老鹰",
    "Lions": "雄狮",
    "Ravens": "乌鸦",
    "Seahawks": "海鹰",
    "Patriots": "爱国者",
    "Commanders": "指挥官",
    "Packers": "包装工",
    "Bills": "比尔",
    "Texans": "得州人",
    "Buccaneers": "海盗",
    "Steelers": "钢人",
    "49ers": "49人",
    "Cowboys": "牛仔",
    "Dolphins": "海豚",
    "Bengals": "孟加拉虎",
    "Browns": "布朗",
    "Jets": "喷气机",
    "Vikings": "维京人",
    "Rams": "公羊",
    "Celtics": "凯尔特人",
    "Lakers": "湖人",
    "Warriors": "勇士",
    "Suns": "太阳",
    "Nuggets": "掘金",
    "Bucks": "雄鹿",
    "Thunder": "雷霆",
    "Mavericks": "独行侠(小牛)",
    "Knicks": "尼克斯",
    "Cavaliers": "骑士",
    "Timberwolves": "森林狼",
    "Pacers": "步行者",
    "Magic": "魔术",
    "Clippers": "快船",
    "Heat": "热火",
    "Sixers": "76人",
    "76ers": "76人",
    "Rockets": "火箭",
    "Spurs": "马刺",
    "Grizzlies": "灰熊",
    "Pelicans": "鹈鹕",
    "Hornets": "黄蜂",
    "Hawks": "老鹰",
    "Pistons": "活塞",
    "Raptors": "猛龙",
    "Bulls": "公牛",
    "Nets": "篮网",
    "Wizards": "奇才",
    "Blazers": "开拓者",
    "Jazz": "爵士",
    "Real Madrid": "皇马",
    "Man City": "曼城",
    "Arsenal": "阿森纳",
    "Bayern": "拜仁",
    "Inter": "国米",
    "PSG": "大巴黎",
    "Liverpool": "利物浦",
    "Barcelona": "巴萨",
    "Champions League": "欧冠",
    "Premier League": "英超",
    "Wins": "胜",
    "Winner": "冠军",
    "to win": "获胜",
    "President": "总统",
    "Election": "大选",
    "Bitcoin": "比特币",
    "Price": "价格",
    "NFC": "国联",
    "AFC": "美联",
    "Playoffs": "季后赛",
    "Finals": "总决赛",
    "Division": "分区",
    "Super Bowl LIX": "第59届超级碗",
    "Moneyline": "独赢",
    "Handicap": "让分",
    "Points Spread": "让分盘",
    "Total Points": "总分",
    "Spread": "让分盘",
    "Total": "总分盘",
    "Over": "大球",
    "Under": "小球",
    "Points": "分值",
    "Quarter": "单节",
    "Half": "半场",
    "Regular Season": "常规赛",
    "Touchdown": "达阵",
    "Field Goal": "射门",
    "First Goal": "首粒进球",
    "Both Teams to Score": "双方均有进球",
    "Yes": "买入(Yes)",
    "No": "卖出(No)",
}

_TRANSLATE_KEYS_SORTED = sorted(TRANSLATE_DICT.keys(), key=len, reverse=True)

def translate_text(text):
    if not text:
        return text
    result = str(text)
    result = result.replace(":", " ").replace("：", " ")
    for key in _TRANSLATE_KEYS_SORTED:
        if key in result:
            result = result.replace(key, TRANSLATE_DICT[key])
    return result

def is_spread(title):
    """判断是否为让分盘"""
    if not title:
        return False
    t = str(title).upper()
    if "SPREAD" in t or "HANDICAP" in t or "让分" in str(title) or "受让" in str(title):
        return True
    if re.search(r"[+-]\s*\d+\.?\d*", str(title)):
        return True
    return False

def fetch_all_activity(target_address, max_pages=10):
    """获取所有活动记录（分页）"""
    all_activities = []
    target_address = str(target_address or "").strip().lower()
    if not target_address:
        return []
    
    for page in range(max_pages):
        offset = page * 100
        url = f"https://data-api.polymarket.com/activity?user={target_address}&limit=100&offset={offset}"
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code != 200:
                break
            data = resp.json()
            if data is None:
                break
            if isinstance(data, list):
                page_data = data
            elif isinstance(data, dict):
                page_data = data.get("data", [])
            else:
                break
            
            if not isinstance(page_data, list) or len(page_data) == 0:
                break
            
            all_activities.extend(page_data)
            if len(page_data) < 100:
                break
        except Exception as e:
            print(f"⚠️ 获取第 {page+1} 页活动失败: {e}")
            break
    
    return all_activities

def fetch_positions(target_address):
    """获取持仓记录"""
    target_address = str(target_address or "").strip().lower()
    if not target_address:
        return []
    url = f"https://data-api.polymarket.com/positions?user={target_address}&limit=500"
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
            return data.get("data", [])
        return []
    except Exception as e:
        print(f"⚠️ 获取持仓失败: {e}")
        return []

# get_market_info 和 check_market_resolution 函数已移至 market_resolution.py
# 如果导入失败，会在文件开头定义备用函数（见文件开头）

def format_timestamp(ts):
    """格式化时间戳"""
    if not ts:
        return "未知"
    try:
        if isinstance(ts, (int, float)):
            dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        elif isinstance(ts, str):
            if 'T' in ts:
                dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
            else:
                dt = datetime.fromtimestamp(int(ts), tz=timezone.utc)
        else:
            return str(ts)
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:
        return str(ts)[:19] if ts else "未知"

def main():
    print("=" * 80)
    print(f"  {NAME} 交易记录完整报告")
    print(f"  地址: {ADDR}")
    print("=" * 80)
    print("\n正在获取数据...")
    
    # 获取所有活动记录
    print("📊 正在获取活动记录...")
    activities = fetch_all_activity(ADDR)
    print(f"   获取到 {len(activities)} 条活动记录")
    
    # 获取持仓记录
    print("📊 正在获取持仓记录...")
    positions = fetch_positions(ADDR)
    print(f"   获取到 {len(positions)} 条持仓记录")
    
    if not activities and not positions:
        print("\n❌ 未获取到任何数据")
        return
    
    print("\n" + "=" * 80)
    print("  报告生成中...")
    print("=" * 80)
    
    # 分析活动记录 - 按市场合并
    buy_total = 0.0
    sell_total = 0.0
    buy_count = 0
    sell_count = 0
    trade_count = 0
    
    # 按市场合并：优先使用market_id，然后是market_slug，最后是title
    # 使用market_id作为主键（最准确）
    market_summary = defaultdict(lambda: {
        "title": "",
        "market_slug": "",
        "market_id": "",
        "total_buy": 0.0,
        "total_sell": 0.0,
        "buy_count": 0,
        "sell_count": 0,
        "outcomes": set(),  # 记录买入的方向
        "outcome_details": [],  # 记录每个方向的买入金额
        "first_trade_time": None,
        "last_trade_time": None,
        "end_date": None,
        "is_resolved": False,
        "resolved_outcome": None,
        "current_position": None,  # 当前持仓信息
        "market_info": None,  # 市场详细信息
        "has_redeem": False,  # 是否有 REDEEM 类型的活动（表示已结算）
        "redeem_amount": 0.0  # REDEEM 金额
    })
    
    # 创建market_id到market_key的映射
    market_id_to_key = {}
    market_slug_to_key = {}
    market_title_to_key = {}
    
    by_date = defaultdict(lambda: {"buy": 0, "sell": 0, "trade": 0, "count": 0})
    spread_trades = []
    moneyline_trades = []
    
    all_trades = []
    
    for item in activities:
        if not isinstance(item, dict):
            continue
        
        # 获取交易金额
        amount = float(item.get('usdcSize', 0) or 0)
        if amount == 0:
            amount = float(item.get('size', 0) or 0) * float(item.get('price', 0) or 0)
        
        if amount < 0.01:
            continue
        
        # 获取交易方向
        side_raw = str(item.get('side') or 'TRADE').upper()
        if 'BUY' in side_raw or side_raw == 'YES' or side_raw == 'TRUE':
            side = "Buy"
            buy_total += amount
            buy_count += 1
        elif 'SELL' in side_raw or side_raw == 'NO' or side_raw == 'FALSE':
            side = "Sell"
            sell_total += amount
            sell_count += 1
        else:
            side = "Trade"
            trade_count += 1
        
        # 获取标题和市场信息
        # 注意：活动记录中 market 字段可能为空，需要从顶层获取 slug
        title = item.get('title') or ''
        market_info = item.get('market') or {}
        market_slug = ""
        market_id = ""
        activity_type = item.get('type', '').upper()  # 检查是否有 REDEEM 类型
        
        # 优先从顶层获取 slug（活动记录API直接在顶层提供slug）
        market_slug = item.get('slug', '')
        
        if isinstance(market_info, dict):
            if not title:
                title = market_info.get('question', 'Unknown Market')
            # 如果顶层没有slug，尝试从market对象获取
            if not market_slug:
                market_slug = market_info.get('slug', '')
            if not market_id:
                market_id = market_info.get('id', '')
            end_date = market_info.get('endDate', '')
        else:
            end_date = ''
        
        title_cn = translate_text(title)
        outcome = item.get('outcome') or '-'
        outcome_cn = translate_text(outcome)
        price = float(item.get('price') or 0)
        asset_id = item.get('asset') or ''
        ts = item.get('timestamp') or item.get('createdAt') or ''
        
        # 改进的市场匹配逻辑：优先使用market_id，然后是market_slug，最后是title
        market_key = None
        
        # 1. 优先使用market_id（最准确）
        if market_id:
            if market_id in market_id_to_key:
                market_key = market_id_to_key[market_id]
            else:
                market_key = f"id_{market_id}"
                market_id_to_key[market_id] = market_key
        
        # 2. 其次使用market_slug
        if not market_key and market_slug:
            if market_slug in market_slug_to_key:
                market_key = market_slug_to_key[market_slug]
            else:
                market_key = f"slug_{market_slug}"
                market_slug_to_key[market_slug] = market_key
        
        # 3. 最后使用title（需要规范化）
        if not market_key:
            title_normalized = title.strip().lower()[:100]  # 规范化title
            if title_normalized in market_title_to_key:
                market_key = market_title_to_key[title_normalized]
            else:
                market_key = f"title_{len(market_summary)}"
                market_title_to_key[title_normalized] = market_key
        
        # 更新市场汇总
        if market_key not in market_summary:
            market_summary[market_key]["title"] = title_cn
            market_summary[market_key]["market_slug"] = market_slug
            market_summary[market_key]["market_id"] = market_id
            market_summary[market_key]["end_date"] = end_date
        
        # 检查是否有 REDEEM 类型（表示已结算）
        has_redeem, redeem_outcome, redeem_amount = check_activity_for_redeem(item)
        if has_redeem:
            market_summary[market_key]["has_redeem"] = True
            market_summary[market_key]["is_resolved"] = True
            market_summary[market_key]["redeem_amount"] += redeem_amount
            if redeem_outcome and not market_summary[market_key]["resolved_outcome"]:
                market_summary[market_key]["resolved_outcome"] = redeem_outcome
        
        # 累计买入/卖出金额
        if side == "Buy":
            market_summary[market_key]["total_buy"] += amount
            market_summary[market_key]["buy_count"] += 1
            market_summary[market_key]["outcomes"].add(outcome_cn)
            # 记录每个方向的买入金额
            found = False
            for od in market_summary[market_key]["outcome_details"]:
                if od["outcome"] == outcome_cn:
                    od["amount"] += amount
                    od["count"] += 1
                    found = True
                    break
            if not found:
                market_summary[market_key]["outcome_details"].append({
                    "outcome": outcome_cn,
                    "amount": amount,
                    "count": 1
                })
        elif side == "Sell":
            market_summary[market_key]["total_sell"] += amount
            market_summary[market_key]["sell_count"] += 1
        
        # 记录交易时间
        if ts:
            try:
                if isinstance(ts, (int, float)):
                    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
                elif isinstance(ts, str) and 'T' in ts:
                    dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                else:
                    dt = datetime.fromtimestamp(int(ts), tz=timezone.utc)
                
                if market_summary[market_key]["first_trade_time"] is None:
                    market_summary[market_key]["first_trade_time"] = dt
                market_summary[market_key]["last_trade_time"] = dt
                
                # 时间分类
                date_key = dt.strftime("%Y-%m-%d")
                side_key = side.lower()
                if side_key in ["buy", "sell", "trade"]:
                    by_date[date_key][side_key] += amount
                by_date[date_key]["count"] += 1
            except Exception:
                pass
        
        # 让分盘/胜负盘分类
        if is_spread(title):
            spread_trades.append({
                "title": title_cn,
                "outcome": outcome_cn,
                "side": side,
                "amount": amount,
                "price": price,
                "timestamp": ts
            })
        else:
            moneyline_trades.append({
                "title": title_cn,
                "outcome": outcome_cn,
                "side": side,
                "amount": amount,
                "price": price,
                "timestamp": ts
            })
        
        all_trades.append({
            "title": title_cn,
            "outcome": outcome_cn,
            "side": side,
            "amount": amount,
            "price": price,
            "timestamp": ts,
            "asset_id": asset_id,
            "is_spread": is_spread(title)
        })
    
    # 分析持仓并关联到市场汇总
    total_position_value = 0.0
    position_count = 0
    positions_by_market = defaultdict(list)
    
    for pos in positions:
        if not isinstance(pos, dict):
            continue
        size = float(pos.get('size', 0))
        avg = float(pos.get('avgPrice', 0))
        amt = size * avg
        if amt < 1:
            continue
        
        total_position_value += amt
        position_count += 1
        
        title = pos.get('title') or ''
        market_info = pos.get('market') or {}
        if not title:
            title = market_info.get('question', 'Unknown') if isinstance(market_info, dict) else 'Unknown'
        
        title_cn = translate_text(title)
        outcome = pos.get('outcome', '-')
        outcome_cn = translate_text(outcome)
        
        # 找到对应的市场汇总（改进匹配逻辑）
        market_slug = market_info.get('slug', '') if isinstance(market_info, dict) else ''
        market_id = market_info.get('id', '') if isinstance(market_info, dict) else ''
        
        market_key = None
        
        # 1. 优先通过market_id匹配
        if market_id and market_id in market_id_to_key:
            market_key = market_id_to_key[market_id]
        
        # 2. 其次通过market_slug匹配
        if not market_key and market_slug and market_slug in market_slug_to_key:
            market_key = market_slug_to_key[market_slug]
        
        # 3. 最后通过title匹配
        if not market_key:
            title_normalized = title.strip().lower()[:100]
            if title_normalized in market_title_to_key:
                market_key = market_title_to_key[title_normalized]
        
        # 如果找到匹配的市场，更新持仓信息
        if market_key and market_key in market_summary:
            market_summary[market_key]["current_position"] = {
                "outcome": outcome_cn,
                "size": size,
                "avg_price": avg,
                "amount": amt,
                "redeemable": pos.get('redeemable', False)  # 可赎回状态可能表示已结算
            }
            
            # 如果持仓可赎回，可能市场已结算
            if pos.get('redeemable', False):
                market_summary[market_key]["is_resolved"] = True
        
        # 获取end_date
        end_date_str = pos.get('endDate', 'Future')
        if end_date_str and 'T' in str(end_date_str):
            end_date_str = str(end_date_str).split('T')[0]
        else:
            end_date_str = str(end_date_str)[:10] if end_date_str else '未知'
        
        positions_by_market[title_cn[:60]].append({
            "title": title_cn,
            "outcome": outcome_cn,
            "size": size,
            "avg_price": avg,
            "amount": amt,
            "end_date": end_date_str
        })
    
    # 查询市场结算状态（改进版）
    print("📊 正在查询市场结算状态...")
    query_count = 0
    for market_key, summary in list(market_summary.items()):
        query_count += 1
        if query_count % 10 == 0:
            print(f"   已查询 {query_count}/{len(market_summary)} 个市场...")
        
        # 优先使用market_id查询
        market_info = None
        if summary["market_id"]:
            market_info = get_market_info(None, market_id=summary["market_id"])
        
        # 如果没有market_id或查询失败，使用market_slug
        if not market_info and summary["market_slug"]:
            market_info = get_market_info(summary["market_slug"])
        
        if market_info:
            summary["market_info"] = market_info
            is_resolved, resolved_outcome = check_market_resolution(market_info)
            # 如果已经有 REDEEM 标记，优先使用
            if summary.get("has_redeem", False):
                is_resolved = True
            summary["is_resolved"] = is_resolved
            if resolved_outcome:
                summary["resolved_outcome"] = resolved_outcome
            
            # 更新end_date（如果从市场信息中获取到更准确的信息）
            if not summary["end_date"]:
                summary["end_date"] = market_info.get("endDate") or market_info.get("end_date")
        elif summary.get("has_redeem", False):
            # 如果没有查询到市场信息，但有 REDEEM 记录，标记为已结算
            summary["is_resolved"] = True
        
        # 添加小延迟避免API限流
        if query_count < len(market_summary):
            time.sleep(0.2)
    
    print(f"   ✅ 完成查询 {len(market_summary)} 个市场")
    
    # 生成报告
    print("\n" + "=" * 80)
    print("  📊 交易统计总览")
    print("=" * 80)
    print(f"\n总交易笔数: {len(activities)}")
    print(f"  买入: {buy_count} 笔 | 总金额: ${buy_total:,.2f}")
    print(f"  卖出: {sell_count} 笔 | 总金额: ${sell_total:,.2f}")
    print(f"  其他: {trade_count} 笔")
    print(f"\n净流入: ${buy_total - sell_total:,.2f}")
    print(f"总成交量: ${buy_total + sell_total:,.2f}")
    
    print(f"\n当前持仓:")
    print(f"  持仓数量: {position_count} 个")
    print(f"  持仓总价值: ${total_position_value:,.2f}")
    
    print("\n" + "=" * 80)
    print("  📈 交易类型分析")
    print("=" * 80)
    print(f"\n让分盘交易: {len(spread_trades)} 笔")
    spread_buy = sum(t["amount"] for t in spread_trades if t["side"] == "Buy")
    spread_sell = sum(t["amount"] for t in spread_trades if t["side"] == "Sell")
    print(f"  买入: ${spread_buy:,.2f} | 卖出: ${spread_sell:,.2f}")
    
    print(f"\n胜负盘交易: {len(moneyline_trades)} 笔")
    ml_buy = sum(t["amount"] for t in moneyline_trades if t["side"] == "Buy")
    ml_sell = sum(t["amount"] for t in moneyline_trades if t["side"] == "Sell")
    print(f"  买入: ${ml_buy:,.2f} | 卖出: ${ml_sell:,.2f}")
    
    # 按日期统计
    if by_date:
        print("\n" + "=" * 80)
        print("  📅 按日期统计（最近30天）")
        print("=" * 80)
        sorted_dates = sorted(by_date.items(), key=lambda x: x[0], reverse=True)[:30]
        for date, stats in sorted_dates:
            print(f"\n{date}:")
            print(f"  交易笔数: {stats['count']}")
            print(f"  买入: ${stats.get('buy', 0):,.2f} | 卖出: ${stats.get('sell', 0):,.2f}")
            if stats.get('trade', 0) > 0:
                print(f"  其他交易: ${stats.get('trade', 0):,.2f}")
            print(f"  净流入: ${stats.get('buy', 0) - stats.get('sell', 0):,.2f}")
    
    # 按市场统计（合并买入金额，显示输赢结果）
    if market_summary:
        print("\n" + "=" * 80)
        print("  🎯 按比赛统计（总投入金额 + 输赢结果）")
        print("=" * 80)
        market_list = []
        for market_key, summary in market_summary.items():
            total_invested = summary["total_buy"] - summary["total_sell"]
            market_list.append((market_key, total_invested, summary))
        
        market_list.sort(key=lambda x: x[1], reverse=True)
        
        for i, (market_key, total_invested, summary) in enumerate(market_list, 1):
            print(f"\n{i}. {summary['title'][:70]}")
            print(f"   买入次数: {summary['buy_count']} 次 | 卖出次数: {summary['sell_count']} 次")
            print(f"   总投入: ${summary['total_buy']:,.2f} | 总卖出: ${summary['total_sell']:,.2f}")
            print(f"   净投入: ${total_invested:,.2f}")
            
            if summary['outcomes']:
                outcomes_str = ", ".join(list(summary['outcomes'])[:3])
                if len(summary['outcomes']) > 3:
                    outcomes_str += f" ... (共{len(summary['outcomes'])}个方向)"
                print(f"   买入方向: {outcomes_str}")
            
            # 显示当前持仓
            if summary['current_position']:
                pos = summary['current_position']
                print(f"   当前持仓: {pos['outcome']} | 份额: {pos['size']:,.1f} @ {pos['avg_price']:.2%} | 价值: ${pos['amount']:,.2f}")
            
            # 显示结算状态和结果（改进输赢判断）
            if summary['is_resolved']:
                resolved_outcome = summary['resolved_outcome'] or "未知"
                resolved_display = resolved_outcome if resolved_outcome != "未知" else "已结算（结果未知）"
                print(f"   ✅ 已结算 | 结果: {resolved_display}")
                
                # 使用统一的输赢判断函数
                total_invested = summary['total_buy'] - summary['total_sell']
                redeem_amount = summary.get('redeem_amount', 0.0)
                bought_outcomes = summary.get('outcomes', set())
                
                win_status, profit_loss, status_emoji = determine_win_loss(
                    bought_outcomes, resolved_outcome, total_invested, redeem_amount
                )
                
                if summary['current_position']:
                    pos = summary['current_position']
                    pos_amount = pos['amount']
                    if win_status == "赢":
                        print(f"   {status_emoji} {win_status} | 盈利: ${profit_loss:,.2f} | 持仓价值: ${pos_amount:,.2f}")
                    elif win_status == "输":
                        print(f"   {status_emoji} {win_status} | 亏损: ${abs(profit_loss):,.2f} | 持仓价值: ${pos_amount:,.2f}")
                    else:
                        print(f"   {status_emoji} {win_status} | 持仓价值: ${pos_amount:,.2f}")
                elif summary['total_buy'] > 0:
                    # 如果没有持仓但有买入，可能已全部卖出或结算
                    if summary['total_sell'] > 0:
                        net_invested = summary['total_buy'] - summary['total_sell']
                        if win_status != "未知":
                            if win_status == "赢":
                                print(f"   {status_emoji} {win_status} | 盈利: ${profit_loss:,.2f} | 净投入: ${net_invested:,.2f} | 已全部卖出")
                            else:
                                print(f"   {status_emoji} {win_status} | 亏损: ${abs(profit_loss):,.2f} | 净投入: ${net_invested:,.2f} | 已全部卖出")
                        else:
                            print(f"   ⚠️  已全部卖出 | 净投入: ${net_invested:,.2f} | 卖出总额: ${summary['total_sell']:,.2f}")
                    else:
                        if win_status != "未知":
                            if win_status == "赢":
                                print(f"   {status_emoji} {win_status} | 盈利: ${profit_loss:,.2f} | 总投入: ${summary['total_buy']:,.2f}")
                            else:
                                print(f"   {status_emoji} {win_status} | 亏损: ${abs(profit_loss):,.2f} | 总投入: ${summary['total_buy']:,.2f}")
                        else:
                            print(f"   ⚠️  无持仓（可能已结算或全部亏损）| 总投入: ${summary['total_buy']:,.2f}")
            else:
                # 未结算
                status_str = "⏳ 未结算"
                if summary['end_date']:
                    end_date_str = summary['end_date'][:10] if len(str(summary['end_date'])) > 10 else str(summary['end_date'])
                    try:
                        if 'T' in str(summary['end_date']):
                            end_dt = datetime.fromisoformat(str(summary['end_date']).replace('Z', '+00:00'))
                        else:
                            end_dt = datetime.fromtimestamp(int(summary['end_date']), tz=timezone.utc)
                        now = datetime.now(timezone.utc)
                        if end_dt < now:
                            status_str += f" | 已过期 ({end_date_str})"
                        else:
                            status_str += f" | 结束日期: {end_date_str}"
                    except Exception:
                        status_str += f" | 结束日期: {end_date_str}"
                print(f"   {status_str}")
            
            if summary['first_trade_time']:
                print(f"   首次交易: {summary['first_trade_time'].strftime('%Y-%m-%d %H:%M')}")
                if summary['last_trade_time']:
                    print(f"   最后交易: {summary['last_trade_time'].strftime('%Y-%m-%d %H:%M')}")
    
    # 重仓前15名（与ccc.py保持一致）
    print("\n" + "=" * 80)
    print("  🏆 重仓前15名")
    print("=" * 80)
    if positions_by_market:
        all_positions = []
        for market, pos_list in positions_by_market.items():
            for pos in pos_list:
                all_positions.append(pos)
        
        all_positions.sort(key=lambda x: x['amount'], reverse=True)
        top_15 = all_positions[:15]
        
        if top_15:
            max_title_len = max(len(p.get("title", "")) for p in top_15)
            for i, pos in enumerate(top_15, 1):
                date_str = pos.get("end_date", "未知")
                title = pos.get("title", "")
                outcome = pos.get("outcome", "-")
                amount = pos["amount"]
                print(f"{i:2d}. [{date_str}] {title:<{max_title_len + 2}} | ${amount:>10,.0f}")
            
            if len(all_positions) > 15:
                rest_count = len(all_positions) - 15
                print(f"\n📋 余下 {rest_count} 项持仓")
        else:
            print("\n当前无持仓")
    else:
        print("\n当前无持仓")
    
    # 当前持仓详情（前20个）- 详细版
    if positions_by_market:
        print("\n" + "=" * 80)
        print("  💼 当前持仓详情（价值前20）")
        print("=" * 80)
        all_positions = []
        for market, pos_list in positions_by_market.items():
            for pos in pos_list:
                all_positions.append(pos)
        
        all_positions.sort(key=lambda x: x['amount'], reverse=True)
        for i, pos in enumerate(all_positions[:20], 1):
            print(f"\n{i}. {pos['title'][:60]}")
            print(f"   方向: {pos['outcome']}")
            print(f"   份额: {pos['size']:,.1f} @ 均价 {pos['avg_price']:.2%}")
            print(f"   价值: ${pos['amount']:,.2f}")
    
    # 最近交易记录（前30笔）
    if all_trades:
        print("\n" + "=" * 80)
        print("  📋 最近交易记录（前30笔）")
        print("=" * 80)
        # 按时间排序
        sorted_trades = sorted(all_trades, key=lambda x: x['timestamp'] or 0, reverse=True)[:30]
        for i, trade in enumerate(sorted_trades, 1):
            ts_str = format_timestamp(trade['timestamp'])
            bet_type = "让分盘" if trade['is_spread'] else "胜负盘"
            print(f"\n{i}. [{ts_str}] {bet_type}")
            print(f"   {trade['title'][:60]}")
            print(f"   方向: {trade['outcome']} | {trade['side']} | 金额: ${trade['amount']:,.2f} | 价格: {trade['price']:.2%}")
    
    print("\n" + "=" * 80)
    print("  报告生成完成")
    print("=" * 80)
    
    # 保存到文件
    report_file = f"breezescout_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    try:
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write(f"  {NAME} 交易记录完整报告\n")
            f.write(f"  地址: {ADDR}\n")
            f.write(f"  生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"总交易笔数: {len(activities)}\n")
            f.write(f"买入: {buy_count} 笔 | 总金额: ${buy_total:,.2f}\n")
            f.write(f"卖出: {sell_count} 笔 | 总金额: ${sell_total:,.2f}\n")
            f.write(f"净流入: ${buy_total - sell_total:,.2f}\n")
            f.write(f"总成交量: ${buy_total + sell_total:,.2f}\n")
            f.write(f"\n当前持仓数量: {position_count}\n")
            f.write(f"持仓总价值: ${total_position_value:,.2f}\n")
            f.write(f"\n让分盘交易: {len(spread_trades)} 笔\n")
            f.write(f"胜负盘交易: {len(moneyline_trades)} 笔\n")
        print(f"\n✅ 报告已保存到: {report_file}")
    except Exception as e:
        print(f"\n⚠️ 保存报告文件失败: {e}")

if __name__ == "__main__":
    main()
