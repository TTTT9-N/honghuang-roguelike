#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》Task-Master MCP ⇄ 左屏 Obsidian 五列看板双向融合适配器 (tm_obsidian_sync.py)

功能特性：
1. --to-obsidian (默认)：将 .taskmaster/tasks/tasks.json 与 complexity-report.json 的状态、复杂度评分同步至左屏 vault/stories/*.md 与 vault/00-KANBAN.md 五列看板。
2. --to-tm：将左屏 Obsidian 00-KANBAN.md 中鼠标拖拽后的列状态反向同步回 .taskmaster/tasks/tasks.json 及故事卡 YAML。
3. --set-status <id> <status>：一键同时修改 Task-Master 与左屏 Obsidian 五列看板状态（支持自动识别 A轨#需QA / B轨#免QA 跳级规则），并联动飞书 6 大独立 Bot 播报。
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TM_TASKS_PATH = PROJECT_ROOT / ".taskmaster" / "tasks" / "tasks.json"
TM_REPORT_PATH = PROJECT_ROOT / ".taskmaster" / "reports" / "task-complexity-report.json"
STORIES_DIR = PROJECT_ROOT / "vault" / "stories"
KANBAN_PATH = PROJECT_ROOT / "vault" / "00-KANBAN.md"
IM_BRIDGE_PATH = PROJECT_ROOT / "tools" / "im_sync_bridge.py"

# 卡片在 00-KANBAN.md 中的固定展示元数据
CARD_KANBAN_LINE = {
    "S1.0": "- [{chk}] [[S1.0-洪荒视觉风格与大创申报准备]] #Week1 #1280x720横屏HUD与视听规范 #免QA直达 @04-UX @07-Art @08-Audio",
    "S1.1": "- [{chk}] [[S1.1-全局信号总线与数据加载器]] #Week1 #单法器储物袋与23原语基座 #需QA @03-Architect @01-Analyst @05-Dev @06-QA",
    "S1.2": "- [{chk}] [[S1.2-横屏幸存者清屏与自动索敌战斗]] #Week1 #10波兽潮夔牛Boss与神识挂机 #需QA @05-Dev @01-Analyst @06-QA",
    "S1.3": "- [{chk}] [[S1.3-八卦乾坤炉功法合成系统]] #Week1 #Noita编译回绕与随时拖拽储物袋 #需QA @05-Dev @04-UX @06-QA",
    "S1.5": "- [{chk}] [[S1.5-八大道纹实机机制与夔牛Boss技能阶段]] #Week1.5 #八大道纹物理化与Boss技能 #需QA @03-Architect @05-Dev @01-Analyst @08-Audio @06-QA",
    "S1.6": "- [{chk}] [[S1.6-Noita触发连线可视化与八卦炉选卡面板]] #Week1.5 #触发包裹括号线与八卦炉选卡UI #需QA @04-UX @07-Art @05-Dev @06-QA",
    "S1.4": "- [{chk}] [[S1.4-洪荒山海舆图AI动态奇遇]] #Week2 #山海奇遇改法器与QA全链路回归 #需QA @01-Analyst @05-Dev @06-QA",
}

STORY_ID_TO_TM_ID = {"S1.0": 1, "S1.1": 2, "S1.2": 3, "S1.3": 4, "S1.4": 5, "S1.5": 6, "S1.6": 7}
TM_ID_TO_STORY_ID = {v: k for k, v in STORY_ID_TO_TM_ID.items()}

# Obsidian 五列状态 ⇄ Task-Master 状态映射
OBSIDIAN_TO_TM_STATUS = {
    "backlog": "pending",
    "in-progress": "in-progress",
    "qa": "review",
    "review": "review",
    "done": "done",
}


def find_story_file(story_id: str) -> Path | None:
    for p in STORIES_DIR.glob(f"{story_id}-*.md"):
        return p
    return None


def read_story_meta(story_id: str) -> dict:
    p = find_story_file(story_id)
    if not p:
        return {"status": "backlog", "qa_required": story_id != "S1.0"}
    text = p.read_text(encoding="utf-8")
    status_m = re.search(r"^status:\s*(\S+)", text, re.MULTILINE)
    qa_m = re.search(r"^qa_required:\s*(true|false)", text, re.MULTILINE)
    return {
        "path": p,
        "status": status_m.group(1) if status_m else "backlog",
        "qa_required": (qa_m.group(1) == "true") if qa_m else (story_id != "S1.0"),
    }


def update_story_yaml(story_id: str, new_status: str, complexity: int | None = None) -> None:
    p = find_story_file(story_id)
    if not p:
        return
    text = p.read_text(encoding="utf-8")
    text = re.sub(r"^(status:\s*)\S+", rf"\g<1>{new_status}", text, count=1, flags=re.MULTILINE)
    if complexity is not None:
        if re.search(r"^complexity_score:\s*\d+", text, re.MULTILINE):
            text = re.sub(r"^(complexity_score:\s*)\d+", rf"\g<1>{complexity}", text, count=1, flags=re.MULTILINE)
    p.write_text(text, encoding="utf-8")


def render_kanban(story_statuses: dict[str, str]) -> None:
    lanes: dict[str, list[str]] = {
        "backlog": [],
        "in-progress": [],
        "qa": [],
        "review": [],
        "done": [
            "- [x] [[01-ARCHITECTURE]] Godot 4.7.2 (1280x720横屏) + BMAD + 双屏协同基座初始化 #Week1",
            "- [x] [[05-DEV-RESOURCES]] 幸存者×Noita 教程、CC0免商素材与开源仓库归档 #Week1",
        ],
    }
    for sid in ["S1.0", "S1.1", "S1.2", "S1.3", "S1.4"]:
        st = story_statuses.get(sid, "backlog")
        if st not in lanes:
            st = "backlog"
        chk = "x" if st == "done" else " "
        line = CARD_KANBAN_LINE[sid].format(chk=chk)
        lanes[st].append(line)

    content = f"""---

kanban-plugin: board

---

## 📋 待办 (Backlog)

{chr(10).join(lanes["backlog"])}


## 🔥 进行中 (In Progress)

{chr(10).join(lanes["in-progress"])}


## 🛡️ QA测试 (QA Gate)

{chr(10).join(lanes["qa"])}


## 🧪 待验收 (Human Review)

{chr(10).join(lanes["review"])}


## ✅ 已完成 (Done)

{chr(10).join(lanes["done"])}


%% kanban:settings
```
{{"kanban-plugin":"board","lane-width":240,"show-checkboxes":true,"list-collapse":[false,false,false,false,false]}}
```
%%
"""
    KANBAN_PATH.write_text(content, encoding="utf-8")


def parse_kanban_lanes() -> dict[str, str]:
    if not KANBAN_PATH.exists():
        return {sid: "backlog" for sid in STORY_ID_TO_TM_ID}
    text = KANBAN_PATH.read_text(encoding="utf-8")
    current_lane = "backlog"
    result: dict[str, str] = {}
    for line in text.splitlines():
        if "## 📋 待办" in line:
            current_lane = "backlog"
        elif "## 🔥 进行中" in line:
            current_lane = "in-progress"
        elif "## 🛡️ QA测试" in line:
            current_lane = "qa"
        elif "## 🧪 待验收" in line:
            current_lane = "review"
        elif "## ✅ 已完成" in line:
            current_lane = "done"
        else:
            m = re.search(r"\[\[(S1\.\d)-", line)
            if m:
                result[m.group(1)] = current_lane
    return result


def sync_tm_to_obsidian() -> None:
    if not TM_TASKS_PATH.exists():
        print("[ERROR] .taskmaster/tasks/tasks.json 不存在")
        return
    tm_data = json.loads(TM_TASKS_PATH.read_text(encoding="utf-8"))
    tasks = tm_data.get("master", {}).get("tasks", [])

    complexity_map: dict[int, int] = {}
    if TM_REPORT_PATH.exists():
        rep = json.loads(TM_REPORT_PATH.read_text(encoding="utf-8"))
        for item in rep.get("complexityAnalysis", []):
            complexity_map[item["taskId"]] = item["complexityScore"]

    current_lanes = parse_kanban_lanes()
    new_lanes: dict[str, str] = {}

    for t in tasks:
        tid = t["id"]
        sid = TM_ID_TO_STORY_ID.get(tid)
        if not sid:
            continue
        tm_st = t.get("status", "pending")
        meta = read_story_meta(sid)
        if tm_st == "pending":
            obs_st = "backlog"
        elif tm_st == "in-progress":
            obs_st = "in-progress"
        elif tm_st == "review":
            # 若原已在 review 则保持 review，否则按 A/B 轨道决定进 qa 还是直接进 review
            if current_lanes.get(sid) == "review" or not meta["qa_required"]:
                obs_st = "review"
            else:
                obs_st = "qa"
        elif tm_st == "done":
            obs_st = "done"
        else:
            obs_st = "backlog"

        new_lanes[sid] = obs_st
        update_story_yaml(sid, obs_st, complexity_map.get(tid))

    render_kanban(new_lanes)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"[Sync OK] Task-Master -> Obsidian 同步完成: {new_lanes}")


def sync_obsidian_to_tm() -> None:
    lanes = parse_kanban_lanes()
    if not TM_TASKS_PATH.exists():
        return
    tm_data = json.loads(TM_TASKS_PATH.read_text(encoding="utf-8"))
    tasks = tm_data.get("master", {}).get("tasks", [])

    for t in tasks:
        sid = TM_ID_TO_STORY_ID.get(t["id"])
        if sid and sid in lanes:
            obs_st = lanes[sid]
            update_story_yaml(sid, obs_st)
            t["status"] = OBSIDIAN_TO_TM_STATUS.get(obs_st, "pending")

    tm_data["master"]["metadata"]["updated"] = datetime.now(timezone.utc).isoformat()
    TM_TASKS_PATH.write_text(json.dumps(tm_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"[Sync OK] Obsidian -> Task-Master 反向同步完成: {lanes}")


def set_unified_status(target: str, new_obs_status: str, notify_agent: str | None = None, summary: str = "") -> None:
    sid = target.upper() if target.upper().startswith("S") else TM_ID_TO_STORY_ID.get(int(target), "S1.1")
    meta = read_story_meta(sid)

    # B轨 (#免QA) 智能跳级保护：若被设为 qa，自动跳过 qa 直达 review
    if new_obs_status == "qa" and not meta["qa_required"]:
        sys.stdout.reconfigure(encoding="utf-8")
        print(f"[B轨跳级] {sid} 为 #免QA 任务，自动跳过『🛡️ QA测试』直达『🧪 待验收 (review)』！")
        new_obs_status = "review"

    lanes = parse_kanban_lanes()
    lanes[sid] = new_obs_status
    render_kanban(lanes)
    update_story_yaml(sid, new_obs_status)
    sync_obsidian_to_tm()

    if notify_agent:
        ev_map = {
            "in-progress": "start",
            "qa": "review",
            "review": "pass" if meta["qa_required"] else "review",
            "done": "pass",
            "backlog": "update",
        }
        ev = ev_map.get(new_obs_status, "update")
        msg = summary or f"任务 {sid} 状态已同步更新为：{new_obs_status}（Task-Master 与左屏 Obsidian 看板已双向对齐）"
        subprocess.run(
            [sys.executable, str(IM_BRIDGE_PATH), "--agent", notify_agent, "--event", ev, "--story", sid, "--summary", msg],
            check=False,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Task-Master <-> Obsidian Bidirectional Sync Adapter")
    parser.add_argument("--to-obsidian", action="store_true", help="将 Task-Master 数据同步至左屏 Obsidian")
    parser.add_argument("--to-tm", action="store_true", help="将左屏 Obsidian 看板状态反向同步至 Task-Master")
    parser.add_argument("--set-status", nargs=2, metavar=("ID_OR_STORY", "STATUS"), help="统一设置状态: backlog|in-progress|qa|review|done")
    parser.add_argument("--notify-agent", choices=["analyst", "pm", "architect", "ux", "dev", "qa", "art", "audio"], default=None)
    parser.add_argument("--summary", default="")
    args = parser.parse_args()

    if args.set_status:
        set_unified_status(args.set_status[0], args.set_status[1], args.notify_agent, args.summary)
    elif args.to_tm:
        sync_obsidian_to_tm()
    else:
        sync_tm_to_obsidian()


if __name__ == "__main__":
    main()
