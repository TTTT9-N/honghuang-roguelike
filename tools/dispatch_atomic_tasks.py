#!/usr/bin/env python3
"""
《像素修仙：洪荒肉鸽》8大Agent原子任务卡一键分发与飞书群列队领命脚本 (tools/dispatch_atomic_tasks.py)
"""

import re
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = PROJECT_ROOT / "vault" / "agents"
BRIDGE_PATH = PROJECT_ROOT / "tools" / "im_sync_bridge.py"

AGENT_TASKS = {
    "pm": {
        "md": "Agent-02-PM.md",
        "status": "🔥 统筹中：S1.0 & S1.1 首波双线推进",
        "items": [
            "- [x] **[07-GAMEPLAY-DESIGN]** 与总制作人对齐三大核心定案并拆解 S1.0~S1.4 共 12 项原子子任务分发全员",
            "- [ ] **[看板监控]** 跟踪 Wave 1（S1.0 视听交互 & S1.1 数据信号基座）流转与 A/B 轨验收",
        ],
        "feishu_msg": (
            "📢 **PM 总控播报：总制作人三大核心构筑定案已锁定，全员原子任务卡分发完毕！**\n"
            "1. **定案一（随时调整槽位）**：局内允许随时点击法器栏（自动触发时停）拖拽调整槽位顺序，松手即刻重编译生效；\n"
            "2. **定案二（单法器+储物袋）**：采用「1把主战本命法器(6~8格) + 4格备用储物袋」架构；\n"
            "3. **定案三（纯正编程池）**：升级三选一采用「四大原语符诏卡 + 本命法器淬炼词条」混合奖池。\n"
            "👉 左屏看板已将「S1.0」与「S1.1」拨入 **🔥 进行中**，8 大 Agent 立即按序领命！"
        ),
    },
    "architect": {
        "md": "Agent-03-Architect.md",
        "status": "✅ S1.1-T1 契约已锁定 | 护航 S1.1~S1.4",
        "items": [
            "- [x] **[S1.1-T1 · P0]** 在 `vault/02-CONTRACTS.md` 锁定 `wand_edit_mode_toggled`、`wand_slots_updated(wand_id, active_slot_ids, bag_slot_ids)`、`wand_stat_upgraded`、`auto_pilot_toggled` 信号契约",
            "- [ ] **[架构护航]** 监督 S1.1~S1.4 严格遵守单文件 <=200 行与零跨场景硬编码引用",
        ],
        "feishu_msg": (
            "🫡 **Architect 已领受并率先完成前置契约锁「S1.1-T1」！**\n"
            "• 已在「vault/02-CONTRACTS.md」正式锁定「随时时停调槽位 (wand_edit_mode_toggled)」、「主槽+4格储物袋同步 (wand_slots_updated)」与「神识托管挂机 (auto_pilot_toggled)」全局信号签名与 JSON Schema，下游 @Dev 与 @Analyst 可直接按契约施工！"
        ),
    },
    "analyst": {
        "md": "Agent-01-Analyst.md",
        "status": "🔥 执行中：S1.1-T2 (wands.json & skills.json)",
        "items": [
            "- [ ] **[S1.1-T2 · P0 立即执行]** 编写 `res://data/wands.json`（单本命法器『青萍剑匣』6格主槽+4格储物袋）与 `res://data/skills.json`（23张四大原语符诏卡 + 6项三选一法器淬炼词条，总体积 <=50KB）",
            "- [ ] **[S1.2-T2 · P1 待命]** 编写 `res://data/monsters.json`（第1~10波洪荒妖兽与第5/10波夔牛妖王参数）",
            "- [ ] **[S1.4-T1 · P2 待命]** 编写 `res://data/events.json`（30~50条山海经奇遇分支库，联动扩槽与洗除乱序）",
        ],
        "feishu_msg": (
            "🫡 **Analyst 已领受原子任务卡「S1.1-T2」！**\n"
            "• **当前首优任务**：编写「res://data/wands.json」（单本命法器『青萍剑匣』6格主槽 + 4格备用储物袋）与「res://data/skills.json」（23张四大原语符诏 + 6项三选一法器淬炼词条，严控 <=50KB）。\n"
            "• **后续待命**：「S1.2-T2」洪荒妖兽波次配表、「S1.4-T1」山海经奇遇库。"
        ),
    },
    "ux": {
        "md": "Agent-04-UX.md",
        "status": "🔥 执行中：S1.0-T1 (1280x720横屏HUD与储物袋拖拽规范)",
        "items": [
            "- [ ] **[S1.0-T1 · P0 立即执行]** 制定 1280×720 横屏 HUD 坐标图（顶部单本命法器 6~8 格槽位 + 4 格备用储物袋随时时停拖拽交互 + 左下虚拟摇杆与神识托管开关 + 右上微信胶囊避让与灵光护目50%开关）",
            "- [ ] **[S1.3-T2 · P1 待命]** 协同 Dev 实装 `WandSlotBarUI.gd` 拖拽磁吸与触发包裹连线高亮",
        ],
        "feishu_msg": (
            "🫡 **UX/UI 已领受原子任务卡「S1.0-T1」！**\n"
            "• **核心交付**：1280×720 横屏 HUD 坐标布局（顶部居中单本命法器 6~8 格 + 4 格备用储物袋随时时停拖拽区、左下摇杆与「神识托管」挂机开关、右上微信胶囊安全区与「灵光护目 50% 半透明」开关）。完成后按 B轨(#免QA) 直呈待验收！"
        ),
    },
    "art": {
        "md": "Agent-07-Art.md",
        "status": "🔥 执行中：S1.0-T2 (250KB母图集与四类原语色卡)",
        "items": [
            "- [ ] **[S1.0-T2 · P0 立即执行]** 整合 256×256 灰度像素母图集（<=250KB，Nearest采样）、四类原语边框色卡（紫金/青蓝/翠绿/赤红）及双色流光染色 `.gdshader` 规范",
        ],
        "feishu_msg": (
            "🫡 **Art 已领受原子任务卡「S1.0-T2」！**\n"
            "• **核心交付**：256×256 灰度像素母图集（严控 <=250KB）、Noita 四类法术原语边框色卡（TRIGGER紫金 / MULTICAST青蓝 / MODIFIER翠绿 / PROJECTILE赤红）与双色流光染色 Shader！"
        ),
    },
    "audio": {
        "md": "Agent-08-Audio.md",
        "status": "🔥 执行中：S1.0-T3 (350KB 12原子音效与防爆音清单)",
        "items": [
            "- [ ] **[S1.0-T3 · P0 立即执行]** 输出 `res://data/audio_manifest.json`（15s国风前奏Loop + 12个短OGG原子音效 <=350KB，锁死 max_polyphony=3、45ms冷却与灵气珠连拾 Pitch 阶梯递增）",
        ],
        "feishu_msg": (
            "🫡 **Audio 已领受原子任务卡「S1.0-T3」！**\n"
            "• **核心交付**：「res://data/audio_manifest.json」音频资产与防爆音参数清单（12个短OGG原子音效 <=350KB、同屏并发锁 max_polyphony=3、灵气珠连拾半音阶 Pitch 上扬）！"
        ),
    },
    "dev": {
        "md": "Agent-05-Dev.md",
        "status": "🔥 执行中：S1.1-T3 (EventBus.gd & DataManager.gd)",
        "items": [
            "- [ ] **[S1.1-T3 · P0 立即执行]** 编写 `res://src/core/EventBus.gd` 与 `DataManager.gd`（Autoload 全局挂载，校验加载 `wands.json` 与 `skills.json`）",
            "- [ ] **[S1.2-T1~T3 · P1 待命]** 实现手动/神识托管双模移动、200怪对象池、150弹幕池(万剑归一)与三选一抽取器",
            "- [ ] **[S1.3-T1~T3 · P1 待命(调Codex)]** 实现 `WandCompiler.gd`（左结合/触发打包<=3/周天回绕）、随时时停拖拽储物袋 UI 与 `BaguaFurnace.gd` 二合一压缩",
        ],
        "feishu_msg": (
            "🫡 **Dev 已领受原子任务卡「S1.1-T3」！**\n"
            "• **当前首优任务**：编写「res://src/core/EventBus.gd」与「DataManager.gd」并挂载 Autoload，对接 @Analyst 的 `wands.json` 与 `skills.json`；后续按序推进「S1.2」（幸存者+神识托管+万剑归一）与「S1.3」（调本机 Codex 攻坚 `WandCompiler.gd` 与随时拖拽储物袋）！"
        ),
    },
    "qa": {
        "md": "Agent-06-QA.md",
        "status": "🛡️ 门禁值守中：等待 S1.1 提测 & 准备 S1.4-T3 回归脚本",
        "items": [
            "- [ ] **[S1.1-T3 门禁]** 对 S1.1 执行 Godot 4.7.2 无头编译、契约信号对齐与 23 原语 JSON Schema 核验",
            "- [ ] **[S1.4-T3 · P2]** 编写 `res://tests/RegressionRunner.gd` 自动化回归断言脚本",
        ],
        "feishu_msg": (
            "🫡 **QA 已领受门禁值守任务！**\n"
            "• 四道自动化质量门禁已锁定：一旦 @Dev 与 @Analyst 完成「S1.1」，我将立即在后台运行 Godot 4.7.2 无头编译、核对单法器+4格储物袋 Schema 与 [1.2, 1.8] 倍率锁，通过后移交总制作人终审！"
        ),
    },
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    for role, info in AGENT_TASKS.items():
        p = AGENTS_DIR / info["md"]
        if p.exists():
            txt = p.read_text(encoding="utf-8")
            txt = re.sub(
                r"^(task_status:\s*).*$",
                f'\\g<1>"{info["status"]}"',
                txt,
                count=1,
                flags=re.MULTILINE,
            )
            txt = re.split(r"\n## 📋 当前已分配原子任务清单", txt)[0].rstrip()
            tasks_block = "\n\n## 📋 当前已分配原子任务清单 (Assigned Atomic Tasks)\n" + "\n".join(info["items"]) + "\n"
            p.write_text(txt + tasks_block, encoding="utf-8")

    order = ["pm", "architect", "analyst", "ux", "art", "audio", "dev", "qa"]
    for r in order:
        subprocess.run(
            [
                sys.executable,
                str(BRIDGE_PATH),
                "--agent",
                r,
                "--event",
                "pass" if r == "pm" else "start",
                "--story",
                f"📌 原子任务卡分发领命：{r.upper()}",
                "--summary",
                AGENT_TASKS[r]["feishu_msg"],
                "--next",
                "已同步至左屏 vault/agents/ 个人档案卡与 00-KANBAN.md",
            ],
            check=False,
        )
        time.sleep(0.25)


if __name__ == "__main__":
    main()
