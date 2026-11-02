---
title: 全局信号与数据结构契约锁
status: active
updated: 2026-11-03
---

# 🔒 02-CONTRACTS：全局信号总线与 JSON 数据契约

> 关联导航：[[00-DASHBOARD]] | [[01-ARCHITECTURE]] | [[S1.1-全局信号总线与数据加载器]]
> **⚠️ AI 铁律**：任何脚本跨模块通信必须且只能使用下方登记的 `EventBus` 信号签名；新增信号必须同步登记至此文件，**严禁擅自修改已有信号的参数类型与顺序**！

---

## 一、 `EventBus.gd` 全局信号契约表 (Autoload: `EventBus`)

```gdscript
# 1. 战斗与境界生命周期信号
signal battle_started(dungeon_id: String, wave_index: int)
signal enemy_damaged(enemy_id: int, amount: float, is_crit: bool, element_tag: String)
signal enemy_killed(enemy_id: int, world_pos: Vector2, drop_exp: int)
signal player_exp_changed(current_exp: int, max_exp: int, current_level: int)
signal realm_breakthrough_triggered(new_realm_name: String, stat_bonus: Dictionary)

# 2. 乾坤八卦炉（功法合成）信号
signal synthesis_requested(skill_id_a: String, skill_id_b: String)
signal synthesis_completed(new_skill_data: Dictionary, is_ai_generated: bool)

# 3. 洪荒大世界 AI 动态奇遇信号
signal world_node_entered(node_id: String, realm_level: int, karma_score: int)
signal ai_event_ready(event_payload: Dictionary)
signal ai_event_choice_made(event_id: String, choice_index: int, outcome: Dictionary)
```

---

## 二、 功法与合成 JSON Schema 契约 (`res://data/skills.json`)

无论是策划预配的先天功法，还是运行时由 AI (`DeepSeek 4.1f`) 动态推演合成的新功法，必须 100% 遵循以下 JSON 结构（且受硬性安全锁 Clamp 约束）：

```json
{
  "skill_id": "honghuang_zixiao_thunder_01",
  "name": "紫霄神雷剑诀",
  "lore_desc": "引九天紫霄雷霆入青萍剑气，触之神魂俱灭。",
  "rarity": "先天灵宝",
  "element_tag": "thunder",
  "cooldown": 1.2,
  "base_damage_mult": 1.45,
  "color_hex": "#A78BFA",
  "atomic_components": [
    { "comp_id": "multi_shot", "count": 3, "spread_angle": 15.0 },
    { "comp_id": "chain_lightning", "bounces": 4, "decay": 0.8 },
    { "comp_id": "paralyze_chance", "chance": 0.2, "duration": 1.0 }
  ]
}
```
- **数值安全锁 (Hard Clamps)**：
  - `base_damage_mult`：强制 `clampf(val, 0.5, 2.5)`（单次合成增幅限制在 `[1.2, 1.8]`）；
  - `cooldown`：强制 `clampf(val, 0.25, 10.0)`；
  - `atomic_components` 仅允许从以下预设白名单枚举中选择：`["single_shot", "multi_shot", "pierce", "bounce", "chain_lightning", "burn_dot", "poison_cloud", "orbit_shield", "blackhole_pull", "vampire_heal"]`。

---

## 三、 大世界 AI 奇遇 JSON Schema 契约 (`res://data/events.json`)

```json
{
  "event_id": "evt_buzhoushan_001",
  "title": "不周山巅的残破断剑",
  "narrative": "你行至不周山断崖，一柄缠绕混沌煞气的古剑正与一名重伤的巫族修士对峙...",
  "choices": [
    {
      "text": "助巫族修士镇压凶剑（正道 +10，获巫族锻体术）",
      "karma_delta": 10,
      "hp_delta_pct": -0.15,
      "reward_skill_tag": "body_shield"
    },
    {
      "text": "趁火打劫夺取凶剑本源（魔道 -15，触发精英守卫战）",
      "karma_delta": -15,
      "trigger_battle_wave": "elite_sword_spirit",
      "reward_skill_tag": "chaos_sword"
    }
  ]
}
```
