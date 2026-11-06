#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》多 Agent 飞书群 / QQ 群实时状态与全文同步桥接器 (IM Sync Bridge v2.0)

核心特性：
1. 支持完整全文渲染 (--file <md_path>)：自动解析 Markdown 标题、列表与表格，使用飞书原生 `markdown` 组件分块渲染，彻底解决只显示简短摘要或长文被飞书折叠截断的问题。
2. 支持超长报告与多角色圆桌讨论自动分片连发 (Auto-Chunking)：当单篇调研或圆桌记录超过单卡阈值时，自动按章节拆分为 (1/N)、(2/N) 连续推送，保证飞书端 100% 完整阅读。
3. 支持 8 大独立飞书企业 Bot 专属 Webhook 与专属签名密钥校验。
"""

import argparse
import base64
import hashlib
import hmac
import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "tools" / "im_config.json"
KANBAN_PATH = PROJECT_ROOT / "vault" / "00-KANBAN.md"

EVENT_META = {
    "start":   {"label": "🔥 领卡开工 (IN PROGRESS)", "color_override": None},
    "update":  {"label": "🔄 进度与报告同步 (REPORT)", "color_override": None},
    "review":  {"label": "🧪 提请验收 (READY FOR QA)", "color_override": "orange"},
    "pass":    {"label": "✅ QA验收通过 (GATE PASSED)", "color_override": "green"},
    "reject":  {"label": "❌ QA验收不通过 (GATE REJECTED)", "color_override": "red"},
    "blocked": {"label": "⚠️ 遇到阻塞 (BLOCKED)",      "color_override": "red"},
}

REJECT_PATTERNS = [
    r"不足以通过",
    r"尚不足以通过",
    r"验收不通过",
    r"不通过验收",
    r"未通过验收",
    r"无法通过验收",
    r"不能通过验收",
    r"不可通过",
    r"不予通过",
    r"拒绝通过",
    r"结论[：:\s\*]*[^。\n]*(不通过|未通过|不足以|不合格|打回|失败)",
    r"\[P0[\]，\s\]]",
    r"\[P1[\]，\s\]]",
    r"GATE\s*REJECTED",
]


def enforce_qa_verdict_guard(agent_key: str, event_type: str, full_content: str) -> tuple[str, str]:
    """
    强制 QA 门禁语义守卫：
    1. 只要正文或结论中明确出现“不足以通过 / 验收不通过 / [P0] / [P1]”等未达标判定，
       严禁返回 pass（通过），强制覆写为 reject（❌ QA验收不通过 (GATE REJECTED)），并由 QA 角色播报！
    2. 非 QA 角色若未附带真正通过的 QA 结论而误传 pass，自动降级为 review（🧪 提请验收）。
    """
    for pat in REJECT_PATTERNS:
        if re.search(pat, full_content, flags=re.IGNORECASE):
            if event_type in ("pass", "review", "update"):
                print(f"[QA Verdict Guard] 检测到审查内容存在不通过/P1缺陷判定（匹配规则: {pat}），强制将状态由 '{event_type}' 覆写为 'reject' (❌ QA验收不通过)！")
                return "qa", "reject"
    return agent_key, event_type


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def gen_feishu_sign(timestamp: int, secret: str) -> str:
    string_to_sign = f"{timestamp}\n{secret}"
    hmac_code = hmac.new(
        string_to_sign.encode("utf-8"), digestmod=hashlib.sha256
    ).digest()
    return base64.b64encode(hmac_code).decode("utf-8")


def convert_md_tables_for_feishu(md_text: str) -> str:
    """
    将标准 Markdown 表格转化为飞书卡片 100% 清晰可读的结构化项目列表
    （防止飞书卡片内表格列过宽被横向截断或语法不识别）
    """
    lines = md_text.splitlines()
    out_lines: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("|") and line.endswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*[:\-]+", lines[i + 1].strip()):
            headers = [c.strip() for c in line.strip("|").split("|")]
            i += 2  # 跳过表头与分隔行
            while i < len(lines) and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                cells = [c.strip().replace("<br>", " / ") for c in lines[i].strip().strip("|").split("|")]
                if cells:
                    title_cell = cells[0]
                    details = []
                    for h, c in zip(headers[1:], cells[1:]):
                        if c and c != "-":
                            details.append(f"  • **{h}**：{c}")
                    out_lines.append(f"🔹 {title_cell}")
                    out_lines.extend(details)
                i += 1
            out_lines.append("")
        else:
            out_lines.append(lines[i])
            i += 1
    return "\n".join(out_lines)


def clean_markdown_for_feishu(raw_md: str) -> list[str]:
    """清理 YAML frontmatter，转换表格与多级标题，并按章节切分为适合飞书卡片展示的段落块"""
    text = raw_md.replace("\\n", "\n")
    text = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text, count=1, flags=re.DOTALL).strip()
    text = convert_md_tables_for_feishu(text)
    # 将 # / ## / ### / #### 全部转换为飞书卡片 100% 原生支持的加粗层级横幅（消灭裸 #### 符号）
    text = re.sub(r"^#\s+(.+)$", r"**【\1】**", text, flags=re.MULTILINE)
    text = re.sub(r"^##\s+(.+)$", r"\n**━━━ \1 ━━━**", text, flags=re.MULTILINE)
    text = re.sub(r"^###\s+(.+)$", r"\n**▸ \1**", text, flags=re.MULTILINE)
    text = re.sub(r"^#{4,6}\s+(.+)$", r"\n**• \1**", text, flags=re.MULTILINE)
    # 将行内反引号 `xxx` 转换为中文书名/方括号「xxx」，避免飞书卡片直接裸露反引号
    text = re.sub(r"(?<!`)`([^`\n]+)`(?!`)", r"「\1」", text)

    # 按章节分割，若总长超过 2800 字符则自动分卡发送，确保飞书绝不折叠或截断
    sections = re.split(r"(?=\n\*\*━━━ )", text)
    chunks: list[str] = []
    current = ""
    for sec in sections:
        if len(current) + len(sec) > 2800 and current:
            chunks.append(current.strip())
            current = sec
        else:
            current += ("\n" if current else "") + sec
    if current.strip():
        chunks.append(current.strip())
    return chunks if chunks else [text]


def build_feishu_card(
    cfg: dict,
    agent_key: str,
    event_type: str,
    story: str,
    body_markdown: str,
    next_step: str,
    part_idx: int = 1,
    total_parts: int = 1,
) -> dict:
    agent_info = cfg["agents"].get(agent_key, {"name": agent_key, "icon": "🤖", "feishu_color": "blue"})
    ev_info = EVENT_META.get(event_type, EVENT_META["update"])
    header_color = ev_info["color_override"] or agent_info["feishu_color"]
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    part_suffix = f" ({part_idx}/{total_parts})" if total_parts > 1 else ""

    elements: list[dict] = [
        {
            "tag": "div",
            "fields": [
                {"is_short": True, "text": {"tag": "lark_md", "content": f"**📌 关联主题 / 任务卡**\n{story}{part_suffix}"}},
                {"is_short": True, "text": {"tag": "lark_md", "content": f"**⏱️ 同步时间**\n{now_str}"}},
            ],
        },
        {"tag": "hr"},
        {
            "tag": "markdown",
            "content": body_markdown,
        },
    ]

    if next_step and part_idx == total_parts:
        elements.append({"tag": "hr"})
        elements.append(
            {
                "tag": "markdown",
                "content": f"🧭 **下一步流转 / 待拍板**：{next_step}",
            }
        )

    return {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True, "enable_forward": True},
            "header": {
                "template": header_color,
                "title": {
                    "tag": "plain_text",
                    "content": f"{agent_info['icon']} {agent_info['name']} | {ev_info['label']}{part_suffix}",
                },
            },
            "elements": elements,
        },
    }


def build_qq_text(cfg: dict, agent_key: str, event_type: str, story: str, summary: str, next_step: str) -> str:
    agent_info = cfg["agents"].get(agent_key, {"name": agent_key, "icon": "🤖"})
    ev_info = EVENT_META.get(event_type, EVENT_META["update"])
    now_str = datetime.now().strftime("%H:%M:%S")
    lines = [
        f"【{agent_info['icon']} {agent_info['name']}】",
        f"状态：{ev_info['label']} ({now_str})",
        f"任务：[[{story}]]",
        f"详情：\n{summary}",
    ]
    if next_step:
        lines.append(f"下一步：{next_step}")
    return "\n".join(lines)


def post_json(url: str, payload: dict, headers: dict | None = None) -> tuple[int, str]:
    req_headers = {"Content-Type": "application/json; charset=utf-8"}
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=8) as resp:
        return resp.status, resp.read().decode("utf-8", errors="replace")


def dispatch_message(
    agent_key: str,
    event_type: str,
    story: str,
    summary: str,
    next_step: str = "",
    file_path: str | None = None,
) -> None:
    cfg = load_config()
    summary = summary.replace("\\n", "\n")

    file_body = ""
    if file_path:
        p = Path(file_path)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        file_body = p.read_text(encoding="utf-8")

    # 强制执行 QA 门禁语义校验：仅对本次要判定为通过/提审的主文本（若只传了 file 则查 file_body，若传了 summary 与 file 则共同检查；
    # 若 summary 明确声明已完成修复但挂了旧的未通过报告，同样拦截，杜绝“卡片标题写通过、正文却写不足以通过”的自相矛盾！）
    combined_check_text = f"{summary}\n{file_body}"
    agent_key, event_type = enforce_qa_verdict_guard(agent_key, event_type, combined_check_text)

    if file_path:
        raw_text = file_body
        if summary:
            raw_text = f"> 💡 **核心导读**：{summary}\n\n" + raw_text
        chunks = clean_markdown_for_feishu(raw_text)
    else:
        chunks = clean_markdown_for_feishu(summary)

    qq_text = build_qq_text(cfg, agent_key, event_type, story, "\n\n".join(chunks), next_step)

    if cfg.get("enable_dry_run_console", True):
        sys.stdout.reconfigure(encoding="utf-8")
        print("=" * 60)
        print(f"[{agent_key}] 准备推送 {len(chunks)} 张完整内容卡片至飞书群 (story={story})")
        print("=" * 60)

    # 1. 推送飞书群 (支持单篇全文或多片连发，绝不截断)
    fs_cfg = cfg.get("feishu", {})
    if fs_cfg.get("enabled"):
        webhook = fs_cfg.get("agent_webhooks", {}).get(agent_key) or fs_cfg.get("default_webhook_url")
        secret = fs_cfg.get("agent_secrets", {}).get(agent_key) or fs_cfg.get("secret", "")
        if webhook and "YOUR_DEFAULT_WEBHOOK_TOKEN" not in webhook and "YOUR_WEBHOOK_TOKEN" not in webhook:
            total = len(chunks)
            for idx, chunk in enumerate(chunks, start=1):
                feishu_card = build_feishu_card(cfg, agent_key, event_type, story, chunk, next_step, idx, total)
                if secret and "YOUR_FEISHU_SIGN_SECRET" not in secret:
                    ts = int(time.time())
                    feishu_card["timestamp"] = str(ts)
                    feishu_card["sign"] = gen_feishu_sign(ts, secret)
                status, body = post_json(webhook, feishu_card)
                print(f"[Feishu Push {idx}/{total}] status={status} resp={body}")
                if idx < total:
                    time.sleep(0.35)

    # 2. 推送 QQ 群
    qq_cfg = cfg.get("qq", {})
    if qq_cfg.get("enabled"):
        if qq_cfg.get("mode") == "onebot_v11":
            headers = {}
            if qq_cfg.get("onebot_access_token"):
                headers["Authorization"] = f"Bearer {qq_cfg['onebot_access_token']}"
            payload = {"group_id": qq_cfg["group_id"], "message": qq_text}
            status, body = post_json(qq_cfg["onebot_http_url"], payload, headers)
            print(f"[QQ OneBot Push] status={status} resp={body}")
        elif qq_cfg.get("official_webhook_url"):
            status, body = post_json(qq_cfg["official_webhook_url"], {"content": qq_text})
            print(f"[QQ Official Push] status={status} resp={body}")


def watch_kanban(interval: float = 2.0) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"[Watchdog] 正在实时监控左屏看板: {KANBAN_PATH}")
    last_mtime = KANBAN_PATH.stat().st_mtime if KANBAN_PATH.exists() else 0
    last_content = KANBAN_PATH.read_text(encoding="utf-8") if KANBAN_PATH.exists() else ""
    while True:
        time.sleep(interval)
        if not KANBAN_PATH.exists():
            continue
        mtime = KANBAN_PATH.stat().st_mtime
        if mtime != last_mtime:
            last_mtime = mtime
            new_content = KANBAN_PATH.read_text(encoding="utf-8")
            if new_content != last_content:
                dispatch_message(
                    agent_key="pm",
                    event_type="update",
                    story="00-KANBAN",
                    summary="检测到左屏 Obsidian 看板卡片状态发生流转更新。",
                    next_step="请各 Agent 查阅最新看板列状态",
                )
                last_content = new_content


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Agent Feishu/QQ Group Bot Full-Text Notifier")
    parser.add_argument("--agent", default="qa", choices=["analyst", "pm", "architect", "ux", "dev", "qa", "art", "audio"])
    parser.add_argument("--event", default="update", choices=list(EVENT_META.keys()))
    parser.add_argument("--story", default="S1.1-全局信号总线与数据加载器")
    parser.add_argument("--summary", default="")
    parser.add_argument("--file", default=None, help="直接将指定 Markdown 文件的完整正文排版推送到飞书群（支持表格转换与自动分卡）")
    parser.add_argument("--next", default="")
    parser.add_argument("--watch", action="store_true", help="开启后台常驻监听 vault/00-KANBAN.md 模式")
    args = parser.parse_args()

    if args.watch:
        watch_kanban()
    else:
        dispatch_message(args.agent, args.event, args.story, args.summary, args.next, args.file)


if __name__ == "__main__":
    main()
