#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》双人团队每日收工一键同步主分支脚本 (tools/git_daily_sync.py)

专为“总制作人 + 联合制作人(队友)”双人协作设计：
1. 自动对齐左屏 Obsidian 看板与 Task-Master 状态；
2. 自动更新 vault/logs/DAILY-LOG.md 每日交接账本；
3. 自动执行 `git add -A -> git commit -> git pull --rebase origin main -> git push origin main`；
4. 推送成功后自动调用飞书群对应角色 Bot 发送《📦 每日成果已上传至 GitHub 主分支》通知卡片，通知对方拉取！
"""

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DAILY_LOG_PATH = PROJECT_ROOT / "vault" / "logs" / "DAILY-LOG.md"
TM_SYNC_PATH = PROJECT_ROOT / "tools" / "tm_obsidian_sync.py"
IM_BRIDGE_PATH = PROJECT_ROOT / "tools" / "im_sync_bridge.py"


def run_cmd(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(
        cmd,
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode, out


def append_daily_log(author: str, summary: str, next_plan: str) -> None:
    DAILY_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = (
        f"\n### 📦 [{now_str}] 每日收工同步 — `{author}`\n"
        f"- **今日完成并上传 `main` 分支**：{summary}\n"
        f"- **明日/队友交接建议**：{next_plan}\n"
    )
    with open(DAILY_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(entry)


def sync_to_main(author: str, agent_bot: str, summary: str, next_plan: str, pull_only: bool = False) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    print("=" * 60)
    if pull_only:
        print("🔄 [晨间开机同步] 正在从 GitHub 远程 main 分支拉取队友最新成果...")
        code, out = run_cmd(["git", "pull", "--rebase", "origin", "main"])
        print(out)
        if code == 0 and TM_SYNC_PATH.exists():
            subprocess.run([sys.executable, str(TM_SYNC_PATH), "--to-obsidian"], check=False)
            print("✅ 已将远程 main 分支最新代码、配表与左屏 Obsidian 看板同步至本地！")
        return code

    print(f"🚀 [每日收工上传] 操作人: {author} | 正在同步至 GitHub origin/main...")

    # 1. 先将左屏 Obsidian 看板拖拽状态同步至 Task-Master
    if TM_SYNC_PATH.exists():
        subprocess.run([sys.executable, str(TM_SYNC_PATH), "--to-tm"], check=False)

    # 2. 写入每日交接日志 DAILY-LOG.md
    append_daily_log(author, summary, next_plan)

    # 3. Git 暂存与提交
    run_cmd(["git", "add", "-A"])
    status_code, status_out = run_cmd(["git", "status", "--porcelain"])
    if status_out:
        commit_msg = f"feat(daily): [{author}] {summary}"
        c_code, c_out = run_cmd(["git", "commit", "-m", commit_msg])
        print(c_out)
    else:
        print("ℹ️ 当前工作区无新增文件修改，准备直接同步远程分支。")

    # 4. 先 pull --rebase 拉取对方可能已推送的更新，实现线性零分叉合并
    p_code, p_out = run_cmd(["git", "pull", "--rebase", "origin", "main"])
    print(p_out)
    if p_code != 0:
        print("⚠️ 检测到同一文件同一行存在合并冲突，请在编辑器中确认冲突标记后重试。")
        return p_code

    # 5. 推送至远程 main 分支
    push_code, push_out = run_cmd(["git", "push", "origin", "main"])
    print(push_out)
    if push_code != 0:
        print("❌ 推送至 origin/main 失败，请检查网络或 GitHub 权限。")
        return push_code

    # 6. 获取最新 Commit 短哈希并推送到飞书群
    _, commit_hash = run_cmd(["git", "rev-parse", "--short", "HEAD"])
    feishu_msg = (
        f"**📦 `{author}` 已完成今日工作并成功上传至 GitHub `main` 主分支！**\n"
        f"- **最新版本号**：`{commit_hash}` (`origin/main`)\n"
        f"- **今日提交摘要**：{summary}\n"
        f"- **左屏交接账本**：已同步追加至 `vault/logs/DAILY-LOG.md`"
    )
    subprocess.run(
        [
            sys.executable,
            str(IM_BRIDGE_PATH),
            "--agent",
            agent_bot,
            "--event",
            "pass",
            "--story",
            f"📦 每日Git上传完成 ({commit_hash})",
            "--summary",
            feishu_msg,
            "--next",
            f"请另一位团队成员在开机时说『拉取最新代码』或运行 git pull (交接提示：{next_plan})",
        ],
        check=False,
    )
    print(f"✅ 已成功上传至 https://github.com/TTTT9-N/honghuang-roguelike (main @ {commit_hash}) 并通知飞书群！")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily Git Main Branch Sync & Feishu Handover Tool")
    parser.add_argument("--pull", action="store_true", help="晨间开机一键拉取远程 main 分支最新成果")
    parser.add_argument("--author", default="联合制作人(队友)", help="提交人身份（如：联合制作人(队友) 或 总制作人）")
    parser.add_argument("--agent", default="pm", choices=["analyst", "pm", "architect", "ux", "dev", "qa", "art", "audio"])
    parser.add_argument("--summary", default="完成今日配表、美术音频资产与看板更新", help="今日完成工作简述")
    parser.add_argument("--next", default="请总制作人拉取 main 分支进行联调验收", help="给对方的明日交接建议")
    args = parser.parse_args()

    sys.exit(sync_to_main(args.author, args.agent, args.summary, args.next, pull_only=args.pull))


if __name__ == "__main__":
    main()
