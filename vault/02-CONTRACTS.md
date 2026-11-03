---
title: 全局信号与数据结构契约锁 (横屏幸存者外壳 + Noita法术内核)
status: active
updated: 2026-11-03
---

# 🔒 02-CONTRACTS：全局信号总线与 Noita×幸存者 JSON 数据契约

> 关联导航：[[00-DASHBOARD]] | [[01-ARCHITECTURE]] | [[05-DEV-RESOURCES]]
> **⚠️ AI 铁律**：任何脚本跨模块通信必须且只能使用下方登记的 `EventBus` 信号签名；新增信号必须同步登记至此文件，**严禁擅自修改已有信号的参数类型与顺序**！

---

## 一、 核心玩法融合机制契约（清屏生存外壳 × 法术编程内核）

```mermaid
flowchart LR
    subgraph SurvivorLoop ["1. 类《吸血鬼幸存者》横屏清屏循环 (外壳)"]
        Move["1280x720 横屏左手摇杆走位"] --> AutoCast["本命法器按充能周期自动施法"]
        AutoCast --> Kill["清屏击杀环形妖兽潮 (200+对象池)"]
        Kill --> Drop["磁吸拾取灵气珠(EXP) / 残破符诏"]
        Drop --> LevelUp["升级三选一 / 开启横排法器槽位与八卦炉"]
    end

    subgraph NoitaKernel ["2. 类《Noita》法术词条合成引擎 (内核)"]
        Slots["横排法器槽位序列 (从左至右解析 Draw)"]
        T["TRIGGER 因果触发符<br>(命中/定时在落点释放子法术包)"]
        M["MULTICAST 分神多重符<br>(同时打包N个法术，支持队列回绕)"]
        Mod["MODIFIER 道纹修正符<br>(赋予穿透/雷链/毒沼/环绕)"]
        P["PROJECTILE 灵诀投射物<br>(飞剑/真火/冰针/黑洞实体)"]
        Slots --> T --> M --> Mod --> P
    end

    LevelUp -->|拖拽编排横排槽位 或 八卦炉二合一熔炼压缩| Slots
    P -->|生成 CompiledCastBlock 注入战场| AutoCast
```

---

## 二、 `EventBus.gd` 全局信号契约表 (Autoload: `EventBus`)

```gdscript
# 1. 幸存者清屏生存、神识托管挂机与怪潮生命周期信号
signal wave_started(wave_index: int, duration: float, spawn_rate: float)
signal auto_pilot_toggled(enabled: bool)
signal vfx_opacity_toggled(half_transparent: bool)
signal enemy_damaged(enemy_id: int, amount: float, is_crit: bool, element_tag: String)
signal enemy_killed(enemy_id: int, world_pos: Vector2, drop_exp: int)
signal exp_orb_collected(exp_amount: int)
signal player_level_up(new_level: int, draft_options: Array)

# 2. Noita式单本命法器 + 4格储物袋随时拖拽编译与乾坤八卦炉合成信号
signal wand_edit_mode_toggled(is_editing_paused: bool)
signal wand_slots_updated(wand_id: String, active_slot_ids: Array, bag_slot_ids: Array)
signal wand_stat_upgraded(wand_id: String, stat_key: String, delta_val: float)
signal spell_cast_triggered(origin_pos: Vector2, target_pos: Vector2, compiled_cast_block: Dictionary)
signal trigger_payload_detonated(hit_pos: Vector2, nested_cast_block: Dictionary)
signal furnace_fuse_requested(spell_id_a: String, spell_id_b: String)
signal furnace_fuse_completed(fused_spell_data: Dictionary, is_ai_generated: bool)

# 3. 洪荒大世界 AI 动态奇遇信号
signal world_node_entered(node_id: String, realm_level: int, karma_score: int)
signal ai_event_ready(event_payload: Dictionary)
signal ai_event_choice_made(event_id: String, choice_index: int, outcome: Dictionary)
```

---

## 三、 本命法器与法术原语 JSON Schema 契约 (`res://data/wands.json` & `skills.json`)

### 1. 本命法器容器与备用储物袋 Schema (`res://data/wands.json`，单本命法器 + 4格储物袋)
```json
{
  "wand_id": "wand_qingping_box",
  "name": "青萍剑匣",
  "is_shuffle": false,
  "spells_per_cast": 1,
  "capacity": 6,
  "bag_capacity": 4,
  "cast_delay": 0.15,
  "recharge_time": 0.60,
  "mana_max": 300.0,
  "mana_charge_speed": 120.0,
  "spread_deg": 0.0,
  "always_cast_spell_id": "",
  "initial_slots": ["trigger_qingping_sword", "multicast_triple", "mod_thunder_chain", "proj_samadhi_fire"],
  "initial_bag_slots": ["mod_giant_sword", "proj_xuanyin_ice"]
}
```

### 2. 法术词条原语 Schema (`res://data/skills.json`，四大 `spell_type`)
所有法术词条严格分为四类：**`PROJECTILE`（投射物）**、**`MODIFIER`（修正符）**、**`MULTICAST`（多重符）**、**`TRIGGER`（命中/定时触发器）**：

```json
{
  "spell_id": "trigger_qingping_sword",
  "name": "青萍引雷剑诀",
  "lore_desc": "通天教主剑意所化，剑气刺中妖躯瞬间引爆其后挂载的法术序列。",
  "spell_type": "TRIGGER",
  "rarity": "先天灵宝",
  "element_tag": "thunder",
  "mana_cost": 15.0,
  "cast_delay_delta": 0.05,
  "recharge_delta": 0.0,
  "base_damage": 28.0,
  "damage_mult": 1.25,
  "speed": 550.0,
  "draw_count": 1,
  "color_hex": "#A78BFA",
  "modifiers": [
    { "mod_id": "chain_lightning", "bounces": 3, "decay": 0.8 }
  ]
}
```

### 3. 编译与数值安全锁 (Hard Clamps)
1. **单次施法递归深度锁**：`TRIGGER` 嵌套最大深度强制锁定 `MAX_TRIGGER_DEPTH = 3`，防止无限套娃导致帧率崩溃。
2. **同屏投射物上限锁**：全局活跃投射物对象池上限 `MAX_ACTIVE_PROJECTILES = 150`，超出时自动将额外分裂数量折算为 `damage_mult` 伤害倍率加成。
3. **八卦炉熔炼倍率锁**：当两张词条卡在乾坤八卦炉中二合一熔炼为 1 张复合卡时（节省 1 个法器槽位），其 `damage_mult` 增幅强制 `clampf(val, 1.2, 1.8)`，最小充能时间 `recharge_time >= 0.2s`。
