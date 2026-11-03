# @MODULE: EventBus (全局信号总线 Autoload)
# @STATUS: FROZEN_CONTRACT (严格对齐 vault/02-CONTRACTS.md，新增信号须同步登记契约)
# @DEPENDS_ON: None
# @GUARDRAIL: 严禁跨场景 get_node 硬编码引用；所有跨模块通信 100% 通过本总线发射信号；单文件 <= 200 行。
extends Node

# ============================================================================
# 1. 幸存者清屏生存、神识托管挂机与怪潮生命周期信号
# ============================================================================
@warning_ignore("unused_signal")
signal wave_started(wave_index: int, duration: float, spawn_rate: float)
@warning_ignore("unused_signal")
signal auto_pilot_toggled(enabled: bool)
@warning_ignore("unused_signal")
signal vfx_opacity_toggled(half_transparent: bool)
@warning_ignore("unused_signal")
signal enemy_damaged(enemy_id: int, amount: float, is_crit: bool, element_tag: String)
@warning_ignore("unused_signal")
signal enemy_killed(enemy_id: int, world_pos: Vector2, drop_exp: int)
@warning_ignore("unused_signal")
signal exp_orb_collected(exp_amount: int)
@warning_ignore("unused_signal")
signal player_level_up(new_level: int, draft_options: Array)

# ============================================================================
# 2. Noita式单本命法器 + 4格储物袋随时拖拽编译与乾坤八卦炉合成信号
# ============================================================================
@warning_ignore("unused_signal")
signal wand_edit_mode_toggled(is_editing_paused: bool)
@warning_ignore("unused_signal")
signal wand_slots_updated(wand_id: String, active_slot_ids: Array, bag_slot_ids: Array)
@warning_ignore("unused_signal")
signal wand_stat_upgraded(wand_id: String, stat_key: String, delta_val: float)
@warning_ignore("unused_signal")
signal spell_cast_triggered(origin_pos: Vector2, target_pos: Vector2, compiled_cast_block: Dictionary)
@warning_ignore("unused_signal")
signal trigger_payload_detonated(hit_pos: Vector2, nested_cast_block: Dictionary)
@warning_ignore("unused_signal")
signal furnace_fuse_requested(spell_id_a: String, spell_id_b: String)
@warning_ignore("unused_signal")
signal furnace_fuse_completed(fused_spell_data: Dictionary, is_ai_generated: bool)

# ============================================================================
# 3. 洪荒大世界 AI 动态奇遇信号
# ============================================================================
@warning_ignore("unused_signal")
signal world_node_entered(node_id: String, realm_level: int, karma_score: int)
@warning_ignore("unused_signal")
signal ai_event_ready(event_payload: Dictionary)
@warning_ignore("unused_signal")
signal ai_event_choice_made(event_id: String, choice_index: int, outcome: Dictionary)
