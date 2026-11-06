#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》跨电脑自适应多终端 Agent 路由与调用审计调度器 (tools/agent_router.py v3.0)

核心职责：
1. 严格按 AGENTS.md 角色绑定表与 Story 卡 complexity_score 调度本机终端 Agent：
   - Gemini (WorkBuddy 主脑)：负责 Analyst(配表/考据)、PM(看板/拆卡)、UX/UI(横屏布局)、Audio(音频清单) 及 Dev(1~6分代码)；
   - Codex CLI (gpt-6.1-sol)：负责 Architect(契约锁与架构审查)、Dev(7~10分核心算法如 WandCompiler/对象池)、QA(边界与死锁审计)、Art(WebGL2 Shader 审查与编写)。
2. 每次调用自动写入左屏审计账本 `vault/logs/TERMINAL-AGENT-USAGE.md`，让总制作人随时可查各角色对 Gemini 与 Codex 的真实调用记录！
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STORIES_DIR = PROJECT_ROOT / "vault" / "stories"
USAGE_LOG_PATH = PROJECT_ROOT / "vault" / "logs" / "TERMINAL-AGENT-USAGE.md"
IM_BRIDGE_PATH = PROJECT_ROOT / "tools" / "im_sync_bridge.py"
AIDER_BIN = Path.home() / ".local" / "bin" / "aider.exe"

ROLE_TERMINAL_MATRIX = {
    "analyst":   {"primary": "Gemini (WorkBuddy内置)", "secondary": "DeepSeek 4.1f / Codex (公式复核)"},
    "pm":        {"primary": "Gemini (WorkBuddy内置)", "secondary": "Codex CLI (gpt-6.1-sol 拆卡复杂度复核)"},
    "architect": {"primary": "Codex CLI (gpt-6.1-sol high)", "secondary": "Gemini (文档同步)"},
    "ux":        {"primary": "Gemini (原生多模态)", "secondary": "Codex CLI (Control节点拖拽脚本)"},
    "dev":       {"primary": "双核自适应 (1-6分 Gemini / 7-10分 Codex CLI)", "secondary": "Aider + DeepSeek 4.1f"},
    "qa":        {"primary": "Codex CLI (gpt-6.1-sol 边界审计) + Gemini (无头编译)", "secondary": "Godot-MCP"},
    "art":       {"primary": "Gemini (多模态母图集) + Codex CLI (WebGL2 Shader)", "secondary": "PixelLab MCP"},
    "audio":     {"primary": "Gemini (音频管线)", "secondary": "Codex CLI (AudioManager防爆音算法)"},
}


def find_local_codex() -> Path | None:
    which_codex = shutil.which("codex")
    if which_codex:
        return Path(which_codex)
    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    codex_dir = local_app_data / "OpenAI" / "Codex" / "bin"
    if codex_dir.exists():
        matches = list(codex_dir.glob("*/codex.exe"))
        if matches:
            return sorted(matches, key=lambda p: p.stat().st_mtime, reverse=True)[0]
    return None


def log_terminal_usage(role: str, terminal_engine: str, story_id: str, task_desc: str, result_summary: str) -> None:
    USAGE_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not USAGE_LOG_PATH.exists():
        header = (
            "# 🖥️ 终端 Agent (Gemini / Codex CLI) 真实调用审计账本\n\n"
            "> 返回总控：[[00-DASHBOARD]] | 关联规范：[[AGENTS]]\n\n"
            "| 调用时间 | 调用角色 (Agent) | 关联任务卡 | 实际调用的终端引擎 | 任务内容与执行摘要 |\n"
            "| :--- | :--- | :---: | :--- | :--- |\n"
        )
        USAGE_LOG_PATH.write_text(header, encoding="utf-8")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_summary = result_summary.replace("\n", " ").replace("|", "｜")[:180]
    clean_task = task_desc.replace("\n", " ").replace("|", "｜")[:80]
    row = f"| `{now_str}` | **`@{role.upper()}`** | `[[{story_id}]]` | **`{terminal_engine}`** | {clean_task} ➔ {clean_summary} |\n"
    with open(USAGE_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(row)


CODEX_REJECT_PATTERNS = [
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


def infer_codex_review_verdict(role: str, story_id: str, prompt: str, codex_output: str, returncode: int) -> tuple[str, str, str]:
    """
    根据 Codex 审查正文语义与退出码判定真实的飞书播报角色、事件类型与下一步指引：
    - 若调用报错或触发限额：返回 (role, "blocked", "终端调用受阻，请排查后重试")
    - 若审查内容明确指出“不足以通过 / 验收不通过 / 含 [P0]/[P1] 缺陷”：强制返回 ("qa", "reject", "❌ QA 审查未通过！请修复上述 P0/P1 问题后重新提审")
    - 仅当零报错且无任何不通过/P0/P1 缺陷时：返回 ("qa" if is_review else role, "pass", "✅ QA 审查通过，可流转至待人工验收")
    """
    if returncode != 0 or "You’ve hit your usage limit" in codex_output or "You've hit your usage limit" in codex_output:
        return role, "blocked", "⚠️ 终端模型调用触发限额或异常中断，未完成有效验收"

    for pat in CODEX_REJECT_PATTERNS:
        if re.search(pat, codex_output, flags=re.IGNORECASE):
            return "qa", "reject", "❌ QA 审查不通过！已将卡片打回『进行中』，请严格修复上述 P1/P2 缺陷后重新提审"

    is_audit = role == "qa" or any(k in (story_id + prompt) for k in ["审查", "审计", "验收", "复核", "review", "QA"])
    target_role = "qa" if is_audit else role
    target_event = "pass" if is_audit else "review"
    return target_role, target_event, "✅ 审查通过，已登记至左屏 vault/logs/TERMINAL-AGENT-USAGE.md"


def normalize_codex_model(model_name: str) -> str:
    cleaned = model_name.strip().lower().replace(" ", "-")
    return cleaned if cleaned else "gpt-6-astra"


def run_codex_exec(
    role: str,
    story_id: str,
    prompt: str,
    model: str = "gpt-6-astra",
    reasoning_effort: str = "high",
    attach_files: list[str] | None = None,
    notify_feishu: bool = True,
) -> int:
    codex_bin = find_local_codex()
    if not codex_bin:
        print("ℹ️ 当前电脑未检测到 codex.exe，自动回退至 WorkBuddy 内置 Gemini。")
        log_terminal_usage(role, "Gemini (Fallback)", story_id, prompt, "队友电脑无本机Codex，平滑回退内置Gemini")
        return 0

    model_slug = normalize_codex_model(model)
    effort_slug = reasoning_effort.strip().lower() or "high"
    out_file = PROJECT_ROOT / "vault" / "logs" / f"_codex_last_{role}_{story_id}.md"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    if out_file.exists():
        out_file.unlink(missing_ok=True)

    full_input = prompt
    if attach_files:
        blocks: list[str] = [prompt, "\n\n=== 附：待审查的项目源码与配置快照 ==="]
        for rel_path in attach_files:
            fp = PROJECT_ROOT / rel_path
            if fp.exists():
                content = fp.read_text(encoding="utf-8", errors="ignore")
                line_cnt = len(content.splitlines())
                blocks.append(f"\n--- FILE: {rel_path} ({line_cnt} lines) ---\n{content}")
        full_input = "\n".join(blocks)

    cmd = [
        str(codex_bin),
        "exec",
        "-m",
        model_slug,
        "-c",
        f'model_reasoning_effort="{effort_slug}"',
        "-c",
        "mcp_servers.node_repl.enabled=false",
        "--cd",
        str(PROJECT_ROOT),
        "--dangerously-bypass-approvals-and-sandbox",
        "-o",
        str(out_file),
        "-",
    ]
    print(
        f"🚀 [Router -> Codex CLI ({codex_bin.name})] 角色 @{role.upper()} 正在调用本机 Codex "
        f"(model={model_slug}, reasoning_effort={effort_slug}) 执行任务 [{story_id}]..."
    )
    proc = subprocess.run(cmd, input=full_input, capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=240)

    codex_output = ""
    if out_file.exists():
        codex_output = out_file.read_text(encoding="utf-8", errors="ignore").strip()
    if not codex_output:
        codex_output = (proc.stdout + "\n" + proc.stderr).strip()[-800:]

    notify_role, notify_event, next_hint = infer_codex_review_verdict(role, story_id, prompt, codex_output, proc.returncode)
    verdict_tag = {"pass": "✅通过", "reject": "❌不通过", "blocked": "⚠️受阻"}.get(notify_event, "🔄更新")
    print(f"✅ [Codex CLI ({model_slug} / {effort_slug}) 判定={verdict_tag} 输出摘要]:\n{codex_output[:900]}\n")
    engine_tag = f"Codex CLI ({model_slug}, effort={effort_slug})"
    log_terminal_usage(role, engine_tag, story_id, prompt[:80], f"[{verdict_tag}] " + (codex_output[:180] or f"ExitCode={proc.returncode}"))

    if notify_feishu and codex_output and notify_event != "blocked":
        subprocess.run(
            [
                sys.executable,
                str(IM_BRIDGE_PATH),
                "--agent",
                notify_role,
                "--event",
                notify_event,
                "--story",
                f"🛡️ QA/Codex 审查报告：{story_id} (@{role.upper()})",
                "--summary",
                f"**[审查引擎：`{engine_tag}` | 门禁结论：`{verdict_tag}`]**\n\n{codex_output}",
                "--next",
                next_hint,
            ],
            check=False,
        )
    return 0 if notify_event in ("pass", "review") else 1


def print_usage_report() -> None:
    codex_bin = find_local_codex()
    codex_auth = (Path.home() / ".codex" / "auth.json").exists()
    print("=" * 72)
    print("📊 8 大角色终端 Agent (Gemini / Codex CLI) 绑定与实际调用状态检查：")
    print("=" * 72)
    print(f"• 本机 Codex CLI 状态: {'✅ 已安装且已登录 (' + str(codex_bin) + ')' if codex_bin and codex_auth else '❌ 未就绪'}")
    print("• 各角色绑定配置：")
    for r, cfg in ROLE_TERMINAL_MATRIX.items():
        print(f"  - @{r.ljust(10)} | 主力: {cfg['primary']} | 辅助: {cfg['secondary']}")
    print("-" * 72)
    if USAGE_LOG_PATH.exists():
        print("📝 最近终端调用审计记录 (vault/logs/TERMINAL-AGENT-USAGE.md)：")
        print(USAGE_LOG_PATH.read_text(encoding="utf-8"))
    else:
        print("⚠️ 尚无 Codex CLI 调用记录。")
    print("=" * 72)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Multi-Terminal Agent Router & Usage Auditor v3.0")
    parser.add_argument("--status", action="store_true", help="检查各角色对终端 Agent 的绑定与真实调用审计记录")
    parser.add_argument("--role", default="dev", choices=list(ROLE_TERMINAL_MATRIX.keys()), help="发起调用的 Agent 角色")
    parser.add_argument("--story", default="S1.1", help="关联的 Story 卡片编号")
    parser.add_argument("--model", default="gpt-6-astra", help="指定 Codex 模型名称 (例如 GPT-6 astra / gpt-6-astra)")
    parser.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh"], help="指定 Codex 推理强度 (reasoning effort)")
    parser.add_argument("--files", nargs="*", default=[], help="直接打包注入给 Codex 审查的源码/配表相对路径列表")
    parser.add_argument("--codex-prompt", metavar="PROMPT", help="使用本机 Codex CLI 执行任务并记录审计日志")
    parser.add_argument("--log-gemini", metavar="SUMMARY", help="记录一次 Gemini 终端执行日志")
    parser.add_argument("--no-feishu", action="store_true", help="不推送飞书通知")
    args = parser.parse_args()

    if args.status:
        print_usage_report()
    elif args.codex_prompt:
        sys.exit(
            run_codex_exec(
                args.role,
                args.story,
                args.codex_prompt,
                model=args.model,
                reasoning_effort=args.effort,
                attach_files=args.files,
                notify_feishu=not args.no_feishu,
            )
        )
    elif args.log_gemini:
        log_terminal_usage(args.role, "Gemini (WorkBuddy主脑)", args.story, "执行常规/多模态任务", args.log_gemini)
        print("✅ 已记录 Gemini 调用日志。")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
