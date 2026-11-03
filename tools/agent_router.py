#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》多终端 Agent 自动路由调度器 (agent_router.py)

直接复用本机已安装并已登录的原有软件，无需重复填写 Gemini / Codex API Key：
1. Gemini (1~6分常规任务/配表/UI/多模态)：直接由当前 WorkBuddy 主脑原生执行（0 配置）。
2. Codex CLI (7~10分核心算法攻坚/契约把关)：直接调用本机已登录的 OpenAI Codex 客户端
   路径：C:/Users/TN/AppData/Local/OpenAI/Codex/bin/22cfb1d302613eae/codex.exe (模型：gpt-6.1-sol)
3. Aider / DeepSeek 4.1f (Codex 限额替补 & 游戏内实时 AI)：读取项目根目录 .env 中的 DEEPSEEK_API_KEY（可选）。
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STORIES_DIR = PROJECT_ROOT / "vault" / "stories"
CODEX_BIN = Path(r"C:\Users\TN\AppData\Local\OpenAI\Codex\bin\22cfb1d302613eae\codex.exe")
AIDER_BIN = Path.home() / ".local" / "bin" / "aider.exe"


def inspect_story_routing(story_prefix: str) -> dict:
    for p in STORIES_DIR.glob(f"{story_prefix.upper()}-*.md"):
        text = p.read_text(encoding="utf-8")
        score_m = re.search(r"^complexity_score:\s*(\d+)", text, re.MULTILINE)
        model_m = re.search(r'^recommended_model:\s*"?([^"\n]+)"?', text, re.MULTILINE)
        track_m = re.search(r'^route_track:\s*"?([^"\n]+)"?', text, re.MULTILINE)
        score = int(score_m.group(1)) if score_m else 5
        return {
            "story_file": p.name,
            "complexity_score": score,
            "recommended_model": model_m.group(1) if model_m else "Gemini",
            "route_track": track_m.group(1) if track_m else "A轨",
            "primary_engine": "codex" if score >= 7 else "gemini",
        }
    return {"error": f"Story {story_prefix} not found"}


def run_codex_exec(prompt: str) -> int:
    if not CODEX_BIN.exists():
        print(f"[ERROR] 未找到本机 Codex 可执行文件: {CODEX_BIN}")
        return 1
    cmd = [
        str(CODEX_BIN),
        "exec",
        "--cd",
        str(PROJECT_ROOT),
        "--full-auto",
        prompt,
    ]
    print(f"[Router -> Codex (gpt-6.1-sol)] 正在调用本机已登录 Codex 执行核心攻坚任务...")
    proc = subprocess.run(cmd)
    return proc.returncode


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Multi-Terminal Agent Router")
    parser.add_argument("--check", metavar="STORY_ID", help="查看指定 Story 卡片(如 S1.1)的自动模型路由策略")
    parser.add_argument("--codex-prompt", metavar="PROMPT", help="直接调用本机已登录的 Codex CLI 执行高复杂度任务")
    parser.add_argument("--status", action="store_true", help="检查本机各终端 Agent 软件与登录就绪状态")
    args = parser.parse_args()

    if args.status:
        codex_auth = (Path.home() / ".codex" / "auth.json").exists()
        env_file = (PROJECT_ROOT / ".env").exists()
        print("=" * 60)
        print("🤖 本机终端 Agent 状态诊断报告：")
        print(f"  1. [Gemini 主脑]     : ✅ 已在 WorkBuddy 内置就绪 (无需填 API Key)")
        print(f"  2. [Codex CLI]      : {'✅ 已就绪' if CODEX_BIN.exists() and codex_auth else '❌ 未就绪'} | 路径: {CODEX_BIN.name} | 已登录账号(gpt-6.1-sol): {codex_auth}")
        print(f"  3. [Aider CLI]      : {'✅ 已安装' if AIDER_BIN.exists() else '❌ 未安装'} | 路径: {AIDER_BIN}")
        print(f"  4. [DeepSeek/.env]  : {'✅ 已配置 .env' if env_file else '⏳ 可选 (仅在使用游戏内实时AI或Aider替补时填入 .env)'}")
        print("=" * 60)
    elif args.check:
        info = inspect_story_routing(args.check)
        print(info)
    elif args.codex_prompt:
        sys.exit(run_codex_exec(args.codex_prompt))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
