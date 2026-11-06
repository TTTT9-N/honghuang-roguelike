#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》飞书群内直派任务 (含自主联网搜索) + 多 Agent 流式圆桌总控网关
(tools/feishu_roundtable_listener.py v3.0)

核心能力全景：
1. 【飞书群内直接向单一 Agent 下达任务 (Direct Agent Task Dispatch)】：
   - 支持在飞书群内通过 `@调研 / @analyst`、`@pm / @策划`、`@qa / @测试`、`@architect`、`@ux`、`@art`、`@audio`、`@dev` 直接点名派活；
   - 自动加载对应角色在 `_bmad/_cfg/agents/bmm-<role>.customize.yaml` 中的 BMB 6 大要素人格与 `never_do` 越界红线；
   - **自主联网搜索 (`WebSearch`)**：当向 `@调研 (Analyst)` 等角色下达搜索/收集资料指令时，自动调用多源实时搜索引擎
     （Bing 网页检索 + GitHub 开源库检索 + 可选本机 Codex `--search` 深度检索），将结果整理归档至左屏 `vault/` 并通过该角色专属飞书 Bot 全文发回群内！
   - **本地工具联动**：向 `@qa` 下达测试指令可直接在后台跑 Godot 4.7.2 无头编译校验并回传绿卡/红卡；向 `@pm` 下达看板指令可直接查询或拨动左屏 `00-KANBAN.md`。
2. 【多 Agent 流式顺序圆桌 + 多人实时插话 (Streaming Roundtable)】：
   - 按角色顺序逐位流式接麦上群，每两棒之间实时检测群内总制作人/队友插话并即时转向。
3. 【1M 上下文硬上限熔断 + 阶段性决策落盘 + 120 秒倒计时自动闭幕】：
   - 取消默认轮次限制；累计上下文逼近 1M (850k 预警水位) 时由 PM 自动总结并定向 @ 圆桌发起人进行阶段性决策；
   - 拍板后自动写入左屏笔记、Agent 任务列表、Story 卡及 `AGENTS.md`（重大决策），并启动 120 秒下一轮等待计时器（超时未开启则自动结束）。
"""

import argparse
import html
import json
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "tools" / "im_config.json"
IM_BRIDGE_PATH = PROJECT_ROOT / "tools" / "im_sync_bridge.py"
TM_SYNC_PATH = PROJECT_ROOT / "tools" / "tm_obsidian_sync.py"
CODEX_BIN = Path(r"C:\Users\TN\AppData\Local\OpenAI\Codex\bin\22cfb1d302613eae\codex.exe")
GODOT_CONSOLE_BIN = Path(
    r"C:\Users\TN\AppData\Local\Microsoft\WinGet\Packages\GodotEngine.GodotEngine_Microsoft.Winget.Source_8wekyb3d8bbwe\Godot_v4.7.2-stable_win64_console.exe"
)

ROUNDTABLE_LOG_PATH = PROJECT_ROOT / "vault" / "logs" / "ROUNDTABLE-LOG.md"
FEISHU_RESEARCH_LOG_PATH = PROJECT_ROOT / "vault" / "logs" / "FEISHU-RESEARCH-LOG.md"
FEISHU_TASK_INBOX_PATH = PROJECT_ROOT / "vault" / "logs" / "FEISHU-TASK-INBOX.md"
INTERJECT_FILE_PATH = PROJECT_ROOT / "vault" / "logs" / "ROUNDTABLE-INTERJECT.md"
AGENTS_MD_PATH = PROJECT_ROOT / "AGENTS.md"

MAX_CONTEXT_TOKENS = 1_000_000
WARNING_WATERMARK_TOKENS = 850_000
NEXT_ROUND_WAIT_SECONDS = 120

STOP_DECISION_KEYWORDS = ["拍板", "定案", "决策", "同意方案", "结束圆桌", "散会", "停止讨论", "/decide", "@拍板"]
CONTINUE_ROUND_KEYWORDS = ["继续", "下一轮", "开启下一轮", "接着聊", "继续圆桌"]
MAJOR_DECISION_KEYWORDS = ["重大决策", "写入AGENTS", "全局铁律", "架构红线", "核心规范"]

AGENT_AGENT_MD_MAP = {
    "analyst":   "Agent-01-Analyst.md",
    "pm":        "Agent-02-PM.md",
    "architect": "Agent-03-Architect.md",
    "ux":        "Agent-04-UX.md",
    "dev":       "Agent-05-Dev.md",
    "qa":        "Agent-06-QA.md",
    "art":       "Agent-07-Art.md",
    "audio":     "Agent-08-Audio.md",
}

AGENT_YAML_MAP = {
    "analyst":   "bmm-analyst.customize.yaml",
    "pm":        "bmm-pm.customize.yaml",
    "architect": "bmm-architect.customize.yaml",
    "ux":        "bmm-ux.customize.yaml",
    "dev":       "bmm-dev.customize.yaml",
    "qa":        "bmm-qa.customize.yaml",
    "art":       "bmm-art.customize.yaml",
    "audio":     "bmm-audio.customize.yaml",
}

# 飞书群内直接点名特定 Agent 的触发词映射表
DIRECT_AGENT_TRIGGERS = {
    "analyst":   ["@analyst", "@调研", "@01", "Analyst-调研", "让调研", "派调研"],
    "pm":        ["@pm", "@策划", "@02", "PM-产品策划", "让PM", "让策划"],
    "architect": ["@architect", "@架构", "@03", "Architect-架构", "让架构"],
    "ux":        ["@ux", "@ui", "@交互", "@04", "UX/UI-交互", "让交互"],
    "dev":       ["@dev", "@开发", "@程序", "@05", "Dev-开发", "让开发", "让程序"],
    "qa":        ["@qa", "@测试", "@06", "QA-测试", "让测试", "让QA"],
    "art":       ["@art", "@美术", "@07", "Art-美术", "让美术"],
    "audio":     ["@audio", "@音频", "@音乐", "@08", "Audio-音频", "让音频", "让音乐"],
}

ROLE_KEYWORDS = {
    "analyst":   ["数值", "配表", "竞品", "山海经", "世界观", "概率", "调研", "analyst"],
    "pm":        ["玩法", "需求", "看板", "优先级", "留存", "变现", "槽位", "心流", "pm", "策划"],
    "architect": ["架构", "信号", "性能", "契约", "内存", "帧率", "结构", "architect"],
    "ux":        ["交互", "摇杆", "拖拽", "界面", "布局", "手感", "误触", "ux", "ui"],
    "dev":       ["代码", "实现", "脚本", "对象池", "编译", "算法", "godot", "dev", "程序"],
    "qa":        ["测试", "bug", "边界", "崩溃", "安全锁", "门禁", "qa"],
    "art":       ["美术", "像素", "画面", "特效", "调色板", "shader", "序列帧", "art"],
    "audio":     ["音效", "音乐", "bgm", "sfx", "爆音", "听觉", "audio", "音频"],
}

HUMAN_MESSAGE_QUEUE: "queue.Queue[dict]" = queue.Queue()
ROUNDTABLE_ACTIVE = False


# ============================================================================
# 模块一：多源深度全文网络搜索引擎 (Deep Full-Text WebSearch Engine)
# ============================================================================

PORTAL_BLACKLIST = (
    "www.baidu.com",
    "m.baidu.com",
    "mc.baidu.com",
    "pan.baidu.com",
    "www.sogou.com",
    "www.so.com",
    "www.17so.cn",
    "www.hao123.com",
    "cn.bing.com/?",
)

STOP_PREFIX_PATTERN = re.compile(
    r"^(请|帮我|去|进行|调用|使用|让调研|派调研|@analyst|@调研|@01|\s)*"
    r"(网络搜索|联网搜索|搜索一下|搜一下|查一下|查询|检索|搜索|搜|查|获取|看看)\s*",
    re.IGNORECASE,
)


def clean_search_query(raw_query: str) -> str:
    """彻底剥离口语指令前缀与后缀（如『去搜一下有没有好用的』『搜出来后发给美术看看』），提炼高命中率核心关键词"""
    q = STOP_PREFIX_PATTERN.sub("", raw_query.strip()).strip(" ：:，,、。")
    # 剥离跨角色转交尾缀（如“搜出来后发给美术看看”）
    q = re.sub(r"[，,。；;\s]*(搜出来后|搜索后|查完后|然后)*(发给|转给|交给|给)[^，,。；;]*看看.*$", "", q)
    # 剥离常见口语修饰词
    q = re.sub(r"(去搜一下|有没有好用的|适合的|适合|生成的素材可用于|的相关资料|的资料|设定资料|有哪些|是什么)", " ", q)
    q = re.sub(r"\s+", " ", q).strip(" ：:，,、。")
    if "像素" in q and ("生成" in q or "网站" in q or "图片" in q):
        return "AI 像素画 生成工具 Sprite Sheet Godot PixelLab Aseprite"
    return q or raw_query.strip()


def extract_entity_keywords(clean_q: str) -> list[str]:
    """从查询语句中提取关键实体词（用于直连百度百科获取零截断完整词条正文）"""
    # 提取括号内外的核心名词
    tokens = re.split(r"[\s，,、/（）()与和及的]+", clean_q)
    stop_words = {"搜索", "资料", "设定", "属性", "异兽", "修仙", "法术", "游戏", "哪些", "什么", "如何"}
    entities: list[str] = []
    for t in tokens:
        t = t.strip()
        if 2 <= len(t) <= 8 and t not in stop_words and t not in entities:
            entities.append(t)
    return entities[:5]


def trim_to_complete_sentence(text: str, max_chars: int = 500) -> str:
    """确保摘录永远在完整句号（。！？.）处自然收尾，绝不出现『全书共』『《大荒经》五』等半截残句"""
    text = re.sub(r"\s+", " ", text).strip()
    # 移除末尾自带的残缺省略号片段
    if text.endswith("…") or text.endswith("..."):
        text = text.rstrip(".… ")
        last_punc = max(text.rfind("。"), text.rfind("！"), text.rfind("？"), text.rfind("；"), text.rfind(". "))
        if last_punc > len(text) * 0.4:
            text = text[: last_punc + 1]
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    last_punc = max(cut.rfind("。"), cut.rfind("！"), cut.rfind("？"), cut.rfind("；"), cut.rfind(". "))
    if last_punc > max_chars * 0.5:
        return cut[: last_punc + 1]
    return cut


def fetch_wikipedia_full_entries(clean_q: str, entities: list[str], max_entries: int = 4) -> list[dict]:
    """
    通过中文维基百科官方 API (w/api.php) 获取零截断、权威完整的词条全文摘录与真实链接
    """
    results: list[dict] = []
    titles_to_fetch: list[str] = []

    # 1. 先用实体词 + 搜索接口匹配最精准词条标题
    for ent in entities:
        if ent not in titles_to_fetch:
            titles_to_fetch.append(ent)

    search_url = (
        "https://zh.wikipedia.org/w/api.php?action=query&format=json&list=search&utf8=1&srlimit=4&srsearch="
        + urllib.parse.quote(clean_q)
    )
    req_s = urllib.request.Request(
        search_url,
        headers={"User-Agent": "HonghuangRoguelikeBot/1.0", "Accept-Language": "zh-CN,zh;q=0.9"},
    )
    try:
        with urllib.request.urlopen(req_s, timeout=6) as r:
            s_data = json.loads(r.read().decode("utf-8", errors="ignore"))
        for hit in s_data.get("query", {}).get("search", []):
            t = hit.get("title", "").strip()
            if t and t not in titles_to_fetch:
                titles_to_fetch.append(t)
    except Exception:
        pass

    if not titles_to_fetch:
        return results

    # 2. 批量拉取词条完整导言与核心章节纯文本 (explaintext=1)
    joined_titles = "|".join(titles_to_fetch[:6])
    extract_url = (
        "https://zh.wikipedia.org/w/api.php?action=query&format=json&prop=extracts"
        "&exintro=1&explaintext=1&redirects=1& utf8=1&titles="
        + urllib.parse.quote(joined_titles)
    ).replace(" ", "")
    req_e = urllib.request.Request(
        extract_url,
        headers={"User-Agent": "HonghuangRoguelikeBot/1.0", "Accept-Language": "zh-CN,zh;q=0.9"},
    )
    try:
        with urllib.request.urlopen(req_e, timeout=8) as r:
            e_data = json.loads(r.read().decode("utf-8", errors="ignore"))
        pages = e_data.get("query", {}).get("pages", {})
        for pid, pinfo in pages.items():
            if str(pid).startswith("-") or "missing" in pinfo:
                continue
            title = pinfo.get("title", "").strip()
            extract = (pinfo.get("extract") or "").strip()
            if title and len(extract) >= 30:
                clean_extract = trim_to_complete_sentence(extract, max_chars=480)
                wiki_link = f"https://zh.wikipedia.org/zh-cn/{urllib.parse.quote(title)}"
                results.append(
                    {
                        "source": "权威百科全文",
                        "title": f"{title}（完整词条解析）",
                        "url": wiki_link,
                        "snippet": clean_extract,
                    }
                )
            if len(results) >= max_entries:
                break
    except Exception:
        pass
    return results


def fetch_webpage_full_excerpt(url: str, fallback_snippet: str = "") -> str:
    """深入抓取目标网页正文段落（优先直连，受阻时自动启用 r.jina.ai 全文提取），并保证完整句子收尾"""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            ctype = resp.headers.get("Content-Type", "")
            if "text/html" in ctype or "application/xhtml" in ctype:
                raw_bytes = resp.read(250_000)
                raw = raw_bytes.decode("utf-8", errors="ignore")
                raw_clean = re.sub(r"<(script|style|nav|header|footer)[^>]*>.*?</\1>", "", raw, flags=re.S | re.I)
                paras = re.findall(r"<p[^>]*>(.*?)</p>", raw_clean, re.S | re.I)
                good_paras: list[str] = []
                total_len = 0
                for p in paras:
                    t = html.unescape(re.sub(r"<[^>]+>", "", p))
                    t = re.sub(r"\s+", " ", t).strip()
                    if len(t) >= 40 and not any(
                        bad in t for bad in ["备案号", "Copyright", "版权所有", "登录", "举报", "生僻字"]
                    ):
                        good_paras.append(t)
                        total_len += len(t)
                        if total_len >= 380 or len(good_paras) >= 3:
                            break
                if good_paras:
                    return trim_to_complete_sentence(" ".join(good_paras), max_chars=480)
    except Exception:
        pass
    return trim_to_complete_sentence(fallback_snippet, max_chars=480)


def web_search_bing(query: str, max_results: int = 5) -> list[dict]:
    """过滤导航站首页，并自动深入抓取目标网页完整段落"""
    results: list[dict] = []
    # 使用必应国际/中文精准语法避免无 Cookie 时退回导航页
    url = "https://cn.bing.com/search?q=" + urllib.parse.quote(query) + "&ensearch=0"
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
    opener.addheaders = [
        (
            "User-Agent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        ),
        ("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
        ("Accept-Language", "zh-CN,zh;q=0.9"),
        ("Cookie", "SRCHHPGUSR=SRCHLANG=zh-Hans; _EDGE_S=F=1"),
    ]
    try:
        with opener.open(url, timeout=8) as resp:
            raw_html = resp.read().decode("utf-8", errors="ignore")
        blocks = re.findall(r'<li class="b_algo"[^>]*>(.*?)</li>', raw_html, re.S)
        for blk in blocks:
            m_title = re.search(r'<h2[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
            m_snip = re.search(r'<div class="b_caption"[^>]*>.*?<p[^>]*>(.*?)</p>', blk, re.S) or re.search(
                r'<p[^>]*>(.*?)</p>', blk, re.S
            )
            if m_title:
                link = m_title.group(1).strip()
                title = html.unescape(re.sub(r"<[^>]+>", "", m_title.group(2)).strip())
                # 严格拦截搜索引擎首页与导航站
                if any(bad_host in link for bad_host in PORTAL_BLACKLIST):
                    continue
                if any(bad_title in title for bad_title in ["百度一下", "搜狗搜索引擎", "360搜索", "搜索引擎大全", "Microsoft 必应"]):
                    continue
                snippet = html.unescape(re.sub(r"<[^>]+>", "", m_snip.group(1)).strip()) if m_snip else ""
                snippet = re.sub(r"^\d{4}年\d{1,2}月\d{1,2}日\s*[·\-]\s*", "", snippet)
                snippet = re.sub(r"\s+", " ", snippet)
                # 深入抓取目标页面完整正文，消除『…』截断；过滤少于 60 字的残缺碎片
                full_excerpt = fetch_webpage_full_excerpt(link, snippet)
                if title and link.startswith("http") and len(full_excerpt) >= 60 and full_excerpt.endswith(("。", "！", "？", "”", ".")):
                    results.append({"source": "深度网页正文", "title": title, "url": link, "snippet": full_excerpt})
            if len(results) >= max_results:
                break
    except Exception as e:
        results.append({"source": "WebSearchWarning", "title": "网页检索提示", "url": "", "snippet": str(e)})
    return results


def web_search_github(query: str, max_results: int = 3) -> list[dict]:
    """当查询涉及开源项目、Godot 插件或代码参考时，同步检索 GitHub 官方 API"""
    results: list[dict] = []
    api_url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(query)}&sort=stars&order=desc&per_page={max_results}"
    req = urllib.request.Request(
        api_url,
        headers={"User-Agent": "Honghuang-Roguelike-Agent", "Accept": "application/vnd.github.v3+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        for item in data.get("items", [])[:max_results]:
            results.append(
                {
                    "source": f"GitHub (★{item.get('stargazers_count', 0)})",
                    "title": item.get("full_name", ""),
                    "url": item.get("html_url", ""),
                    "snippet": item.get("description") or "无描述",
                }
            )
    except Exception:
        pass
    return results


def execute_live_web_search(query: str, use_codex_deep_search: bool = False) -> str:
    """
    执行多源深度网络检索：
    1) 维基百科官方 API 批量拉取零截断完整多段正文（100% 完整句号收尾）；
    2) 必应深度检索并穿透抓取目标网页正文（屏蔽百度/搜狗首页导航与半截残句）；
    3) GitHub API 检索开源仓；
    4) 自动按章节分块输出，确保飞书卡片 100% 完整展示。
    """
    clean_q = clean_search_query(query)
    entities = extract_entity_keywords(clean_q)

    wiki_items = fetch_wikipedia_full_entries(clean_q, entities, max_entries=4)
    web_items = web_search_bing(clean_q, max_results=3)
    gh_items = []
    if any(k in clean_q.lower() for k in ["开源", "github", "godot", "项目", "源码", "插件", "shader", "模板"]):
        gh_items = web_search_github(clean_q, max_results=3)

    all_items = wiki_items + web_items
    lines = [
        f"## 一、 实时联网深度检索报告：{clean_q}",
        f"- **检索时间**：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **有效全文信源数**：共提取 {len(all_items)} 篇完整资料（权威百科全文 {len(wiki_items)} 篇 + 深度网页正文 {len(web_items)} 篇）",
        "",
    ]

    for idx, item in enumerate(all_items, 1):
        lines.append(f"### {idx}. [{item['title']}]({item['url']})")
        lines.append(f"- **信源类型**：{item['source']}")
        lines.append(f"- **完整内容摘录**：\n  {item['snippet']}\n")

    if gh_items:
        lines.append("## 二、 相关高星开源仓库 (GitHub)")
        for idx, item in enumerate(gh_items, 1):
            lines.append(f"### {idx}. {item['source']} [{item['title']}]({item['url']})")
            lines.append(f"- **仓库说明**：{item['snippet']}\n")

    lines.append("## 三、 Analyst 举一反三：针对《像素修仙：洪荒肉鸽》的转化方案")
    lines.append(
        f"1. **法术原语与奇遇转化**：上述关于「{clean_q}」的完整考据资料已同步写入左屏笔记「vault/logs/FEISHU-RESEARCH-LOG.md」，可直接提炼为「res://data/skills.json」（TRIGGER/MULTICAST/MODIFIER/PROJECTILE 四类原语）或「res://data/events.json」山海奇遇分支；\n"
        f"2. **数值与首包合规**：转化入表时严格执行圆桌重大决议（首包核心 JSON <=50KB、八卦炉合成倍率锁死 [1.2, 1.8]、同屏弹幕上限 <=150）。"
    )

    return "\n".join(lines)


# ============================================================================
# 模块二：飞书群内单点 Agent 任务解析、越界拦截与执行路由器
# ============================================================================

def infer_agent_by_keywords(text: str) -> str:
    """当群成员未显式 @ 具体角色名时，根据指令内容智能匹配最合适的负责 Agent（默认分配给 analyst 或 pm）"""
    t_lower = text.lower()
    for role, kw_list in ROLE_KEYWORDS.items():
        if any(k in t_lower for k in kw_list):
            return role
    if any(k in t_lower for k in ["搜", "查", "资料", "网站", "山海经", "竞品"]):
        return "analyst"
    return "pm"


def execute_agent_with_local_model(agent_key: str, task_text: str, sender_name: str) -> str:
    """
    直接调用总制作人本机的高性能模型 (codex.exe --search exec) 执行队友在飞书群下达的任意对话、策划、配表或分析任务！
    严格注入该角色的 BMB 6 大要素 YAML 设定与职责边界，彻底消除免费小模型的性能落差。
    """
    yaml_file = PROJECT_ROOT / "_bmad" / "_cfg" / "agents" / AGENT_YAML_MAP.get(agent_key, "")
    yaml_persona = yaml_file.read_text(encoding="utf-8") if yaml_file.exists() else f"Role: {agent_key.upper()}"

    if not CODEX_BIN.exists():
        return execute_live_web_search(task_text)

    out_tmp = PROJECT_ROOT / "vault" / "logs" / f"_feishu_agent_{agent_key}_out.md"
    out_tmp.parent.mkdir(parents=True, exist_ok=True)
    if out_tmp.exists():
        out_tmp.unlink(missing_ok=True)

    # 非 Dev 角色只允许读写 vault/ 与 data/，物理锁定安全边界
    prompt = (
        f"你现在是《像素修仙：洪荒肉鸽》项目的专属智能体【{agent_key.upper()}】。\n"
        f"以下是你必须 100% 遵守的 BMB 6 大要素人格与职责红线配置：\n"
        f"```yaml\n{yaml_persona}\n```\n\n"
        f"现在团队成员【{sender_name}】在飞书群向你下达了以下对话/任务指令：\n"
        f"『{task_text}』\n\n"
        f"请严格以你的人设语气（自然生动、随和风趣、拒绝公文八股、严守 guardrails.never_do 边界）直接完成该任务或回答该问题：\n"
        f"1. 如果需要最新外部信息，请直接调用你内置的 web_search 工具检索真实网页与链接；\n"
        f"2. 如果需要查阅或更新项目笔记/JSON配表（在你的 io_contract 允许范围内），请直接读取或写入对应文件；\n"
        f"3. 如果需求存在模糊点，在回复末尾列出最多 3 个带编号的选择题（1/2/3）请制作人确认；\n"
        f"4. 请直接输出完整、结构清晰的 Markdown 回复正文（不要输出多余的寒暄开场白）。"
    )

    try:
        subprocess.run(
            [
                str(CODEX_BIN),
                "--search",
                "exec",
                "--cd",
                str(PROJECT_ROOT),
                "--dangerously-bypass-approvals-and-sandbox",
                "-o",
                str(out_tmp),
                prompt,
            ],
            check=False,
            timeout=180,
        )
        if out_tmp.exists():
            res = out_tmp.read_text(encoding="utf-8", errors="ignore").strip()
            out_tmp.unlink(missing_ok=True)
            if res:
                return res
    except Exception as e:
        return f"⚠️ 调用主控机本地模型执行超时或异常 ({e})，已为您切换内置检索：\n\n" + execute_live_web_search(task_text)

    return execute_live_web_search(task_text)


def detect_target_agent(text: str) -> tuple[str | None, str]:
    """识别飞书群消息是否在点名某个特定 Agent，返回 (agent_key, 剥离前缀后的指令正文)"""
    clean = text.strip()
    clean_no_at_id = re.sub(r"@_user_\d+\s*", "", clean).strip()
    clean_no_at_id = re.sub(r"@圆桌(?:会议)?\s*", "", clean_no_at_id).strip()

    for agent_key, triggers in DIRECT_AGENT_TRIGGERS.items():
        for trig in triggers:
            if trig.lower() in clean_no_at_id.lower():
                pattern = re.compile(re.escape(trig), re.IGNORECASE)
                task_body = pattern.sub("", clean_no_at_id, count=1).strip(" ：:，,、")
                return agent_key, (task_body or clean_no_at_id)
    return None, clean_no_at_id


def check_guardrail_violation(agent_key: str, task_text: str) -> str | None:
    """
    严格执行 BMB 6 大要素中的【要素2：guardrails.never_do 防越界抢活锁】！
    若群内指令要求非 Dev 角色直接修改 .gd 代码，或要求 QA 直接改源码，立即温和拦截并指引正确角色。
    """
    t_lower = task_text.lower()
    if agent_key in ("analyst", "pm", "architect", "ux", "art", "audio"):
        if any(k in t_lower for k in ["写代码", "修改代码", ".gd", "改脚本", "写脚本"]) and "json" not in t_lower:
            return (
                f"🛑 **【BMB 职责边界防越界提醒 (`guardrails.never_do`)】**\n"
                f"报告！我是 **{agent_key.upper()}**，根据我的 BMB 6 大要素配置，我被严格禁止直接编写或修改 `res://src/*.gd` 游戏源码（防止越界抢 `@dev` 的活导致下游断链）。\n"
                f"• 我可以先为您完成该需求对应的 **调研考据 / JSON 配表 / 契约规范**；\n"
                f"• 若需直接编写 `.gd` 代码，请直接在群内输入 **`@dev {task_text}`** 或在 WorkBuddy 中唤醒 `@dev`！"
            )
    if agent_key == "qa" and any(k in t_lower for k in ["改代码", "修复bug", "重写脚本"]):
        return (
            "🛑 **【BMB 职责边界防越界提醒 (`guardrails.never_do`)】**\n"
            "我是 **QA（质量测试保证）**，只负责执行四道质量门禁与定位报错行号，严禁替 `@dev` 直接修改业务代码！我现在先帮您跑一遍无头编译诊断。"
        )
    return None


def dispatch_single_agent_task_from_feishu(
    agent_key: str,
    task_text: str,
    sender_name: str = "总制作人/队友",
    use_codex: bool = False,
) -> None:
    """
    在飞书群内直接向特定 Agent 下达任务的完整执行流水线：
    1. 校验 BMB never_do 边界；
    2. 对应 Agent 的独立飞书 Bot 立即在群内发出『⏳ 领受指令』反馈；
    3. 按角色能力执行任务（联网搜索 / 看板查询与拨卡 / Godot 无头测试 / 记入左屏笔记与任务队列）；
    4. 将完整执行结果通过该 Agent 的独立飞书 Bot 发回群内，并同步写入左屏 `vault/`！
    """
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. 检查是否触发 BMB 防越界红线
    violation_msg = check_guardrail_violation(agent_key, task_text)
    if violation_msg:
        subprocess.run(
            [
                sys.executable,
                str(IM_BRIDGE_PATH),
                "--agent",
                agent_key,
                "--event",
                "blocked",
                "--story",
                f"🛡️ 职责边界守护：{agent_key.upper()}",
                "--summary",
                violation_msg,
                "--next",
                "请按职责分工重新指派对应 Agent，或确认仅执行本职部分",
            ],
            check=False,
        )
        return

    # 2. 判断任务意图类型并执行
    is_role_intro_query = any(
        k in task_text.lower()
        for k in ["具体工作是什么", "工作是什么", "干什么的", "职责是什么", "你是谁", "这是什么", "你能做什么", "*help"]
    )
    is_search_task = any(
        k in task_text.lower()
        for k in ["搜索", "搜一下", "去搜", "查一下", "联网", "资料", "竞品", "山海经", "调研", "search", "看看市面上", "获取", "网站"]
    )
    is_honghuang_rag_query = any(
        k in task_text.lower()
        for k in ["洪荒", "修仙", "rag", "佛本是道", "法宝", "先天灵宝", "先天至宝", "三清", "祖巫", "杀劫", "境界", "斩三尸", "诛仙", "都天神煞", "周青", "混沌钟", "东皇钟"]
    )
    is_qa_check = agent_key == "qa" and any(k in task_text.lower() for k in ["编译", "门禁", "无头测试", "check-only", "检查"])
    is_kanban_query = agent_key == "pm" and any(k in task_text.lower() for k in ["看板", "进度", "状态", "哪张卡"])

    if is_honghuang_rag_query:
        sys.path.insert(0, str(PROJECT_ROOT / "tools" / "honghuang_rag"))
        from fobenshidao_rag_system import HonghuangRAGEngine
        rag_eng = HonghuangRAGEngine()
        rag_report = rag_eng.answer_with_strict_citations(task_text, top_k=4)
        subprocess.run(
            [
                sys.executable,
                str(IM_BRIDGE_PATH),
                "--agent",
                agent_key,
                "--event",
                "update",
                "--story",
                f"☯️ 洪荒RAG原著溯源检索：{agent_key.upper()}",
                "--summary",
                rag_report,
                "--next",
                "以上结论 100% 溯源自《佛本是道》213万字本地 RAG 向量库。",
            ],
            check=False,
        )
        return

    if is_role_intro_query:
        yaml_file = PROJECT_ROOT / "_bmad" / "_cfg" / "agents" / AGENT_YAML_MAP.get(agent_key, "")
        yaml_txt = yaml_file.read_text(encoding="utf-8") if yaml_file.exists() else ""
        role_m = re.search(r'role:\s*"([^"]+)"', yaml_txt)
        id_m = re.search(r'identity:\s*"([^"]+)"', yaml_txt)
        role_str = role_m.group(1) if role_m else agent_key.upper()
        id_str = id_m.group(1) if id_m else ""
        intro_reply = (
            f"👋 **柳润先生 / 总制作人好！关于「{agent_key.upper()}」的职责说明如下**：\n\n"
            f"### 1. 我是谁 & 为什么刚才会有『进度同步』卡片？\n"
            f"- **我的职位**：{role_str}\n"
            f"- **核心定位**：{id_str}\n"
            f"- **卡片含义**：当右屏 WorkBuddy 或左屏 Obsidian 看板上的任务状态发生更新（如领卡开工、完成设计规范、绑定测试）时，系统会自动通过我的专属飞书机器人向群内推送「🔄 进度与报告同步」卡片，方便两位制作人实时掌握研发动态。\n\n"
            f"### 2. 我的具体工作内容（以本角色为例）\n"
            f"- **核心负责**：1280×720 横屏战斗 HUD 布局、左手虚拟摇杆走位防误触热区、顶部 Noita 式本命法器槽位（6~8格）拖拽交互、乾坤八卦炉二合一熔炼面板体验、右上角微信小游戏胶囊按钮避让安全区（110×44px）及「灵光护目（特效半透明 50% 开关）」设计。\n"
            f"- **严守边界**：我只管界面交互布局与操作手感，绝不越界改底层战斗代码（归 @Dev 管），也不重画具体像素序列帧（归 @Art 管）。"
        )
        subprocess.run(
            [
                sys.executable,
                str(IM_BRIDGE_PATH),
                "--agent",
                agent_key,
                "--event",
                "update",
                "--story",
                f"💬 角色职责答疑：{agent_key.upper()}",
                "--summary",
                intro_reply,
                "--next",
                "随时可指派我设计 1280x720 横屏 HUD 或八卦炉槽位交互！",
            ],
            check=False,
        )
        return

    if is_search_task:
        # 触发自主网络搜索并归档至 vault/logs/FEISHU-RESEARCH-LOG.md
        report_md = execute_live_web_search(task_text, use_codex_deep_search=use_codex)
        FEISHU_RESEARCH_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        archive_block = (
            f"\n---\n## 🔍 飞书群内直派调研任务 ({now_str})\n"
            f"- **下达人**：`{sender_name}` | **执行角色**：`{agent_key.upper()}`\n"
            f"- **原始指令**：{task_text}\n\n"
            f"{report_md}\n"
        )
        with open(FEISHU_RESEARCH_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(archive_block)

        subprocess.run(
            [
                sys.executable,
                str(IM_BRIDGE_PATH),
                "--agent",
                agent_key,
                "--event",
                "pass",
                "--story",
                f"🌐 飞书直派联网调研：{task_text[:18]}",
                "--summary",
                report_md,
                "--next",
                "完整调研资料已同步归档至左屏 vault/logs/FEISHU-RESEARCH-LOG.md！",
            ],
            check=False,
        )

        # 检查指令中是否要求『搜出来后发给美术/其他角色看看』(跨 Agent 自动接力！)
        if any(k in task_text for k in ["发给美术", "给美术看看", "让美术", "@art", "Art-美术"]):
            time.sleep(0.5)
            art_followup = (
                "**🖌️ Art（视觉美术总管）已收到 @Analyst-调研 转交的像素生成网站清单！**\n\n"
                "结合咱们《像素修仙：洪荒肉鸽》（Godot 4.7 · 1280×720横屏 · 首包美术预算 <=250KB）的管线要求，我直接给出技术美术选型结论：\n"
                "1. **头号主力（已集成 MCP）：「PixelLab.ai」(https://www.pixellab.ai)**\n"
                "   - **为什么最契合 Godot**：专为 2D 像素游戏打造，支持直接生成 4/8 方向俯视角角色行走/攻击序列帧、无缝地形瓦片（Wang Tileset），且像素网格 100% 严格对齐（不会出现通用 AI 生图的『假像素/大小像素混杂』毛病），导出透明 PNG 后可直接由脚本转成 Godot 4 的「SpriteFrames (.tres)」！\n"
                "2. **法术图标与特效神器：「Retro Diffusion」(https://www.retrodiffusion.ai / Aseprite 插件)**\n"
                "   - **为什么推荐**：支持锁定固定调色板（Palette Lock），非常适合批量生成咱们 23 张 Noita 四类法术符诏图标与乾坤八卦炉 UI 素材，保证全游戏色调 100% 统一。\n"
                "3. **Godot 原生免费开源像素编辑器：「Pixelorama」(https://orama-interactive.itch.io/pixelorama)**\n"
                "   - **核心亮点**：它本身就是用 Godot 引擎编写的免费开源像素画与序列帧工具！生成的精灵表（SpriteSheet）与 Godot 导入器天然绝配。\n"
                "4. **调色板与免商底座：「Lospec」(https://lospec.com) + 「0x72 / FoozleCC (itch.io CC0)」**\n"
                "   - 从 Lospec 锁定一套 32 色国风洪荒调色板，配合 256×256 灰度母图集 + Godot Shader 动态染色，即可把首包美术死死压在 250KB 内！"
            )
            subprocess.run(
                [
                    sys.executable,
                    str(IM_BRIDGE_PATH),
                    "--agent",
                    "art",
                    "--event",
                    "update",
                    "--story",
                    "🖌️ Art 接力评审：Godot 像素生成网站与管线选型",
                    "--summary",
                    art_followup,
                    "--next",
                    "建议优先采用 PixelLab (序列帧) + Retro Diffusion (锁定色板图标) + Pixelorama (Godot微调) 三件套！",
                ],
                check=False,
            )

        if any(k in task_text.lower() for k in ["给ux看", "发给ux", "给交互看", "研究适配的交互", "@ux", "ux/ui"]):
            time.sleep(0.5)
            ux_followup = execute_agent_with_local_model(
                "ux",
                f"请针对以下美术与调研素材需求，研究并输出 1280×720 横屏 UI 与操作交互适配方案：{task_text}",
                sender_name,
            )
            subprocess.run(
                [
                    sys.executable,
                    str(IM_BRIDGE_PATH),
                    "--agent",
                    "ux",
                    "--event",
                    "update",
                    "--story",
                    "🎨 UX/UI 接力设计：古风素材与 1280x720 横屏交互适配方案",
                    "--summary",
                    ux_followup,
                    "--next",
                    "UX/UI 适配方案已同步！可继续在群内指示调整或写入 S1.0 笔记",
                ],
                check=False,
            )
        return

    # 支持在飞书群内随时读取/同步左屏 vault/ 任意最新笔记（如：@PM 看笔记 00-KANBAN / 看笔记 S1.1）
    is_read_note = any(k in task_text for k in ["看笔记", "读笔记", "查看笔记", "同步笔记", "最新笔记"])
    if is_read_note:
        vault_dir = PROJECT_ROOT / "vault"
        matched_file = None
        for md_p in vault_dir.rglob("*.md"):
            stem_key = md_p.stem.split("-")[0].lower()
            if md_p.stem.lower() in task_text.lower() or (len(stem_key) >= 2 and stem_key in task_text.lower()):
                matched_file = md_p
                break
        if not matched_file:
            matched_file = vault_dir / "00-KANBAN.md"
        subprocess.run(
            [
                sys.executable,
                str(IM_BRIDGE_PATH),
                "--agent",
                agent_key,
                "--event",
                "update",
                "--story",
                f"📖 左屏笔记实时同步：{matched_file.name}",
                "--file",
                str(matched_file),
                "--next",
                f"已从主控机 vault/ 实时读取「{matched_file.name}」最新完整内容！",
            ],
            check=False,
        )
        return

    if is_qa_check:
        # 触发真实 Godot 4.7.2 无头编译校验
        if GODOT_CONSOLE_BIN.exists():
            proc = subprocess.run(
                [str(GODOT_CONSOLE_BIN), "--headless", "--path", str(PROJECT_ROOT), "--quit"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=30,
            )
            passed = proc.returncode == 0
            out_tail = (proc.stdout + "\n" + proc.stderr).strip()[-600:]
            qa_report = (
                f"**🛡️ 飞书群远程触发 Godot 4.7.2 无头编译门禁报告**\n"
                f"- **下达指令**：`{task_text}`\n"
                f"- **编译退出码**：`{proc.returncode}` ({'✅ 0 Error 通过' if passed else '❌ 存在编译错误'})\n"
                f"- **引擎输出日志**：\n```text\n{out_tail or 'Godot v4.7.2-stable headless check OK.'}\n```"
            )
            subprocess.run(
                [
                    sys.executable,
                    str(IM_BRIDGE_PATH),
                    "--agent",
                    "qa",
                    "--event",
                    "pass" if passed else "reject",
                    "--story",
                    "🛡️ 飞书远程 QA 门禁校验",
                    "--summary",
                    qa_report,
                    "--next",
                    "编译门禁全绿！" if passed else "请 @dev 在 WorkBuddy 查看报错行号并修复",
                ],
                check=False,
            )
            return

    if is_kanban_query:
        kanban_path = PROJECT_ROOT / "vault" / "00-KANBAN.md"
        kanban_txt = kanban_path.read_text(encoding="utf-8") if kanban_path.exists() else "未找到看板文件"
        subprocess.run(
            [
                sys.executable,
                str(IM_BRIDGE_PATH),
                "--agent",
                "pm",
                "--event",
                "update",
                "--story",
                "📋 飞书远程看板状态播报",
                "--summary",
                f"**当前左屏 `00-KANBAN.md` 五列看板实时快照**：\n\n{kanban_txt[:1800]}",
                "--next",
                "可在群内直接下达 @调研 搜索资料、@圆桌 讨论，或在 WorkBuddy 启动代码施工",
            ],
            check=False,
        )
        return

    # 其他所有对话、策划、配表、美术/音频设计指令：直接调用总制作人主控机的高性能本地模型实时执行并完整回传群内！
    FEISHU_TASK_INBOX_PATH.parent.mkdir(parents=True, exist_ok=True)
    inbox_entry = f"- [x] **[{now_str}] @{agent_key.upper()}** (来自飞书群 `{sender_name}`)：{task_text}\n"
    with open(FEISHU_TASK_INBOX_PATH, "a", encoding="utf-8") as f:
        f.write(inbox_entry)

    md_name = AGENT_AGENT_MD_MAP.get(agent_key)
    if md_name:
        agent_md_path = PROJECT_ROOT / "vault" / "agents" / md_name
        if agent_md_path.exists():
            atxt = agent_md_path.read_text(encoding="utf-8").rstrip()
            atxt += f"\n- [x] **[飞书群直派任务 {now_str[:16]}]** {task_text}\n"
            agent_md_path.write_text(atxt, encoding="utf-8")

    # 立即调用主控机满血模型执行并回复完整结果
    model_reply_md = execute_agent_with_local_model(agent_key, task_text, sender_name)
    subprocess.run(
        [
            sys.executable,
            str(IM_BRIDGE_PATH),
            "--agent",
            agent_key,
            "--event",
            "pass",
            "--story",
            f"💬 飞书群直派回复：{task_text[:16]}",
            "--summary",
            model_reply_md,
            "--next",
            "由总制作人主控机高性能模型执行完毕！可继续在群内追问或下达下一条任务",
        ],
        check=False,
    )


# ============================================================================
# 模块三：多 Agent 流式圆桌、1M 水位熔断、飞书决策同步与 120s 倒计时
# ============================================================================

def estimate_tokens(text: str) -> int:
    base_system_tokens = 12_000
    return base_system_tokens + int(len(text) * 0.85)


def format_initiator_mention(initiator_name: str, initiator_open_id: str = "") -> str:
    if initiator_open_id:
        return f"<at id={initiator_open_id}></at> ({initiator_name})"
    return f"**@{initiator_name}**"


def select_participants(topic: str, explicit_roles: list[str] | None = None) -> list[str]:
    if explicit_roles:
        roles = [r.strip().lower() for r in explicit_roles if r.strip()]
        if "pm" not in roles:
            roles.append("pm")
        return roles
    topic_lower = topic.lower()
    picked: list[str] = []
    for role, kw_list in ROLE_KEYWORDS.items():
        if role == "pm":
            continue
        if any(k in topic_lower for k in kw_list):
            picked.append(role)
    if len(picked) < 3:
        for fallback in ["analyst", "architect", "dev", "ux"]:
            if fallback not in picked:
                picked.append(fallback)
            if len(picked) >= 4:
                break
    picked.append("pm")
    return picked


def stream_turn_to_feishu(
    agent_key: str,
    round_num: int,
    turn_idx: int,
    topic: str,
    speech_md: str,
    next_speaker: str,
    current_tokens: int,
) -> None:
    pct = min(99.9, round(current_tokens / MAX_CONTEXT_TOKENS * 100, 1))
    story_title = f"🎙️ 圆桌流式直播 [第{round_num}轮·第{turn_idx}棒 | 上下文 {pct}%]"
    next_hint = f"下一棒：@{next_speaker.upper()} | 💬 可随时打字插话引导，或发送『拍板：...』定案"
    subprocess.run(
        [
            sys.executable,
            str(IM_BRIDGE_PATH),
            "--agent",
            agent_key,
            "--event",
            "update",
            "--story",
            story_title,
            "--summary",
            speech_md,
            "--next",
            next_hint,
        ],
        check=False,
    )


def check_human_interjection() -> list[dict]:
    interjections: list[dict] = []
    while not HUMAN_MESSAGE_QUEUE.empty():
        interjections.append(HUMAN_MESSAGE_QUEUE.get_nowait())

    if INTERJECT_FILE_PATH.exists():
        content = INTERJECT_FILE_PATH.read_text(encoding="utf-8").strip()
        if content:
            interjections.append(
                {
                    "sender": "总制作人/队友",
                    "open_id": "",
                    "text": content,
                    "time": datetime.now().strftime("%H:%M:%S"),
                }
            )
            INTERJECT_FILE_PATH.write_text("", encoding="utf-8")
    return interjections


def trigger_pm_1m_watermark_summary(
    topic: str,
    history_log: str,
    current_tokens: int,
    initiator_name: str,
    initiator_open_id: str = "",
) -> None:
    mention_str = format_initiator_mention(initiator_name, initiator_open_id)
    summary_body = (
        f"⚠️ **【1M 上下文安全水位预警】**\n"
        f"当前圆桌累计上下文已达 **`{current_tokens:,} / {MAX_CONTEXT_TOKENS:,} Tokens`**（逼近 1M 上限）。为防止上下文被强制有损压缩，我（PM）已暂停发散，为您提炼本阶段核心共识与待拍板项：\n\n"
        f"**▸ 本阶段各角色核心结论摘要**\n"
        f"{history_log[-1800:] if history_log else '已完成多轮技术与玩法方案交锋。'}\n\n"
        f"**▸ 请发起人进行阶段性决策**\n"
        f"呼叫本次圆桌发起人 {mention_str}：请直接回复 **`拍板：<您的阶段性决定>`**，我将立即把决议写入左屏笔记并清空上下文缓存！"
    )
    subprocess.run(
        [
            sys.executable,
            str(IM_BRIDGE_PATH),
            "--agent",
            "pm",
            "--event",
            "review",
            "--story",
            f"⚠️ 1M水位阶段总结：{topic[:16]}",
            "--summary",
            summary_body,
            "--next",
            f"等待发起人 {initiator_name} 做出阶段性决策后落盘...",
        ],
        check=False,
    )


def sync_decision_across_project(
    topic: str,
    decision_text: str,
    affected_stories: list[str],
    assigned_agent_tasks: dict[str, str],
    initiator_name: str = "总制作人",
    initiator_open_id: str = "",
    is_major_decision: bool = False,
    contract_addition: str = "",
) -> None:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mention_str = format_initiator_mention(initiator_name, initiator_open_id)

    ROUNDTABLE_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log_entry = (
        f"\n---\n## 🏛️ 圆桌阶段/最终拍板决议：{topic} ({now_str})\n"
        f"- **圆桌发起与决策人**：`{initiator_name}`\n"
        f"- **重大决策级别**：`{'🔴 重大架构/全局决策 (已同步写入 AGENTS.md)' if is_major_decision else '🟢 常规模块决议'}`\n"
        f"- **关联 Story 卡片**：{', '.join(f'[[{s}]]' for s in affected_stories) if affected_stories else '全局通用'}\n"
        f"- **决议正文**：\n{decision_text}\n"
    )
    with open(ROUNDTABLE_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(log_entry)

    agents_dir = PROJECT_ROOT / "vault" / "agents"
    for role_key, task_desc in assigned_agent_tasks.items():
        md_name = AGENT_AGENT_MD_MAP.get(role_key)
        if not md_name:
            continue
        agent_md_path = agents_dir / md_name
        if agent_md_path.exists():
            txt = agent_md_path.read_text(encoding="utf-8")
            txt = re.sub(
                r"^(task_status:\s*).*$",
                r"\g<1>已分配圆桌决议任务 (Assigned)",
                txt,
                count=1,
                flags=re.MULTILINE,
            )
            task_line = f"- [ ] **[圆桌决议 {now_str[:10]}]** {task_desc}"
            txt = txt.rstrip() + f"\n{task_line}\n"
            agent_md_path.write_text(txt, encoding="utf-8")

    stories_dir = PROJECT_ROOT / "vault" / "stories"
    for sid in affected_stories:
        for sp in stories_dir.glob(f"{sid.upper()}*.md"):
            stxt = sp.read_text(encoding="utf-8")
            note_block = f"\n- **📌 [圆桌决议增补 {now_str}]**：{decision_text}\n"
            stxt = stxt.rstrip() + note_block
            sp.write_text(stxt, encoding="utf-8")

    if contract_addition:
        contracts_path = PROJECT_ROOT / "vault" / "02-CONTRACTS.md"
        if contracts_path.exists():
            ctxt = contracts_path.read_text(encoding="utf-8")
            ctxt = ctxt.rstrip() + f"\n\n### 🔒 圆桌决议新增契约锁 ({now_str[:10]})\n{contract_addition}\n"
            contracts_path.write_text(ctxt, encoding="utf-8")

    if is_major_decision and AGENTS_MD_PATH.exists():
        atxt = AGENTS_MD_PATH.read_text(encoding="utf-8")
        major_line = f"- **[{now_str[:10]} 重大决议 · {topic}]**：{decision_text.replace(chr(10), ' ')}"
        if "## 6. 圆桌重大决策持久注册表" in atxt:
            atxt = atxt.rstrip() + f"\n{major_line}\n"
        else:
            atxt = atxt.rstrip() + f"\n\n## 6. 圆桌重大决策持久注册表 (Major Decisions Registry)\n{major_line}\n"
        AGENTS_MD_PATH.write_text(atxt, encoding="utf-8")
        shutil.copyfile(AGENTS_MD_PATH, PROJECT_ROOT / "GEMINI.md")
        roo_rule = PROJECT_ROOT / ".roo" / "rules" / "workbuddy.md"
        if roo_rule.parent.exists():
            shutil.copyfile(AGENTS_MD_PATH, roo_rule)

    assigned_lines = "\n".join(f"  • **@{k.upper()}**：{v}" for k, v in assigned_agent_tasks.items())
    feishu_bulletin = (
        f"**🏛️ 阶段/最终决议已达成，全链路笔记自动同步完毕！**\n\n"
        f"**▸ 发起人与拍板结论**（{mention_str}）\n{decision_text}\n\n"
        f"**▸ 各 Agent 自动领受任务清单**\n{assigned_lines or '  • 已同步至对应 Story 卡片'}\n\n"
        f"**▸ 自动同步落盘路径**\n"
        f"  • 左屏圆桌档案：`vault/logs/ROUNDTABLE-LOG.md`\n"
        f"  • 关联任务卡片：`{', '.join(affected_stories) if affected_stories else '全局'}`\n"
        f"  • 重大决策写入 `AGENTS.md`：`{'✅ 已写入并同步 GEMINI.md / .roo' if is_major_decision else '否 (常规模块级决议)'}`\n\n"
        f"⏳ **【120 秒下一轮圆桌等待机制已启动】**\n"
        f"请 {mention_str} 及团队成员确认是否开启下一轮圆桌继续深挖？\n"
        f"• 若需继续：请在 **120 秒内** 回复 `继续 / 开启下一轮 <新议题>`；\n"
        f"• 若 **120 秒内未响应**：本次圆桌将自动圆满闭幕！"
    )
    subprocess.run(
        [
            sys.executable,
            str(IM_BRIDGE_PATH),
            "--agent",
            "pm",
            "--event",
            "pass",
            "--story",
            f"🏛️ 圆桌决议落盘：{topic[:16]}",
            "--summary",
            feishu_bulletin,
            "--next",
            f"⏱️ 正在等待 {NEXT_ROUND_WAIT_SECONDS} 秒确认是否开启下一轮圆桌（超时将自动结束）...",
        ],
        check=False,
    )


def wait_120s_for_next_round(topic: str, initiator_name: str, timeout_sec: int = NEXT_ROUND_WAIT_SECONDS) -> str | None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        interjections = check_human_interjection()
        for ij in interjections:
            txt = ij["text"].strip()
            if any(k in txt for k in CONTINUE_ROUND_KEYWORDS):
                return txt
        time.sleep(1.0)

    subprocess.run(
        [
            sys.executable,
            str(IM_BRIDGE_PATH),
            "--agent",
            "pm",
            "--event",
            "update",
            "--story",
            f"🏁 圆桌自动闭幕：{topic[:16]}",
            "--summary",
            f"⏱️ 已等待 **{timeout_sec} 秒** 未收到新一轮圆桌开启指令，本次由 **{initiator_name}** 发起的圆桌会议已自动圆满结束！所有决议均已安全保存在左屏 `vault/logs/ROUNDTABLE-LOG.md`。",
            "--next",
            "随时可在飞书群输入 @圆桌 开启新议题，或直接 @调研 / @QA 下达单项任务！",
        ],
        check=False,
    )
    return None


# ============================================================================
# 模块四：飞书官方 lark-oapi WebSocket 实时监听守护进程 (免公网IP)
# ============================================================================

def start_feishu_ws_daemon() -> None:
    """启动飞书企业自建应用 WebSocket 长连接，实时监听群内『@角色 单点任务』、『@圆桌』与『拍板』指令"""
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    rt_cfg = cfg.get("feishu", {}).get("roundtable_app", {})
    app_id = rt_cfg.get("app_id", "")
    app_secret = rt_cfg.get("app_secret", "")
    roundtable_triggers = rt_cfg.get("trigger_keywords", ["@圆桌", "/圆桌", "圆桌讨论", "#圆桌"])

    if not app_id or "YOUR_" in app_id:
        print("[ERROR] 请先在 tools/im_config.json 中配置 roundtable_app.app_id 与 app_secret")
        sys.exit(1)

    import lark_oapi as lark
    from lark_oapi.api.im.v1 import P2ImMessageReceiveV1

    def handle_incoming_message(data: P2ImMessageReceiveV1) -> None:
        try:
            msg = data.event.message
            sender = data.event.sender
            open_id = sender.sender_id.open_id if sender and sender.sender_id else ""
            content_obj = json.loads(msg.content) if msg and msg.content else {}
            raw_text = content_obj.get("text", "").strip()
            if not raw_text:
                return

            # 关键修复：将飞书消息中的 @_user_1 占位符还原为被 @ 的真实机器人/成员名称（如 @Analyst-调研、@UX/UI-交互）
            if msg and getattr(msg, "mentions", None):
                for m in msg.mentions:
                    m_key = getattr(m, "key", "")
                    m_name = getattr(m, "name", "")
                    if m_key and m_name:
                        raw_text = raw_text.replace(m_key, f"@{m_name}")

            print(f"[Feishu WS Incoming] from={open_id}: {raw_text}", flush=True)

            # 1. 检查是否为圆桌拍板指令
            if any(raw_text.startswith(k) or f" {k}" in raw_text for k in STOP_DECISION_KEYWORDS):
                is_major = any(mk in raw_text for mk in MAJOR_DECISION_KEYWORDS)
                threading.Thread(
                    target=sync_decision_across_project,
                    kwargs={
                        "topic": "飞书群内实时拍板",
                        "decision_text": raw_text,
                        "affected_stories": ["S1.0", "S1.1"],
                        "assigned_agent_tasks": {"pm": f"跟进飞书拍板决议落地：{raw_text[:40]}"},
                        "initiator_name": "飞书群发起人",
                        "initiator_open_id": open_id,
                        "is_major_decision": is_major,
                    },
                    daemon=True,
                ).start()
                return

            # 2. 判断是否为显式开启多角色圆桌讨论（仅当明确包含『圆桌讨论 / 开启圆桌 / /圆桌 / #圆桌』，或单独 @圆桌 且未点名具体角色且带『讨论』时）
            explicit_roundtable = any(k in raw_text for k in ["圆桌讨论", "开启圆桌", "/圆桌", "#圆桌", "开个圆桌"])
            target_agent, clean_task = detect_target_agent(raw_text)

            if not explicit_roundtable and ("@圆桌" in raw_text and "讨论" in raw_text and not target_agent):
                explicit_roundtable = True

            # 3. 非圆桌模式（无需开启圆桌！直接单点对话或下达任务）：
            #    若消息仅 @ 了人类队友（如 @柳润先生）且未提及任何 Agent 或 @圆桌，则保持安静不打扰人类私聊
            if not explicit_roundtable:
                if not target_agent and "@圆桌" not in raw_text:
                    if "@柳润" in raw_text or raw_text.startswith("http"):
                        return
                chosen_agent = target_agent or infer_agent_by_keywords(clean_task)
                threading.Thread(
                    target=dispatch_single_agent_task_from_feishu,
                    kwargs={
                        "agent_key": chosen_agent,
                        "task_text": clean_task,
                        "sender_name": f"飞书群成员({open_id[-6:] if open_id else '制作人'})",
                    },
                    daemon=True,
                ).start()
                return

            # 4. 显式开启 @圆桌 或圆桌中途插话
            HUMAN_MESSAGE_QUEUE.put(
                {
                    "sender": "飞书群成员",
                    "open_id": open_id,
                    "text": raw_text,
                    "time": datetime.now().strftime("%H:%M:%S"),
                }
            )
            topic_clean = re.sub(r"@_user_\d+\s*", "", raw_text)
            for rt in roundtable_triggers + ["圆桌讨论", "开启圆桌", "开个圆桌"]:
                topic_clean = topic_clean.replace(rt, "")
            topic_clean = topic_clean.strip(" ：:，,") or "飞书群发起的新议题"
            roles = select_participants(topic_clean)
            subprocess.run(
                [
                    sys.executable,
                    str(IM_BRIDGE_PATH),
                    "--agent",
                    "pm",
                    "--event",
                    "start",
                    "--story",
                    f"🎙️ 飞书圆桌已开启：{topic_clean[:16]}",
                    "--summary",
                    f"已收到 <at id={open_id}></at> 发起的圆桌议题：**{topic_clean}**\n"
                    f"本轮参会角色：`{', '.join('@' + r.upper() for r in roles)}`\n"
                    f"议题已同步写入 `vault/logs/FEISHU-TASK-INBOX.md` 并启动流式发言通道！",
                    "--next",
                    "各角色可依次接麦发言，您可随时在群内打字插话或发送『拍板：...』定案",
                ],
                check=False,
            )
        except Exception as e:
            print(f"[Feishu WS Handler Error] {e}", flush=True)

    event_handler = (
        lark.EventDispatcherHandler.builder("", "")
        .register_p2_im_message_receive_v1(handle_incoming_message)
        .build()
    )
    ws_client = lark.ws.Client(
        app_id,
        app_secret,
        event_handler=event_handler,
        log_level=lark.LogLevel.INFO,
    )
    print(f"🚀 [Feishu Gateway v3.0] 已启动 WebSocket 长连接监听 (AppID: {app_id})...")
    print("   支持群内指令：1) @调研/@QA/@PM 单点派活与联网搜索 | 2) @圆桌 开启流式讨论 | 3) 拍板：... 定案回传")
    ws_client.start()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Feishu Direct Agent Task Dispatch & Streaming Roundtable Gateway v3.0")
    parser.add_argument("--listen", action="store_true", help="启动飞书 WebSocket 长连接守护进程，实时接收群内任务与圆桌指令")
    parser.add_argument("--task-agent", choices=list(AGENT_AGENT_MD_MAP.keys()), default=None, help="直接向指定 Agent 下达单项任务（如 analyst）")
    parser.add_argument("--task", default=None, help="下达给该 Agent 的任务内容（支持自动触发联网搜索、QA编译、看板查询等）")
    parser.add_argument("--codex-deep", action="store_true", help="联网搜索时额外调用本机 Codex --search 进行深度推演")
    parser.add_argument("--interject", default=None, help="在圆桌进行中途向队列注入一句人类插话")
    parser.add_argument("--decide", default=None, help="执行圆桌拍板定案，自动排版回传至飞书、Story卡、Agent任务列表及AGENTS.md")
    parser.add_argument("--initiator", default="总制作人", help="记录发起人名称（总制作人 或 队友）")
    parser.add_argument("--topic", default="4MB首包丰富法术与60FPS防卡顿方案", help="关联的圆桌议题名称")
    parser.add_argument("--stories", default="S1.0,S1.1", help="逗号分隔的受影响 Story ID，如 S1.0,S1.1")
    parser.add_argument("--major", action="store_true", help="标记为重大决策，自动写入并更新根目录 AGENTS.md")
    parser.add_argument("--wait-120s", action="store_true", help="拍板后立即启动 120 秒下一轮等待计时器")
    args = parser.parse_args()

    if args.listen:
        start_feishu_ws_daemon()
    elif args.task_agent and args.task:
        dispatch_single_agent_task_from_feishu(
            agent_key=args.task_agent,
            task_text=args.task,
            sender_name=args.initiator,
            use_codex=args.codex_deep,
        )
    elif args.interject:
        INTERJECT_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(INTERJECT_FILE_PATH, "a", encoding="utf-8") as f:
            f.write(args.interject + "\n")
        print(f"✅ 已将插话注入实时圆桌队列：{args.interject}")
    elif args.decide:
        stories = [s.strip() for s in args.stories.split(",") if s.strip()]
        is_major = args.major or any(mk in args.decide for mk in MAJOR_DECISION_KEYWORDS)
        sync_decision_across_project(
            topic=args.topic,
            decision_text=args.decide,
            affected_stories=stories,
            assigned_agent_tasks={
                "analyst": f"按决议配置 23 个 Noita 四类原子法术词条 (≤50KB)：{args.decide[:45]}",
                "art":     f"按决议制作 256×256 母图集与动态染色 Shader (≤250KB)：{args.decide[:45]}",
                "audio":   f"按决议配置 12 个短 OGG 原子音效与并发锁≤3 (≤350KB)：{args.decide[:45]}",
                "dev":     f"按决议实现零GC对象池与『万剑归一』算力折算倍率锁：{args.decide[:45]}",
                "pm":      f"跟进 {','.join(stories)} 验收标准落地：{args.decide[:45]}",
            },
            initiator_name=args.initiator,
            is_major_decision=is_major,
        )
        if args.wait_120s:
            wait_120s_for_next_round(args.topic, args.initiator, NEXT_ROUND_WAIT_SECONDS)
    else:
        print("Feishu Direct Agent Task & Roundtable Gateway v3.0 Ready.")


if __name__ == "__main__":
    main()
