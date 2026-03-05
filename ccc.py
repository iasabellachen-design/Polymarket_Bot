import time
import traceback
import requests
import datetime
import xml.etree.ElementTree as ET
import re
import threading
try:
    from deep_translator import GoogleTranslator
except Exception:
    GoogleTranslator = None
# V87.2 核心锁定：只保留 DrPufferfish 及实战巨鲸，9197 已物理移出扫描序列
TARGETS = [
    {"name": "DrPufferfish", "address": "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"},
    {"name": "FeatherLeather", "address": "0xd25c72ac0928385610611c8148803dc717334d20"},
    {"name": "BreezeScout", "address": "0xf208326de73e12994c0cd2b641dddc74a319fa74"},
    {"name": "gmpm", "address": "0x14964aefa2cd7caff7878b3820a690a03c5aa429"},
    {"name": "86shin", "address": "0x1cfc6f041b5b8dad3c14b867be8482a69d45b8e0"},
    {"name": "everton4life", "address": "0x23796015f5159c76921dc869b7f95a7c57e2bf16"},
    {"name": "jtwyslljy", "address": "0x9cb990f1862568a63d8601efeebe0304225c32f2"},
    {"name": "KeyTransporter", "address": "0x94f199fb7789f1aef7fff6b758d6b375100f4c7a"},
    {"name": "WoofMaster", "address": "0x916f7165c2c836aba22edb6453cdbb5f3ea253ba"},
]

# 扫描间隔配置（秒）：所有人均为 30 秒
TARGET_SCAN_INTERVALS = {
    "DrPufferfish": 30,
    "FeatherLeather": 30,
    "BreezeScout": 30,
    "gmpm": 30,
    "86shin": 30,
    "everton4life": 30,
    "jtwyslljy": 30,
    "KeyTransporter": 30,
    "WoofMaster": 30,
}
DEFAULT_SCAN_INTERVAL = 30  # 默认扫描间隔30秒
# 建议生产环境用环境变量 TG_TOKEN / TG_CHAT_ID，避免泄露
TG_TOKEN = "8513197399:AAGmlWd-oM1UbTR3tA7b2z_mf02RvrVpXPg"
TG_CHAT_ID = "6765917042"
TG_MAX_LEN = 4000

# V87.4 影子监控器：Polygon 链上透视配置
POLYGON_RPC_URL = "https://polygon-rpc.com".strip()  # 公共 RPC，可替换为 Infura/Alchemy（强制去除空格）
DRPUFFERFISH_ADDRESS = "0xdb27bf2ac5d428a9c63dbc914611036855a6c56e"  # DrPufferfish 地址
# 公牛 vs. 猛龙 CTF 合约地址（自动查找或手动配置）
# 获取方法：
#   1. 自动查找：系统启动时会尝试通过 API 查找
#   2. 手动配置：在 Polymarket 网页上找到该市场的 YES 代币，查看其合约地址（通常在交易详情或 Etherscan 链接中）
#   3. 通过市场 slug：如 "bulls-vs-raptors" 或完整市场标题
BULLS_VS_RAPTORS_MARKET_SLUG = "bulls-vs-raptors"  # 市场 slug，用于自动查找
BULLS_VS_RAPTORS_YES_CTF = "0x32356B2c070c5A12117507B9e048184988701967"  # 公牛 vs. 猛龙 YES 代币合约地址（已锁定）
# 注意：自动查找逻辑在 find_ctf_contract_address 函数定义后执行（见文件末尾初始化代码）

SHADOW_MONITOR_ENABLED = False  # 链上影子监控已移除，保持变量兼容

ALERT_THRESHOLD = 1000
MIN_AMOUNT_PROCESS = 1
WARN_LEVEL_1 = 49000
WARN_LEVEL_2 = 98000

# V87.3 物理切断：黑名单 ID + 关联地址，扫描循环首行 return，严禁回显
BLACKLIST_ACCOUNTS = []  # 已清空，9197 已从 TARGETS 移除
BLACKLIST_ADDRESSES = []  # 已清空，9197 已从 TARGETS 移除
SELL_ALERT_THRESHOLD = 1000            # SELL 动作金额阈值（千元级红色撤退警报）

# V87.0 鲸鱼档案（ID 识别后应用对应档位）；9197 已移除
# FeatherLeather、BreezeScout、WOMENBESHOPPING、gmpm 与 DrPufferfish 享有相同权重和待遇
WHALE_PROFILES = {
    "DrPufferfish": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
    "FeatherLeather": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
    "BreezeScout": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
    "gmpm": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
    "86shin": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
    "everton4life": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
    "jtwyslljy": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
    "KeyTransporter": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
    "WoofMaster": {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000},
}
DEFAULT_PROFILE = {"Lv1": 49000, "Lv2": 98000, "Lv3": 200000}
STOP_LOSS_DROP_RATIO = 0.5
STOP_LOSS_ALERT = "🚨 <b>止损警报：</b> 该标的水位已崩盘，严禁追加任何资金！保持静默！\n\n"
ADVICE_LV2 = "\n📌 <b>[建议动作]</b> 当前属于主力仓位，建议投入不超过总资金的 2%。"
ADVICE_LV3 = "\n📌 <b>[建议动作]</b> 检测到罕见重仓，建议 3%-5% 决战仓位。"

LOCAL_AUDIT_CACHE = {}
TRADE_BUFFER = {}
LAST_SEND_TIME = {}
# V87.4 余额累计器：按标的追踪 BUY/SELL，计算剩余存量持仓
POSITION_BALANCE_TRACKER = {}  # {cache_key: {"total_bought": 0, "total_sold": 0, "net_position": 0}}
BUFFER_TTL = 30
HEAVY_TRADE_THRESHOLD = 15000
SPREAD_WARNING_PCT = 20.0   # 价差超过中间价 20% 才提示（10% 太常见，几乎每条都弹）
SPREAD_WARNING_MIN_POSITION = 5000.0   # 仅当持仓 >= 此金额时才提示，避免小仓位刷屏
SPREAD_WARNING_MSG = "\n⚠️ <b>提示：</b> 当前市场价差巨大，账面价值可能出现虚假波动，建议持仓不动，等待流动性恢复。"
WHALE_IMPACT_THRESHOLD = 50000
WHALE_IMPACT_WINDOW = 600
ODDS_CHANGE_PCT = 0.15
CROSS_PLATFORM_WARNING_1 = "\n⚠️ <b>[跨平台异动警告]</b> 巨鲸冲击已造成市场失真。"
CROSS_PLATFORM_WARNING_2 = "\n📌 请对比 Stake/Pinnacle 赔率，若出现大幅水位跳升（如 > 3.0），谨防庄家诱盘。"
WHALE_IMPACT_CACHE = {}

# V87.0 哨兵系统：情报接口与关键字黑名单
NEWS_KEYWORD_BLACKLIST = ["OUT", "INJURY", "Doubtful", "Questionable", "Sidelined"]
MONITORED_TEAMS = ["Thunder", "Clippers", "Raptors"]
NEWS_FLASH_SENT = set()
# RSS.app 生成的 Woj/Shams 的 RSS 链接（在 https://rss.app/rss-feed/create-twitter-rss-feed 用 @wojespn、@ShamsCharania 生成后粘贴到此列表）
RSS_FEED_URLS = []

# 赔率异动 / 真实胜率背离 核心过滤网（Divergence Filter + Intent Recognition）
DIVERGENCE_NORMAL_THRESHOLD = 0.05
DIVERGENCE_EXTREME_THRESHOLD = 0.15
GUARDRAIL_SMALL_TRADE = 5000
MAIN_ASSAULT_THRESHOLD = 50000
WHITELIST_TEAMS = ["Liverpool", "Celtics", "利物浦", "凯尔特人"]
WHITELIST_INJURY_TEAMS = ["Liverpool", "Celtics", "利物浦", "凯尔特人"]
INJURY_FREEZE_MINUTES = 30
INJURY_FREEZE_UNTIL = {}
DIVERGENCE_WARNING_LAG = "⚠️ <b>[背离预警]</b> 目标疑似情报滞后，正逆市接飞刀，建议回避。"
DIVERGENCE_PRIORITY_KILL = "🎯 <b>[捡钱单]</b> 赔率显著优于外部盘口，建议立即一击必杀。"
MAIN_ASSAULT_MSG = "📌 <b>[主升浪]</b> 检测到真实资金入场，白名单球队确认，建议跟单。"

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
    "Falcons": "猎鹰队",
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
    "Will": "是否",
    "will": "是否",
    " vs ": " 对阵 ",
    " vs. ": " 对阵 ",
    "Game": "场次",
    "MVP": "最有价值球员",
    "LEC": "LEC联赛",
    "B01": "单局",
    "B03": "三局两胜",
    "Versus": "对阵",
    "playoffs": "季后赛",
    "Playoffs": "季后赛",
    "strikes": "打击",
    "Winter Split": "冬季赛",
    "Defensive Player of the Year": "年度最佳防守球员",
    "make the": "晋级",
    "be played first at the": "在…首先播放",
}

_TRANSLATE_KEYS_SORTED = sorted(TRANSLATE_DICT.keys(), key=len, reverse=True)
# 启动阶段为 True：仅用词典翻译，不请求 Google，加快初始化
INIT_PHASE = False
_TRANSLATE_CACHE = {}  # 翻译缓存，相同原文不重复请求 API
_TRANSLATE_CACHE_MAX = 500

def _has_significant_english(s):
    """粗略判断是否含较多英文，需要整句翻译"""
    if not s or len(s) < 4:
        return False
    s = str(s)
    ascii_letters = sum(1 for c in s if 'a' <= c <= 'z' or 'A' <= c <= 'Z')
    # 至少 4 个英文字母且占一定比例，或整段几乎全是 ASCII 单词
    return ascii_letters >= 4 and (ascii_letters / max(len(s), 1)) >= 0.15

def translate_text(text):
    if not text:
        return text
    result = str(text).strip()
    if not result:
        return result
    result = result.replace(":", " ").replace("：", " ")
    # 启动阶段不请求 Google，只用词典，避免大量网络请求拖慢启动
    if not INIT_PHASE and GoogleTranslator and _has_significant_english(result):
        cache_key = result[:200]
        if cache_key in _TRANSLATE_CACHE:
            result = _TRANSLATE_CACHE[cache_key]
        else:
            try:
                to_translate = result[:4900] if len(result) > 4900 else result
                translated = GoogleTranslator(source="auto", target="zh-CN").translate(to_translate)
                if translated and translated.strip():
                    result = translated.strip()
                    if len(_TRANSLATE_CACHE) < _TRANSLATE_CACHE_MAX:
                        _TRANSLATE_CACHE[cache_key] = result
            except Exception:
                pass
    # 再用词典统一术语（如 Yes/No、队名等）
    for key in _TRANSLATE_KEYS_SORTED:
        if key in result:
            result = result.replace(key, TRANSLATE_DICT[key])
    return result

def _sanitize_outcome_or_title(s, max_len=200, fallback="-"):
    """过滤被 API 错误页/HTML 污染的内容，避免「交易方向」等显示成 Error 500 等。"""
    if s is None or (isinstance(s, str) and not s.strip()):
        return fallback
    s = str(s).strip()
    if len(s) > max_len:
        return fallback
    bad = (
        "error 500", "server error", "that's an error", "please try again later",
        "that's all we know", "internal server error", "gateway", "timeout", "unavailable",
        "bad gateway", "service unavailable"
    )
    lower = s.lower()
    for b in bad:
        if b in lower:
            return fallback
    return s

def send_telegram(message):
    try:
        url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
        payload = {"chat_id": TG_CHAT_ID, "text": message, "parse_mode": "HTML"}
        requests.post(url, json=payload, timeout=5)
    except Exception:
        pass

def send_tg_msg(message):
    if not message or not message.strip():
        return
    try:
        if len(message) <= TG_MAX_LEN:
            send_telegram(message)
            return
        parts = message.split("\n\n")
        chunk = ""
        for part in parts:
            test_chunk = (chunk + "\n\n" + part) if chunk else part
            if len(test_chunk) > TG_MAX_LEN and chunk:
                send_telegram(chunk)
                chunk = part
            else:
                chunk = test_chunk
        if chunk:
            send_telegram(chunk)
    except Exception:
        try:
            send_telegram(message[:TG_MAX_LEN] if len(message) > TG_MAX_LEN else message)
        except Exception:
            pass

# V87.4 影子监控器：链上透视核心函数
def find_ctf_contract_address(market_slug_or_title):
    """通过 Polymarket API 查找市场的 CTF 合约地址"""
    if not market_slug_or_title:
        return None
    try:
        # 方法1: 通过市场 slug 查找
        if str(market_slug_or_title).startswith("0x"):
            return market_slug_or_title  # 已经是地址
        
        # 方法2: 通过 API 搜索市场
        url = f"https://data-api.polymarket.com/markets?slug={market_slug_or_title}"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                market = data[0]
                # CTF 代币地址通常在 outcomes 中
                outcomes = market.get("outcomes", [])
                for outcome in outcomes:
                    if outcome.get("outcome") == "Yes":
                        token_address = outcome.get("tokenAddress") or outcome.get("token_address")
                        if token_address:
                            return token_address
        
        # 方法3: 通过市场标题搜索
        url = f"https://data-api.polymarket.com/markets?search={market_slug_or_title}"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list):
                for market in data:
                    if "bulls" in market.get("question", "").lower() and "raptors" in market.get("question", "").lower():
                        outcomes = market.get("outcomes", [])
                        for outcome in outcomes:
                            if outcome.get("outcome") == "Yes":
                                token_address = outcome.get("tokenAddress") or outcome.get("token_address")
                                if token_address:
                                    return token_address
    except Exception as e:
        print(f"⚠️ 查找 CTF 合约地址失败: {e}")
    return None

def fetch_activity(target_address):
    """拉取目标全部活动（含胜负盘、让分盘等），不按类型过滤；是否报警由既有规则（金额/卖出阈值等）决定。"""
    target_address = str(target_address or "").strip().lower()
    if not target_address:
        return []
    # 显式请求按时间倒序（最新在前），与 Polymarket Data-API 文档一致，确保能扫到新交易
    url = f"https://data-api.polymarket.com/activity?user={target_address}&limit=100&sortBy=TIMESTAMP&sortDirection=DESC"
    try:
        resp = requests.get(url, timeout=5)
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
        return []
    except Exception:
        return []

def _title_keywords(trade_title):
    if not trade_title:
        return []
    t = str(trade_title).replace(":", " ").replace("：", " ")
    return [k for k in _TRANSLATE_KEYS_SORTED if k in t and len(k) >= 4]

def get_asset_key(title, asset_id):
    kw = _title_keywords(title)
    return "_".join(sorted(kw)) if kw else str(asset_id or "")

def is_spread(title):
    """判断是否为让分盘（按赢球分差投注）。所有让分盘与胜负盘使用同一套扫描与报警规则，不因类型过滤。
    标题含 Spread/handicap/让分/受让 或 ±让分数（如 -5.5）即视为让分盘。"""
    if not title:
        return False
    t = str(title).upper()
    if "SPREAD" in t or "HANDICAP" in t or "让分" in str(title) or "受让" in str(title):
        return True
    if re.search(r"[+-]\s*\d+\.?\d*", str(title)):
        return True
    return False

def _tag_local(tag):
    """去掉 XML 命名空间，只保留本地标签名。"""
    if not tag:
        return ""
    return tag.split("}")[-1] if "}" in tag else tag

def _text_of_element(elem):
    """取元素及其子节点的全部文本（用于 description 可能含 HTML 的情况）。"""
    if elem is None:
        return ""
    return " ".join(elem.itertext()).strip()

def _parse_rss_items(xml_text):
    """解析 RSS/Atom XML，返回 [(title + description) 文本列表]。"""
    out = []
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return out
    for elem in root.iter():
        local = _tag_local(elem.tag)
        if local not in ("item", "entry"):
            continue
        title = ""
        desc = ""
        for child in elem:
            cl = _tag_local(child.tag)
            if cl == "title":
                title = (child.text or "").strip() or _text_of_element(child)
            if cl in ("description", "content", "summary"):
                desc = (child.text or "").strip() or _text_of_element(child)
        raw = (title + " " + desc).strip()
        if raw:
            raw = re.sub(r"<[^>]+>", " ", raw)
            raw = re.sub(r"\s+", " ", raw).strip()
            out.append(raw)
    return out

def _fetch_news_from_rss():
    """从 RSS.app 生成的 Woj/Shams RSS 链接抓取推文内容。"""
    all_texts = []
    if not RSS_FEED_URLS:
        return all_texts
    for url in RSS_FEED_URLS:
        if not url or not isinstance(url, str) or not url.strip().startswith("http"):
            continue
        try:
            resp = requests.get(url.strip(), timeout=5, headers={"User-Agent": "CCC-Sentinel/1.0"})
            if resp.status_code != 200:
                continue
            all_texts.extend(_parse_rss_items(resp.text))
        except Exception:
            continue
    return all_texts

def check_news_flash():
    """哨兵：检测（球队名 + 黑名单关键字）情报，触发红色绝密警报；白名单球队 Out/Doubtful 时冻结重仓建议 30 分钟。返回 [(team, status), ...]。"""
    try:
        raw_items = _fetch_news_from_rss()
        if not isinstance(raw_items, list):
            return []
        alerts = []
        for text in raw_items:
            if not text or not isinstance(text, str):
                continue
            t_upper = text.upper()
            for team in MONITORED_TEAMS:
                if team.upper() not in t_upper:
                    continue
                for kw in NEWS_KEYWORD_BLACKLIST:
                    if kw.upper() in t_upper:
                        key = (team, kw)
                        if key not in NEWS_FLASH_SENT:
                            NEWS_FLASH_SENT.add(key)
                            alerts.append((team, kw))
                        break
            for team in WHITELIST_INJURY_TEAMS:
                if team.upper() not in t_upper:
                    continue
                for kw in ["OUT", "INJURY", "Doubtful"]:
                    if kw.upper() in t_upper:
                        set_injury_freeze(team)
                        break
        return alerts
    except Exception:
        return []

def get_market_bid_ask(asset_id):
    if not asset_id:
        return None, None
    try:
        url = f"https://clob.polymarket.com/book?token_id={asset_id}"
        resp = requests.get(url, timeout=5)
        if resp.status_code != 200:
            return None, None
        data = resp.json()
        if not isinstance(data, dict):
            return None, None
        bids = data.get("bids") if isinstance(data.get("bids"), list) else []
        asks = data.get("asks") if isinstance(data.get("asks"), list) else []
        best_bid = None
        best_ask = None
        if bids and isinstance(bids[0], dict):
            best_bid = float(bids[0].get("price") or 0)
        elif bids and isinstance(bids[0], (list, tuple)) and len(bids[0]) >= 1:
            best_bid = float(bids[0][0])
        if asks and isinstance(asks[0], dict):
            best_ask = float(asks[0].get("price") or 0)
        elif asks and isinstance(asks[0], (list, tuple)) and len(asks[0]) >= 1:
            best_ask = float(asks[0][0])
        if best_bid is not None and best_ask is not None and best_bid > 0:
            return best_bid, best_ask
        return None, None
    except Exception:
        return None, None

def get_external_win_prob(asset_id, title):
    """5 秒内获取传统博彩（DraftKings/Bet365）即时胜率，用于背离度计算。预埋接口，返回 None 时跳过背离逻辑。"""
    try:
        return None
    except Exception:
        return None

def set_injury_freeze(team_key):
    """白名单球队核心缺阵后，冻结该标的 重仓建议 30 分钟。"""
    try:
        INJURY_FREEZE_UNTIL[team_key] = time.time() + INJURY_FREEZE_MINUTES * 60
    except Exception:
        pass

def is_injury_freeze_active(title):
    """标题涉及白名单球队且该队处于伤病冻结期内则返回 True。"""
    if not title:
        return False
    t = str(title).lower()
    for team in WHITELIST_INJURY_TEAMS:
        if team.lower() in t:
            until = INJURY_FREEZE_UNTIL.get(team, 0)
            if time.time() < until:
                return True
    return False

def _title_has_whitelist_team(title):
    if not title:
        return False
    t = str(title)
    for team in WHITELIST_TEAMS:
        if team in t:
            return True
    return False

def _format_resonance_report(entries, title_cn):
    by_whale = {}
    for e in entries:
        addr = e["target_address"]
        if addr not in by_whale:
            by_whale[addr] = {"target_name": e["target_name"], "amount_sum": 0.0, "total_pos": e["total_pos"]}
        by_whale[addr]["amount_sum"] += e["amount"]
        by_whale[addr]["total_pos"] = max(by_whale[addr]["total_pos"], e["total_pos"])
    total_inflow = sum(e["amount"] for e in entries)
    lines = [f"{v['target_name']}: 本笔 ${v['amount_sum']:,.0f} | 累计 ${v['total_pos']:,.0f}" for v in by_whale.values()]
    body = "\n".join(lines) + f"\n\n合计总额(30秒内): ${total_inflow:,.0f}"
    escaped = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")
    msg = f"🔥 <b>[共振预警] 多个巨鲸正在集结：</b> {title_cn}\n<pre>\n{escaped}\n</pre>"
    return msg

def _format_single_summary(entries, title_cn):
    e = entries[0]
    amount_sum = sum(x["amount"] for x in entries)
    has_sell = any(x.get("side") == "Sell" for x in entries)
    max_total = max(x["total_pos"] for x in entries) if entries else 0
    # 卖出时：卖出前至少为本笔合计；卖出后 = 卖出前 − 本笔卖出
    if has_sell and entries:
        last_remaining = entries[-1].get("remaining_position", 0) or 0
        if len(entries) == 1 and "remaining_before_sell" in entries[0]:
            raw_before = entries[0].get("remaining_before_sell", 0) or 0
            pos_before = max(amount_sum, max(0.0, raw_before))
        else:
            pos_before = last_remaining + amount_sum
        pos_after = max(0.0, pos_before - amount_sum)
    target_name = e.get("target_name", "未知")
    outcome_cn = e.get("outcome_cn", "-")
    title_display = e.get("title_display", title_cn)
    odds_str = e.get("odds_str", "0.00")
    match_date = e.get("match_date", "未知")
    icon = e.get("icon", "⚡")
    risk_warning = e.get("risk_warning", "")
    milestone_warning = e.get("milestone_warning", "")
    advice_action = e.get("advice_action", "")
    stop_loss_alert = e.get("stop_loss_alert", "")
    no_position_alert = e.get("no_position_alert", "")
    
    # 如果有无持仓提醒，优先显示
    if no_position_alert:
        return no_position_alert
    
    if has_sell:
        code_body = (
            f"🎯 目标: {target_name}\n"
            f"📊 交易方向: {outcome_cn}\n"
            f"📦 标的: {title_display}\n"
            f"📈 赔率: {odds_str}\n"
            f"💵 🔴 本笔卖出: ${amount_sum:,.2f}\n"
            f"💰 该标的持仓(卖出前): ${pos_before:,.2f}\n"
            f"💰 该标的持仓(卖出后): ${pos_after:,.2f}\n"
            f"⏳ 结束时间: {match_date}"
        )
    else:
        # 非卖出：单条标出买入/交易（🟢买入 🔴卖出 区分颜色），多条为本笔合计
        if len(entries) == 1:
            _s = entries[0].get("side", "Trade")
            benbi_label = "🟢 本笔买入" if _s == "Buy" else "⚪ 本笔交易"
        else:
            benbi_label = "本笔合计"
        code_body = (
            f"🎯 目标: {target_name}\n"
            f"📊 交易方向: {outcome_cn}\n"
            f"📦 标的: {title_display}\n"
            f"📈 赔率: {odds_str}\n"
            f"💵 {benbi_label}: ${amount_sum:,.2f}\n"
            f"💰 累计总持仓: ${max_total:,.2f}\n"
            f"⏳ 结束时间: {match_date}"
        )
    escaped = code_body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")
    msg = ""
    if stop_loss_alert:
        msg += stop_loss_alert
    msg += f"{icon} <b>CCC 审计战报</b>\n<pre>\n{escaped}\n</pre>"
    if risk_warning or milestone_warning:
        msg += risk_warning + milestone_warning
    if advice_action:
        msg += advice_action
    spread_warning = e.get("spread_warning", "")
    if spread_warning:
        msg += spread_warning
    cross_platform_warning = e.get("cross_platform_warning", "")
    if cross_platform_warning:
        msg += cross_platform_warning
    if e.get("divergence_priority"):
        msg += e.get("divergence_priority", "")
    if e.get("divergence_warning"):
        msg += e.get("divergence_warning", "")
    if e.get("main_assault_msg"):
        msg += e.get("main_assault_msg", "")
    return msg

def try_flush_buffer(asset_key, current_amount, now_ts):
    if asset_key not in TRADE_BUFFER or not TRADE_BUFFER[asset_key]:
        return
    entries = [e for e in TRADE_BUFFER[asset_key] if now_ts - e.get("ts", 0) <= BUFFER_TTL]
    TRADE_BUFFER[asset_key] = entries
    if not entries:
        return
    unique_targets = set(e["target_address"] for e in entries)
    if current_amount >= HEAVY_TRADE_THRESHOLD:
        pass
    elif len(unique_targets) >= 2:
        pass
    elif len(unique_targets) == 1:
        addr = list(unique_targets)[0]
        if now_ts - LAST_SEND_TIME.get((addr, asset_key), 0) < BUFFER_TTL:
            return
    title_cn = entries[0].get("title_cn", "未知标的")
    if len(unique_targets) >= 2:
        msg = _format_resonance_report(entries, title_cn)
    else:
        msg = _format_single_summary(entries, title_cn)
    send_tg_msg(msg)
    for e in entries:
        LAST_SEND_TIME[(e["target_address"], asset_key)] = now_ts
    if asset_key in TRADE_BUFFER:
        del TRADE_BUFFER[asset_key]

def flush_stale_buffers():
    now = time.time()
    for asset_key in list(TRADE_BUFFER.keys()):
        entries = TRADE_BUFFER.get(asset_key, [])
        entries = [e for e in entries if now - e.get("ts", 0) <= BUFFER_TTL]
        if not entries:
            if asset_key in TRADE_BUFFER:
                del TRADE_BUFFER[asset_key]
            continue
        oldest = min(e.get("ts", 0) for e in entries)
        if now - oldest >= BUFFER_TTL:
            unique_targets = set(e["target_address"] for e in entries)
            title_cn = entries[0].get("title_cn", "未知标的")
            if len(unique_targets) >= 2:
                msg = _format_resonance_report(entries, title_cn)
            else:
                msg = _format_single_summary(entries, title_cn)
            send_tg_msg(msg)
            for e in entries:
                LAST_SEND_TIME[(e["target_address"], asset_key)] = now
            del TRADE_BUFFER[asset_key]

def get_audit_data(target_address, target_asset_id, current_trade_amount, trade_title=None, condition_id=None, outcome=None):
    """按 asset_id 及可选 conditionId+outcome 在 positions 中查仓位并合并，与主页一致。"""
    target_address = str(target_address or "").strip().lower()
    url = f"https://data-api.polymarket.com/positions?user={target_address}&limit=500"
    cache_key = f"{target_address}_{target_asset_id}"
    try:
        resp = requests.get(url, timeout=5)
        if resp.status_code != 200:
            cached_value = LOCAL_AUDIT_CACHE.get(cache_key, 0)
            return "未知", max(current_trade_amount, cached_value), "", None, None, False
        data = resp.json()
        if data is None:
            cached_value = LOCAL_AUDIT_CACHE.get(cache_key, 0)
            return "未知", max(current_trade_amount, cached_value), "", None, None, False
        if isinstance(data, dict):
            positions = data.get("data", [])
        elif isinstance(data, list):
            positions = data
        else:
            positions = []
        if not isinstance(positions, list):
            cached_value = LOCAL_AUDIT_CACHE.get(cache_key, 0)
            return "未知", max(current_trade_amount, cached_value), "", None, None, False
        total_by_asset = 0.0
        total_by_market = 0.0
        match_date = "未知"
        exact_found = False
        avg_price_exact = None
        _aid = (str(target_asset_id or "").strip().lower())
        _cid = (str(condition_id or "").strip().lower()) if condition_id else ""
        _out = (str(outcome or "").strip().upper()) if outcome else ""
        for pos in positions:
            if not isinstance(pos, dict):
                continue
            if pos.get('redeemable') is True:
                continue
            size = float(pos.get('size', 0))
            cost_price = float(pos.get('avgPrice', 0))
            initial_val = pos.get('initialValue')
            if initial_val is not None:
                try:
                    add_val = float(initial_val)
                except (TypeError, ValueError):
                    add_val = size * cost_price
            else:
                add_val = size * cost_price
            pos_asset = str(pos.get("asset") or pos.get("assetId") or "").strip().lower()
            if _aid and pos_asset == _aid:
                exact_found = True
                total_by_asset += add_val
                if avg_price_exact is None and cost_price > 0:
                    avg_price_exact = cost_price
                if match_date == "未知" and 'market' in pos and isinstance(pos['market'], dict):
                    end_ts = pos['market'].get('endDate')
                    if end_ts:
                        match_date = end_ts.split("T")[0]
            if _cid and _out:
                pcid = str(pos.get("conditionId") or "").strip().lower()
                pout = str(pos.get("outcome") or "").strip().upper()
                if pcid == _cid and pout == _out:
                    total_by_market += add_val
                    if match_date == "未知" and 'market' in pos and isinstance(pos['market'], dict):
                        end_ts = pos['market'].get('endDate')
                        if end_ts:
                            match_date = end_ts.split("T")[0]
        total_invested = max(total_by_asset, total_by_market) if (_cid and _out) else total_by_asset
        if total_invested > 0:
            exact_found = True
        if not exact_found:
            total_invested = current_trade_amount
        else:
            total_invested = max(total_invested, current_trade_amount)
        cached_value = LOCAL_AUDIT_CACHE.get(cache_key, 0)
        total_invested = max(total_invested, cached_value)
        spread_warning = ""
        best_bid, best_ask = get_market_bid_ask(target_asset_id)
        cur_price = None
        if best_bid is not None and best_ask is not None and best_bid > 0:
            mid = (best_bid + best_ask) / 2.0
            if mid > 0:
                cur_price = mid
                spread_pct = (best_ask - best_bid) / mid * 100.0
                # 仅当价差真正巨大且仓位有意义时才提示，避免每条都显示
                if spread_pct > SPREAD_WARNING_PCT and total_invested >= SPREAD_WARNING_MIN_POSITION:
                    spread_warning = SPREAD_WARNING_MSG
        return match_date, total_invested, spread_warning, avg_price_exact, cur_price, exact_found
    except Exception:
        cached_value = LOCAL_AUDIT_CACHE.get(cache_key, 0)
        return "未知", max(current_trade_amount, cached_value), "", None, None, False

def scan_top_holdings(target_config):
    if not isinstance(target_config, dict):
        return []
    target_address = str(target_config.get('address', '') or '').strip().lower()
    if not target_address:
        return []
    url = f"https://data-api.polymarket.com/positions?user={target_address}&limit=500"
    try:
        resp = requests.get(url, timeout=5)
        if resp.status_code != 200:
            return []
        data = resp.json()
        if data is None:
            return []
        if isinstance(data, dict):
            positions = data.get("data", [])
        elif isinstance(data, list):
            positions = data
        else:
            positions = []
        if not isinstance(positions, list):
            return []
        # 按 (conditionId, outcome) 合并同一市场同一方向，金额与主页一致；优先用 initialValue
        merged = {}
        for pos in positions:
            if not isinstance(pos, dict):
                continue
            try:
                if pos.get('redeemable') is True:
                    continue
                cur_price = pos.get('curPrice')
                if cur_price is not None:
                    cur_price_float = float(cur_price)
                    if cur_price_float >= 0.99 or cur_price_float <= 0.01:
                        continue
                size = float(pos.get('size', 0))
                avg_price = float(pos.get('avgPrice', 0))
                # 优先用 API 的 initialValue（与主页一致），否则用 size*avgPrice
                initial_val = pos.get('initialValue')
                if initial_val is not None:
                    try:
                        total_invested = float(initial_val)
                    except (TypeError, ValueError):
                        total_invested = size * avg_price
                else:
                    total_invested = size * avg_price
                if size < 1 or total_invested < 10:
                    continue
                title = pos.get('title', 'Unknown')
                if not title:
                    title = 'Unknown'
                title_cn = translate_text(title)
                date_str = pos.get('endDate', 'Future')
                if date_str and 'T' in str(date_str):
                    date_str = str(date_str).split('T')[0]
                else:
                    date_str = str(date_str)[:10] if date_str else '未知'
                outcome = pos.get('outcome', '-')
                outcome_cn = translate_text(outcome)
                # 合并键：conditionId 规范化，outcome 统一大写，避免同一条被拆成多行
                cid = pos.get('conditionId')
                if cid is not None:
                    cid = str(cid).strip().lower()
                key = (cid or title, str(outcome).strip().upper() or '-')
                if key not in merged:
                    merged[key] = {
                        'title': title_cn,
                        'outcome': outcome_cn,
                        'outcome_raw': str(outcome).strip(),  # 原文，用于在标题中替换为 outcome_cn 以与「押」一致
                        'amount': 0.0,
                        'end_date': date_str
                    }
                merged[key]['amount'] += total_invested
            except Exception:
                continue
        holdings = list(merged.values())
        holdings.sort(key=lambda x: x['amount'], reverse=True)
        return holdings[:15]
    except Exception:
        return []

def format_msg(target_name, holdings, max_items=15):
    if not holdings:
        return f"<b>🏆 {target_name} 重仓前15名：</b>\n", [], 0
    sorted_holdings = sorted(holdings, key=lambda x: x.get("amount", 0), reverse=True)
    top = sorted_holdings[:max_items]
    rest = len(sorted_holdings) - max_items
    if top:
        max_name_len = max(len(h.get("title", "")) for h in top)
    else:
        max_name_len = 20
    lines = []
    for i, holding in enumerate(top, 1):
        date_str = holding.get("end_date") or "未知"
        title = holding.get("title", "")
        outcome = holding.get("outcome", "-")
        outcome_raw = holding.get("outcome_raw", "")
        # 前面与后面一致：标题里若含选项原文，替换为与「押」相同的翻译
        if outcome_raw and outcome_raw != outcome:
            title = title.replace(outcome_raw, outcome)
        amount = holding["amount"]
        line = f"{i:2d}. [{date_str}] {title:<{max_name_len + 2}} | 押: {outcome} | ${amount:>10,.0f}"
        lines.append(line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))
    if rest > 0:
        lines.append(f"📋 余下 {rest} 项持仓")
    code_block = "<pre>\n" + "\n".join(lines) + "\n</pre>"
    title_line = f"\n\n<b>🏆 {target_name} 重仓前15名：</b>\n{code_block}"
    return title_line, [], rest

def get_strict_id(item, target_address):
    """生成活动唯一 id，用于去重。同一笔交易在不同响应中必须得到相同 id。"""
    if not isinstance(item, dict):
        return f"UNK_{id(item)}"
    target_address = str(target_address or "")[:10]
    tx_hash = str(item.get('transactionHash', '')).strip().lower()
    if tx_hash and tx_hash != 'none':
        return f"TX_{tx_hash}"
    ts_raw = float(item.get('timestamp', 0))
    # API 可能返回秒或毫秒，统一为秒，避免同一笔在两次请求中 id 不一致
    ts = int(ts_raw // 1000 if ts_raw > 1e12 else ts_raw)
    asset = str(item.get('asset', ''))
    size_val = float(item.get('size', 0))
    size_str = "{:.2f}".format(size_val)
    return f"SIG_{ts}_{asset}_{size_str}_{target_address}"

def parse_trade(item, target_config, is_history=False):
    try:
        if not isinstance(item, dict) or not isinstance(target_config, dict):
            return None, None, None, None
        target_address = str(target_config.get('address', '') or '').strip().lower()
        target_name = target_config.get('name', 'Unknown')
        if not target_address:
            return None, None, None, None
        # V87.2 逻辑 A：黑名单物理剔除（静默，不产生任何电报）
        if str(target_name).strip() in BLACKLIST_ACCOUNTS:
            return None, None, None, None
        # 跳过 REDEEM 类型（结算后的赎回操作，不是交易）
        activity_type = str(item.get('type', '')).upper()
        if activity_type == "REDEEM":
            return None, None, None, None
        amount = float(item.get('usdcSize', 0) or 0)
        if amount == 0:
            amount = float(item.get('size', 0) or 0) * float(item.get('price', 0) or 0)
        if amount < MIN_AMOUNT_PROCESS:
            return None, None, None, None
        eid = get_strict_id(item, target_address)
        title = item.get('title') or ''
        if not title:
            market = item.get('market')
            if isinstance(market, dict):
                title = market.get('question', 'Unknown Market')
            else:
                title = 'Unknown Market'
        title = _sanitize_outcome_or_title(title, max_len=500, fallback="Unknown Market")
        is_spread_bet = is_spread(title)
        title_cn = translate_text(title)
        # 让分盘标题中 Spread 常被机翻成「传播」，统一去掉歧义
        if is_spread_bet and title_cn.lstrip().startswith("传播"):
            title_cn = title_cn.replace("传播", "", 1).strip() or title_cn  # 让分盘与胜负盘同一套报警规则，仅用于展示区分
        match_date = item.get('endDate') or ''
        if not match_date:
            market = item.get('market')
            if isinstance(market, dict):
                match_date = market.get('endDate', '未知')
            else:
                match_date = '未知'
        if match_date and 'T' in str(match_date):
            match_date = str(match_date).split('T')[0]
        else:
            match_date = str(match_date)[:10] if match_date else '未知'
        outcome = item.get('outcome') or '-'
        outcome = _sanitize_outcome_or_title(outcome, max_len=100, fallback="-")
        outcome_cn = translate_text(outcome)
        side_raw = str(item.get('side') or 'TRADE').upper()
        if 'BUY' in side_raw or side_raw == 'YES' or side_raw == 'TRUE':
            side = "Buy"
        elif 'SELL' in side_raw or side_raw == 'NO' or side_raw == 'FALSE':
            side = "Sell"
        else:
            side = "Trade"
        asset_id = item.get('asset')
        condition_id = item.get('conditionId') or (item.get('market') or {}).get('conditionId') if isinstance(item.get('market'), dict) else None
        price = float(item.get('price') or 0)
        odds_str = f"{price:.2f} -> {1/price:.1f}x" if price > 0 else "0.00"
        audit_date, total_pos, spread_warning, avg_price, cur_price, exact_found = get_audit_data(target_address, asset_id, amount, trade_title=title, condition_id=condition_id, outcome=outcome)
        # 若活动项无结束日期但 API 持仓有，用 API 的
        if audit_date != "未知" and (not match_date or match_date == "未知"):
            match_date = audit_date
        keywords = _title_keywords(title)
        asset_key = get_asset_key(title, asset_id)
        cache_key = f"{target_address}_{asset_id}"
        
        # V87.4 余额累计器：追踪同一标的的 BUY/SELL，计算剩余存量持仓
        if cache_key not in POSITION_BALANCE_TRACKER:
            POSITION_BALANCE_TRACKER[cache_key] = {"total_bought": 0, "total_sold": 0, "net_position": 0}
        tracker = POSITION_BALANCE_TRACKER[cache_key]
        # 卖出前持仓必须在更新 tracker 之前计算，否则第二笔卖出时会把「本笔」误当「卖出前」（如已卖光 remaining=0）
        remaining_before_this_sell = (tracker["total_bought"] - tracker["total_sold"]) if side == "Sell" else 0
        if side == "Buy":
            tracker["total_bought"] += amount
        elif side == "Sell":
            tracker["total_sold"] += amount
        tracker["net_position"] = tracker["total_bought"] - tracker["total_sold"]
        remaining_position = max(0, tracker["net_position"])  # 剩余存量持仓（不能为负）
        total_volume = tracker["total_bought"] + tracker["total_sold"]  # 总成交量（买+卖）
        
        # V87.4：卖出时显式打印剩余总持仓
        if side == "Sell":
            print(f"  📊 [余额累计器] 该标的卖出后持仓：${remaining_position:,.2f} (买入总计: ${tracker['total_bought']:,.2f}, 卖出总计: ${tracker['total_sold']:,.2f})")
        
        # V87.2 逻辑 B：红色撤退警报（SELL 且金额 >= 阈值 → 最高优先级 TG）+ V87.4 余额累计器
        red_retreat_msg = ""
        liquidation_warning = ""
        if side == "Sell" and amount >= SELL_ALERT_THRESHOLD:
            _title_cn = ("让分盘 " if is_spread_bet else "") + title_cn
            _outcome_cn = outcome_cn
            # 该标的持仓：卖出前取 API 推断与 tracker 推断的较大值，避免 API 滞后/归零时误显示为全平
            pos_before_sell = max(amount, max(0.0, remaining_before_this_sell))
            if exact_found and total_pos is not None:
                pos_before_sell = max(pos_before_sell, total_pos + amount)
            pos_after_sell = max(0.0, pos_before_sell - amount)
            
            # V87.4 置顶报警标题：第一行强制为红色撤退警报
            alert_title = "🚨🚨🚨 [红色撤退警报]"
            
            # V87.4：底线逻辑 - 如果剩余持仓低于总买入的 10%，强制置顶提示
            if tracker["total_bought"] > 0 and remaining_position < tracker["total_bought"] * 0.1:
                liquidation_warning = "\n⚠️ <b>鲸鱼已实质清仓，准备撤单！</b>"
            
            audit_note = "⚠️ 审计提示：目标正在减仓兑现，请密切关注水位波动，防止流动性踩踏。"
            red_retreat_msg = (
                f"{alert_title}\n\n"
                f"🎯 目标: {target_name}\n"
                f"📦 标的: {_title_cn}\n"
                f"📊 方向: {_outcome_cn} (Sell)\n"
                f"💵 🔴 本笔卖出: ${amount:,.2f}\n"
                f"💰 该标的持仓(卖出前): ${pos_before_sell:,.2f}\n"
                f"💰 该标的持仓(卖出后): ${pos_after_sell:,.2f}\n\n"
                f"{audit_note}"
            )
            if liquidation_warning:
                red_retreat_msg += liquidation_warning
        
        # 累计总持仓以 API 为准：get_audit_data 返回的已是该 asset 当前仓位，不再加本笔 amount，否则与主页重复累加
        LOCAL_AUDIT_CACHE[cache_key] = max(LOCAL_AUDIT_CACHE.get(cache_key, 0), total_pos)
        # 卖出时用「卖出前/卖出后」实际持仓算档位，避免用 API 的 total_pos（多为卖出后）导致 prev_pos 为负、误报 Lv.3
        if side == "Sell":
            _pos_before = max(amount, max(0.0, remaining_before_this_sell))
            if exact_found and total_pos is not None:
                _pos_before = max(_pos_before, total_pos + amount)
            _pos_after = max(0.0, _pos_before - amount)
            prev_pos = _pos_before
            pos_for_curr_level = _pos_after
        else:
            prev_pos = total_pos - amount
            pos_for_curr_level = total_pos if side == "Buy" else total_pos
        profile = WHALE_PROFILES.get(target_name, DEFAULT_PROFILE)
        Lv1, Lv2, Lv3 = profile["Lv1"], profile["Lv2"], profile["Lv3"]
        prev_level = 3 if prev_pos >= Lv3 else (2 if prev_pos >= Lv2 else (1 if prev_pos >= Lv1 else 0))
        curr_level = 3 if pos_for_curr_level >= Lv3 else (2 if pos_for_curr_level >= Lv2 else (1 if pos_for_curr_level >= Lv1 else 0))
        milestone_warning = ""
        milestone_icon_override = None
        if prev_pos < 15000 and pos_for_curr_level >= 15000:
            milestone_warning = f"\n🚀 <b>里程碑突破:</b> 总持仓首次站上 $15,000！"
            milestone_icon_override = "🚨"
        if curr_level > prev_level:
            milestone_warning = f"\n☢️ <b>巨鲸警报:</b> 持仓突破 Lv.{curr_level} (${[Lv1, Lv2, Lv3][curr_level - 1]:,})！"
            milestone_icon_override = "🚨"
        if amount > 15000:
            icon = "🚨"
            title_prefix = "[重仓出击] "
        else:
            if amount >= WARN_LEVEL_2:
                icon = "☢️"
            elif amount >= WARN_LEVEL_1:
                icon = "🚨"
            else:
                icon = "⚡"
            title_prefix = ""
        if milestone_icon_override:
            icon = milestone_icon_override
        level = curr_level
        risk_warning = ""
        if level >= 1 and not milestone_warning:
            thresh = [Lv1, Lv2, Lv3][level - 1]
            risk_warning = f"\n⚠️ <b>风险预警:</b> 持仓已突破 Lv.{level} (${thresh:,}+)"
        advice_action = ""
        if curr_level >= 3:
            advice_action = ADVICE_LV3
        elif curr_level >= 2:
            advice_action = ADVICE_LV2
        stop_loss_alert = ""
        if avg_price and cur_price and avg_price > 0 and cur_price < avg_price * STOP_LOSS_DROP_RATIO:
            stop_loss_alert = STOP_LOSS_ALERT
        title_display = ("让分盘 " if is_spread_bet else "") + f"{title_prefix}{title_cn}"
        # 标的与交易方向一致：标题里的选项原文替换为与「交易方向」相同的翻译（如 Falcons -> 猎鹰队）
        outcome_raw_str = str(outcome).strip()
        if outcome_raw_str and outcome_cn and outcome_raw_str != outcome_cn:
            title_display = title_display.replace(outcome_raw_str, outcome_cn)
        # 卖出时：该标的持仓卖出前取 tracker 与 API 推断的较大值，卖出后 = 卖出前 - 本笔（与档位共用 _pos_before/_pos_after）
        if side == "Sell":
            pos_before_sell = _pos_before
            pos_after_sell = _pos_after
            code_body = (
                f"🎯 目标: {target_name}\n"
                f"📊 交易方向: {outcome_cn}\n"
                f"📦 标的: {title_display}\n"
                f"📈 赔率: {odds_str}\n"
                f"💵 🔴 本笔卖出: ${amount:,.2f}\n"
                f"💰 该标的持仓(卖出前): ${pos_before_sell:,.2f}\n"
                f"💰 该标的持仓(卖出后): ${pos_after_sell:,.2f}\n"
                f"⏳ 结束时间: {match_date}"
            )
        else:
            benbi_label = "🟢 本笔买入" if side == "Buy" else "⚪ 本笔交易"
            # 买入时累计总持仓 = API 与本地 tracker 取大值，避免 API 未及时更新时显示偏小
            cumulative_display = max(total_pos or 0, remaining_position)
            code_body = (
                f"🎯 目标: {target_name}\n"
                f"📊 交易方向: {outcome_cn}\n"
                f"📦 标的: {title_display}\n"
                f"📈 赔率: {odds_str}\n"
                f"💵 {benbi_label}: ${amount:,.2f}\n"
                f"💰 累计总持仓: ${cumulative_display:,.2f}\n"
                f"⏳ 结束时间: {match_date}"
            )
        escaped_body = code_body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")
        msg = ""
        if stop_loss_alert:
            msg += stop_loss_alert
        msg += f"{icon} <b>CCC 审计战报</b>\n<pre>\n{escaped_body}\n</pre>"
        if risk_warning or milestone_warning:
            msg += risk_warning + milestone_warning
        divergence_warning = ""
        divergence_priority = ""
        main_assault_msg = ""
        guardrail_silent = False
        advice_action_final = advice_action
        if not is_history and target_name == "DrPufferfish" and price > 0:
            external_prob = get_external_win_prob(asset_id, title)
            if external_prob is not None:
                divergence = abs(price - external_prob)
                if divergence > DIVERGENCE_EXTREME_THRESHOLD:
                    if price > external_prob:
                        divergence_warning = "\n" + DIVERGENCE_WARNING_LAG
                        advice_action_final = ""
                    else:
                        divergence_priority = "\n" + DIVERGENCE_PRIORITY_KILL
            if amount < GUARDRAIL_SMALL_TRADE and is_injury_freeze_active(title):
                guardrail_silent = True
            if is_injury_freeze_active(title):
                advice_action_final = ""
            elif amount >= MAIN_ASSAULT_THRESHOLD and _title_has_whitelist_team(title):
                if external_prob is None or (external_prob is not None and abs(price - external_prob) <= DIVERGENCE_NORMAL_THRESHOLD):
                    main_assault_msg = "\n" + MAIN_ASSAULT_MSG
        if divergence_priority:
            msg += divergence_priority
        if divergence_warning:
            msg += divergence_warning
        if advice_action_final:
            msg += advice_action_final
        if spread_warning:
            msg += spread_warning
        cross_platform_warning = ""
        if not is_history and asset_key:
            now_ts = time.time()
            entry = WHALE_IMPACT_CACHE.get(asset_key)
            if entry and (now_ts - entry.get("ts", 0)) <= WHALE_IMPACT_WINDOW:
                old_price = entry.get("price") or 0
                if old_price > 0 and price > 0:
                    change_pct = abs(price - old_price) / old_price
                    if change_pct >= ODDS_CHANGE_PCT:
                        cross_platform_warning = CROSS_PLATFORM_WARNING_1 + CROSS_PLATFORM_WARNING_2
            if amount >= WHALE_IMPACT_THRESHOLD:
                WHALE_IMPACT_CACHE[asset_key] = {"ts": now_ts, "price": price, "amount": amount}
        if cross_platform_warning:
            msg += cross_platform_warning
        if main_assault_msg:
            msg += main_assault_msg
        # V87.2：红色撤退时置顶发送，覆盖为最高优先级消息
        if red_retreat_msg:
            msg = red_retreat_msg
            should_alert = True
        else:
            # 控制台：本笔≥1000 或 里程碑 都显示 🔥；电报：仅里程碑与红色撤退发送
            should_alert = ((amount >= ALERT_THRESHOLD) or bool(milestone_warning)) and not guardrail_silent
        send_telegram = bool(red_retreat_msg) or bool(milestone_warning)  # 仅红色撤退或里程碑发到电报
        buffer_data = None
        silent_info = None
        if not is_history:
            # 检查是否有持仓：如果交易金额较大但当前持仓为0或很小，发送无持仓通知
            no_position_alert = None
            if amount >= ALERT_THRESHOLD and total_pos < MIN_AMOUNT_PROCESS:
                no_position_alert = (
                    f"⚠️ <b>[无持仓提醒]</b>\n\n"
                    f"🎯 目标: {target_name}\n"
                    f"📦 标的: {title_display}\n"
                    f"📊 交易方向: {outcome_cn} ({side})\n"
                    f"💵 本笔金额: ${amount:,.2f}\n"
                    f"💰 当前持仓: 无持仓（${total_pos:,.2f}）\n"
                    f"⏳ 结束时间: {match_date}\n\n"
                    f"📌 <b>提示：</b> 检测到交易但当前无持仓，可能已全部卖出或结算。"
                )
            
            if should_alert:
                # 买入时写入 buffer 的 total_pos 用 API 与 tracker 取大，与电报「累计总持仓」一致
                total_pos_for_buffer = max(total_pos or 0, remaining_position) if side == "Buy" else total_pos
                buffer_data = {
                    "target_name": target_name,
                    "target_address": target_address,
                    "amount": amount,
                    "total_pos": total_pos_for_buffer,
                    "total_volume": total_volume,
                    "remaining_position": remaining_position,
                    "remaining_before_sell": remaining_before_this_sell if side == "Sell" else None,
                    "title_cn": title_cn,
                    "title_display": title_display,
                    "odds_str": odds_str,
                    "match_date": match_date,
                    "icon": icon,
                    "risk_warning": risk_warning,
                    "milestone_warning": milestone_warning,
                    "advice_action": advice_action_final,
                    "stop_loss_alert": stop_loss_alert,
                    "spread_warning": spread_warning,
                    "cross_platform_warning": cross_platform_warning,
                    "divergence_warning": divergence_warning,
                    "divergence_priority": divergence_priority,
                    "main_assault_msg": main_assault_msg,
                    "asset_key": asset_key,
                    "ts": time.time(),
                    "side": side,
                    "outcome_cn": outcome_cn,
                    "is_spread": is_spread_bet,
                    "no_position_alert": no_position_alert,  # 添加无持仓提醒
                    "send_telegram": send_telegram,  # 仅红色撤退或里程碑时 True，本笔≥1000 不发电报
                }
            else:
                silent_info = {
                    "target_name": target_name,
                    "amount": amount,
                    "total_pos": total_pos,
                    "total_volume": total_volume,
                    "remaining_position": remaining_position,
                    "title_cn": title_cn,
                    "outcome_cn": outcome_cn,
                    "outcome": outcome,
                    "side": side,
                    "is_spread": is_spread_bet,
                }
        return msg, eid, buffer_data, silent_info
    except Exception:
        return None, None, None, None

def main():
    processed_ids = {}
    if not isinstance(TARGETS, list) or len(TARGETS) == 0:
        print("错误: TARGETS 未配置或为空")
        return
    for t in TARGETS:
        if not isinstance(t, dict) or not t.get('address'):
            continue
        addr = str(t['address']).strip().lower()
        name = str(t.get('name', '')).strip()
        if name in BLACKLIST_ACCOUNTS or addr in BLACKLIST_ADDRESSES:
            continue
        processed_ids[addr] = set()
    if not processed_ids:
        print("错误: 无有效监控目标")
        return
    print("\n--------------------------------")
    print("   🇧🇷 CCC WHALE HUNTER V87.4")
    print("   🤖 巨鲸活动监控 | 电报报警 | 余额累计器")
    print("--------------------------------\n")
    print("--- CCC V87.4 启动成功 ---\n")
    
    # 初始化每个目标的上次扫描时间；重仓前15名每小时推送的上次发送时间
    last_scan_time = {}
    last_top15_send_time = 0
    for target in TARGETS:
        if isinstance(target, dict) and target.get('address'):
            target_name = target.get('name', 'Unknown')
            last_scan_time[target_name] = 0  # 0表示首次运行，立即扫描
    
    first_run = True
    if first_run:
        global INIT_PHASE
        INIT_PHASE = True
        try:
            total_init_count = 0
            all_top_holdings = {}
            for target in TARGETS:
                if not isinstance(target, dict) or not target.get('address'):
                    continue
                target_name = target.get('name', 'Unknown')
                target_address = str(target['address']).strip().lower()
                if target_name in BLACKLIST_ACCOUNTS or target_address in BLACKLIST_ADDRESSES:
                    continue
                print(f"\n🔍 初始化目标: {target_name} ({target_address[:10]}...)")
                items = fetch_activity(target_address)
                new_count = 0
                if items and isinstance(items, list):
                    for item in reversed(items):
                        if not isinstance(item, dict):
                            continue
                        temp_id = get_strict_id(item, target_address)
                        if temp_id in processed_ids.get(target_address, set()):
                            continue
                        pid_set = processed_ids.get(target_address)
                        if pid_set is not None:
                            pid_set.add(temp_id)
                            if len(pid_set) > 1000:
                                pid_set.clear()
                        new_count += 1
                total_init_count += new_count
                print(f"   ✅ {target_name}: 缓存了 {new_count} 条历史指纹")
                top_holdings = scan_top_holdings(target)
                all_top_holdings[target_name] = top_holdings if top_holdings else []
            print(f"\n✅ 初始化完成 (总计缓存了 {total_init_count} 条历史指纹)")
            print("🤫 静默监控中，等待新鱼上钩...\n")
            for target_name, top_holdings in all_top_holdings.items():
                if top_holdings:
                    print(f"\n🏆 {target_name} 当前持仓:")
                    max_title_len = max(len(h.get("title", "")) for h in top_holdings[:10]) if top_holdings[:10] else 20
                    for i, holding in enumerate(top_holdings[:10], 1):
                        date_str = holding.get("end_date") or "未知"
                        title = holding.get("title", "")
                        outcome = holding.get("outcome", "-")
                        outcome_raw = holding.get("outcome_raw", "")
                        if outcome_raw and outcome_raw != outcome:
                            title = title.replace(outcome_raw, outcome)
                        amount = holding["amount"]
                        print(f"{i:2d}. [{date_str}] {title:<{max_title_len + 2}} | 押: {outcome} | ${amount:,.2f}")
            now_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            tg_msg = (
                f"🇧🇷 <b>CCC 猎鲸系统上线</b>\n"
                f"✅ <b>状态:</b> 在线监控中\n"
                f"🎯 <b>监控目标数:</b> {len(TARGETS)}\n"
                f"⏰ <b>时间:</b> {now_time}\n"
                f"🗑️ <b>已过滤历史数据:</b> {total_init_count} 条"
            )
            for target_name, top_holdings in all_top_holdings.items():
                if top_holdings:
                    total_amount = sum(h.get("amount", 0) for h in top_holdings)
                    title_line, _, rest_count = format_msg(target_name, top_holdings, max_items=15)
                    tg_msg += f"\n💰 <b>{target_name} 总金额:</b> ${total_amount:,.2f}"
                    tg_msg += title_line
                    if rest_count > 0:
                        tg_msg += f"\n<pre>\n📋 余下 {rest_count} 项持仓\n</pre>"
                else:
                    # 如果没有持仓，发送无持仓通知
                    tg_msg += f"\n💰 <b>{target_name} 总金额:</b> $0.00"
                    tg_msg += f"\n\n<b>🏆 {target_name} 重仓前15名：</b>\n"
                    tg_msg += f"<pre>\n当前无持仓\n</pre>"
            send_tg_msg(tg_msg)
        finally:
            INIT_PHASE = False
            # 无论启动电报是否发送成功，都记录时间，避免主循环首轮误触每小时推送
            last_top15_send_time = time.time()
        first_run = False
    while True:
        try:
            now_ts = time.time()
            if now_ts - last_top15_send_time >= 3600:
                all_top_holdings_h = {}
                for target in TARGETS:
                    if not isinstance(target, dict) or not target.get('address'):
                        continue
                    target_name = target.get('name', 'Unknown')
                    target_address = str(target['address']).strip().lower()
                    if target_name in BLACKLIST_ACCOUNTS or target_address in BLACKLIST_ADDRESSES:
                        continue
                    top_holdings = scan_top_holdings(target)
                    all_top_holdings_h[target_name] = top_holdings if top_holdings else []
                now_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                tg_msg = f"🕐 <b>重仓前15名（每小时推送）</b>\n⏰ <b>时间:</b> {now_time}\n"
                for target_name, top_holdings in all_top_holdings_h.items():
                    if top_holdings:
                        total_amount = sum(h.get("amount", 0) for h in top_holdings)
                        title_line, _, rest_count = format_msg(target_name, top_holdings, max_items=15)
                        tg_msg += f"\n💰 <b>{target_name} 总金额:</b> ${total_amount:,.2f}"
                        tg_msg += title_line
                        if rest_count > 0:
                            tg_msg += f"\n<pre>\n📋 余下 {rest_count} 项持仓\n</pre>"
                    else:
                        tg_msg += f"\n💰 <b>{target_name} 总金额:</b> $0.00"
                        tg_msg += f"\n\n<b>🏆 {target_name} 重仓前15名：</b>\n"
                        tg_msg += f"<pre>\n当前无持仓\n</pre>"
                send_tg_msg(tg_msg)
                last_top15_send_time = time.time()
                # 体育大户每小时推送（60 标的、每事件 6 个）
                try:
                    from sports_detector import build_sports_whale_report
                    sports_report = build_sports_whale_report(
                        top_markets=60,
                        markets_per_event=6,
                        max_days=7,
                        min_amount=100000,
                        max_entries=15,
                        max_bets_per_addr=5,
                    )
                    if sports_report:
                        send_tg_msg(sports_report)
                except Exception:
                    pass
            flush_stale_buffers()
            for team, status in check_news_flash():
                alert_msg = f"🚨 <b>[战地情报隔离]</b> 检测到关键球员动态！标的：{team}，状态：{status}。"
                send_tg_msg(alert_msg)
            for target in TARGETS:
                if not isinstance(target, dict) or not target.get('address'):
                    continue
                target_name = target.get('name', 'Unknown')
                target_address = str(target['address']).strip().lower()
                if target_name in BLACKLIST_ACCOUNTS or target_address in BLACKLIST_ADDRESSES:
                    continue
                
                # 检查是否需要跳过本次扫描（根据目标扫描间隔）
                current_time = time.time()
                scan_interval = TARGET_SCAN_INTERVALS.get(target_name, DEFAULT_SCAN_INTERVAL)
                last_scan = last_scan_time.get(target_name, 0)
                
                if current_time - last_scan < scan_interval:
                    # 未到扫描时间，跳过（静默跳过，不输出提示）
                    continue
                
                # 更新上次扫描时间
                last_scan_time[target_name] = current_time
                
                items = fetch_activity(target_address)
                total_fetched = len(items) if items and isinstance(items, list) else 0
                if not items or not isinstance(items, list):
                    ts_w = datetime.datetime.now().strftime("%H:%M:%S")
                    print(f"[{ts_w}] ⚠️ {target_name}: 未拉取到活动 (API 返回空或非列表)")
                if items and isinstance(items, list):
                    new_count = 0
                    new_seen = 0  # 本轮新见的条数（未在 processed_ids 中）
                    for item in reversed(items):  # 每条 activity 均解析（含让分盘），报警与否由 parse_trade 内规则决定
                        if not isinstance(item, dict):
                            continue
                        temp_id = get_strict_id(item, target_address)
                        if temp_id in processed_ids.get(target_address, set()):
                            continue
                        msg, eid, buffer_data, silent_info = parse_trade(item, target, is_history=False)
                        # 不论是否解析成功都标记为已处理，避免同一笔每轮重复处理或阻塞新笔
                        pid_set = processed_ids.get(target_address)
                        if pid_set is not None:
                            pid_set.add(temp_id)
                            if len(pid_set) > 1000:
                                pid_set.clear()
                        if eid:
                            if buffer_data:
                                ak = buffer_data["asset_key"]
                                if buffer_data.get("send_telegram"):
                                    TRADE_BUFFER.setdefault(ak, []).append(buffer_data)
                                    try_flush_buffer(ak, buffer_data["amount"], time.time())
                            did_show = False
                            try:
                                ts = datetime.datetime.now().strftime("%H:%M:%S")
                                if buffer_data:
                                    amount = buffer_data["amount"]
                                    total_pos = buffer_data["total_pos"]
                                    side = buffer_data.get("side") or "Trade"
                                    outcome_cn = buffer_data.get("outcome_cn") or "-"
                                    print(f"\n[{ts}] 🔥 [{target_name}] {side} {outcome_cn} | ${amount:,.2f} | 累计: ${total_pos:,.2f}")
                                    did_show = True
                                elif silent_info:
                                    s = silent_info
                                    tag = "让分盘 " if s.get("is_spread") else ""
                                    title_cn = s.get("title_cn") or "未知标的"
                                    out = s.get("outcome_cn", s.get("outcome", "-"))
                                    out_str = str(out).lower()
                                    is_buy = (s.get("side") == "Buy") or ("yes" in out_str or "买入" in str(out))
                                    amt = s.get("amount", 0)
                                    if s.get("side") == "Sell":
                                        print(f"\n[{ts}] ⚠️ [小额不报警·卖出] [{s['target_name']}] {tag}{title_cn} 卖出 {out}仓位 | 本笔: ${amt:,.2f} | 该标的持仓: ${s['total_pos']:,.2f}")
                                        did_show = True
                                    elif is_buy and amt >= 100:
                                        print(f"\n[{ts}] 📋 [小额不报警·买入] [{s['target_name']}] {tag}{title_cn} 买入 {out}仓位 | 本笔: ${amt:,.2f} | 该标的持仓: ${s['total_pos']:,.2f}")
                                        did_show = True
                                    elif not is_buy:
                                        print(f"\n[{ts}] 📋 [小额不报警·交易] [{s['target_name']}] {tag}{title_cn} {s.get('side', 'Trade')} {out} | 本笔: ${amt:,.2f} | 该标的持仓: ${s['total_pos']:,.2f}")
                                        did_show = True
                            except Exception:
                                print(f"\n[新交易] [{target_name}] 解析打印出错")
                            if did_show:
                                new_seen += 1
                            new_count += 1
                ts = datetime.datetime.now().strftime("%H:%M:%S")
                if items and isinstance(items, list):
                    print(f"[{ts}] 🔍 已扫描: {target_name} | 拉取 {total_fetched} 条，新见 {new_seen} 条")
                else:
                    print(f"[{ts}] 🔍 已扫描: {target_name} | 地址: {target_address[:10]}...")
            time.sleep(30)
        except KeyboardInterrupt:
            print("\n行动结束。")
            break
        except Exception as e:
            print(f"\n⚠️ 扫描循环异常: {e}")
            traceback.print_exc()
            time.sleep(30)

# 链上影子监控与链上库存看板已移除，SHADOW_MONITOR_ENABLED 保持 False
SHADOW_MONITOR_ENABLED = False

if __name__ == "__main__":
    print("V87.4 逻辑加载完成：余额累计器与电报报警已激活。")
    send_tg_msg("🚀 V87.4 启动成功，余额累计器与电报报警已就绪。")
    main()
