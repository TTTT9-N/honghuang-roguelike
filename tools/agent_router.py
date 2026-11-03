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


def run_codex_exec(role: str, story_id: str, prompt: str, notify_feishu: bool = True) -> int:
    codex_bin = find_local_codex()
    if not codex_bin:
        print("ℹ️ 当前电脑未检测到 codex.exe，自动回退至 WorkBuddy 内置 Gemini。")
        log_terminal_usage(role, "Gemini (Fallback)", story_id, prompt, "队友电脑无本机Codex，平滑回退内置Gemini")
        return 0

    out_file = PROJECT_ROOT / "vault" / "logs" / f"_codex_last_{role}_{story_id}.md"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    if out_file.exists():
        out_file.unlink(missing_ok=True)

    cmd = [
        str(codex_bin),
        "exec",
        "--cd",
        str(PROJECT_ROOT),
        "--dangerously-bypass-approvals-and-sandbox",
        "-o",
        str(out_file),
        prompt,
    ]
    print(f"🚀 [Router -> Codex CLI ({codex_bin.name})] 角色 @{role.upper()} 正在调用本机 Codex (gpt-6.1-sol) 执行任务 [{story_id}]...")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")

    codex_output = ""
    if out_file.exists():
        codex_output = out_file.read_text(encoding="utf-8", errors="ignore").strip()
    if not codex_output:
        codex_output = (proc.stdout + "\n" + proc.stderr).strip()[-800:]

    print(f"✅ [Codex CLI 输出摘要]:\n{codex_output[:600]}\n")
    log_terminal_usage(role, "Codex CLI (gpt-6.1-sol)", story_id, prompt[:80], codex_output[:200] or f"ExitCode={proc.returncode}")

    if notify_feishu and codex_output:
        subprocess.run(
            [
                sys.executable,
                str(IM_BRIDGE_PATH),
                "--agent",
                role,
                "--event",
                "pass" if proc.returncode == 0 else "update",
                "--story",
                f"🔵 Codex CLI 实机执行报告：{story_id} (@{role.upper()})",
                "--summary",
                f"**[终端引擎：`Codex CLI v0.166.0 (gpt-6.1-sol)`]**\n\n{codex_output}",
                "--next",
                "调用记录已登记至左屏 vault/logs/TERMINAL-AGENT-USAGE.md",
            ],
            check=False,
        )
    return proc.returncode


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
    parser.add_argument("--codex-prompt", metavar="PROMPT", help="使用本机 Codex CLI 执行任务并记录审计日志")
    parser.add_argument("--log-gemini", metavar="SUMMARY", help="记录一次 Gemini 终端执行日志")
    parser.add_argument("--no-feishu", action="store_true", help="不推送飞书通知")
    args = parser.parse_args()

    if args.status:
        print_usage_report()
    elif args.codex_prompt:
        sys.exit(run_codex_exec(args.role, args.story, args.codex_prompt, notify_feishu=not args.no_feishu))
    elif args.log_gemini:
        log_terminal_usage(args.role, "Gemini (WorkBuddy主脑)", args.story, "执行常规/多模态任务", args.log_gemini)
        print("✅ 已记录 Gemini 调用日志。")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
