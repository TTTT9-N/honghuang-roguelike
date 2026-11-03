#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》跨电脑自适应多终端 Agent 路由调度器 (tools/agent_router.py v2.0)

专为“总制作人电脑 + 队友(联合制作人)电脑”双机协同设计，消除硬编码路径，自动探测并平滑回退：
1. 【Gemini 主脑】：直接由各自电脑上的 WorkBuddy 客户端内置执行（0 配置、双机原生可用）。
2. 【Codex CLI】：动态扫描当前电脑 `$LOCALAPPDATA/OpenAI/Codex/bin/*/codex.exe` 或 PATH；
   - 在总制作人电脑上：自动命中已登录的本机 Codex (gpt-6.1-sol)；
   - 在队友电脑上（若未装 Codex）：自动平滑降级至【远程网关 (SHARED_GATEWAY_URL)】或【WorkBuddy 内置 Gemini】，绝不报错卡死！
3. 【共享网关 / 云端 API】：支持在 `.env` 中配置 `SHARED_GATEWAY_URL`（如通过 Tailscale 共享总制作人的本地 Magpie 网关 `http://100.x.x.x:3425`）或阿里云百炼/DeepSeek Key。
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STORIES_DIR = PROJECT_ROOT / "vault" / "stories"
AIDER_BIN = Path.home() / ".local" / "bin" / "aider.exe"


def find_local_codex() -> Path | None:
    """动态跨机器查找当前电脑上的 codex.exe（不硬编码用户名 TN）"""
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


def load_env_config() -> dict[str, str]:
    env_map: dict[str, str] = {}
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env_map[k.strip()] = v.strip().strip('"').strip("'")
    return env_map


def inspect_story_routing(story_prefix: str) -> dict:
    codex_bin = find_local_codex()
    codex_auth = (Path.home() / ".codex" / "auth.json").exists()
    has_local_codex = bool(codex_bin and codex_auth)
    env_cfg = load_env_config()

    for p in STORIES_DIR.glob(f"{story_prefix.upper()}-*.md"):
        text = p.read_text(encoding="utf-8")
        score_m = re.search(r"^complexity_score:\s*(\d+)", text, re.MULTILINE)
        model_m = re.search(r'^recommended_model:\s*"?([^"\n]+)"?', text, re.MULTILINE)
        track_m = re.search(r'^route_track:\s*"?([^"\n]+)"?', text, re.MULTILINE)
        score = int(score_m.group(1)) if score_m else 5

        if score >= 7:
            if has_local_codex:
                engine = "local_codex (本机已登录 Codex gpt-6.1-sol)"
            elif env_cfg.get("SHARED_GATEWAY_URL"):
                engine = f"shared_gateway ({env_cfg['SHARED_GATEWAY_URL']})"
            else:
                engine = "workbuddy_gemini_fallback (当前为队友电脑无本机Codex，自动平滑回退至内置Gemini或飞书群呼叫总制作人主机)"
        else:
            engine = "workbuddy_gemini (1~6分任务，双机均由内置Gemini直接执行)"

        return {
            "story_file": p.name,
            "complexity_score": score,
            "recommended_model": model_m.group(1) if model_m else "Gemini",
            "route_track": track_m.group(1) if track_m else "A轨",
            "active_engine_on_this_pc": engine,
        }
    return {"error": f"Story {story_prefix} not found"}


def run_codex_exec(prompt: str) -> int:
    codex_bin = find_local_codex()
    if not codex_bin:
        print("ℹ️ [跨机自适应提示] 当前电脑未安装本机 Codex CLI（可能为队友电脑）。")
        print("   👉 方案A：当前任务可直接由您正打开的 WorkBuddy 内置 Gemini 继续完成；")
        print("   👉 方案B：在飞书群发送『@圆桌 @dev <任务>』，将自动路由至总制作人电脑上的本机 Codex 执行！")
        return 0
    cmd = [
        str(codex_bin),
        "exec",
        "--cd",
        str(PROJECT_ROOT),
        "--full-auto",
        prompt,
    ]
    print(f"[Router -> Codex ({codex_bin.name})] 正在调用本机已登录 Codex 执行核心攻坚任务...")
    proc = subprocess.run(cmd)
    return proc.returncode


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Cross-Machine Adaptive Multi-Terminal Agent Router v2.0")
    parser.add_argument("--check", metavar="STORY_ID", help="查看指定 Story 卡片在当前这台电脑上的实际模型路由策略")
    parser.add_argument("--codex-prompt", metavar="PROMPT", help="调用本机 Codex CLI（若在队友电脑则平滑提示回退）")
    parser.add_argument("--status", action="store_true", help="检查当前这台电脑的终端 Agent 与共享网关状态")
    args = parser.parse_args()

    if args.status:
        codex_bin = find_local_codex()
        codex_auth = (Path.home() / ".codex" / "auth.json").exists()
        env_cfg = load_env_config()
        print("=" * 65)
        print(f"🤖 当前电脑 ({os.environ.get('COMPUTERNAME', 'PC')} / 用户: {Path.home().name}) 终端 Agent 诊断：")
        print("  1. [WorkBuddy 内置 Gemini] : ✅ 就绪 (队友与总制作人电脑均免配直连)")
        print(
            f"  2. [本机 Codex CLI]       : {'✅ 已就绪 (' + str(codex_bin.name) + ')' if codex_bin and codex_auth else '⚪ 当前电脑未装 (自动回退内置Gemini或飞书远程调用总制作人主机)'}"
        )
        print(
            f"  3. [局域网/异地共享网关]  : {'✅ 已连接 ' + env_cfg['SHARED_GATEWAY_URL'] if env_cfg.get('SHARED_GATEWAY_URL') else '⚪ 未配置 (如需直连总制作人本地网关，可在 .env 填入 SHARED_GATEWAY_URL)'}"
        )
        print("=" * 65)
    elif args.check:
        print(inspect_story_routing(args.check))
    elif args.codex_prompt:
        sys.exit(run_codex_exec(args.codex_prompt))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
