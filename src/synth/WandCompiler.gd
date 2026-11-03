# @MODULE: WandCompiler (Noita式从左至右法术编译器与八卦炉二合一熔炼内核)
# @DEPENDS_ON: DataManager.gd, EventBus.gd, AudioManager.gd
# @GUARDRAIL: 严格遵循静态类型 GDScript 4.7；单文件 <= 200 行；MAX_TRIGGER_DEPTH <= 3。
class_name WandCompiler
extends RefCounted

const MAX_TRIGGER_DEPTH: int = 3

var _fuse_counter: int = 1


func compile_next_cast(wand_state: Dictionary) -> Dictionary:
	var slots: Array = wand_state.get("active_slots", []) as Array
	var non_empty: Array[String] = []
	for s: Variant in slots:
		var sid: String = str(s)
		if sid != "" and DataManager.spells_by_id.has(sid):
			non_empty.append(sid)

	if non_empty.is_empty():
		return {"projectiles": [], "cast_delay": 0.25, "recharged": true, "wrapped": false}

	var cursor: int = int(wand_state.get("cursor", 0))
	var is_shuffle: bool = bool(wand_state.get("is_shuffle", false))
	if cursor >= non_empty.size() or cursor < 0:
		cursor = 0
		if is_shuffle:
			non_empty.shuffle()

	var context: Dictionary = {
		"deck": non_empty,
		"cursor": cursor,
		"wrapped": false,
		"mana_left": float(wand_state.get("current_mana", 300.0)),
		"cast_delay": float(wand_state.get("cast_delay", 0.15)),
		"recharge_delta": 0.0,
		"spread_deg": float(wand_state.get("spread_deg", 0.0)),
	}

	var base_mods: Array[Dictionary] = []
	var always_id: String = str(wand_state.get("always_cast_spell_id", ""))
	if always_id != "" and DataManager.spells_by_id.has(always_id):
		base_mods.append(DataManager.get_spell(always_id))

	var draws: int = maxi(int(wand_state.get("spells_per_cast", 1)), 1)
	var projs: Array[Dictionary] = _draw_spell_group(context, draws, base_mods.duplicate(true), 0)

	wand_state["cursor"] = int(context["cursor"])
	wand_state["current_mana"] = float(context["mana_left"])
	var reached_end: bool = int(context["cursor"]) >= non_empty.size() or bool(context["wrapped"])
	if reached_end:
		wand_state["cursor"] = 0
	if bool(context["wrapped"]):
		AudioManager.play_sfx("sfx_wand_wrap")

	return {
		"projectiles": projs,
		"cast_delay": maxf(float(context["cast_delay"]), 0.04),
		"recharge_delta": float(context["recharge_delta"]),
		"recharged": reached_end,
		"wrapped": bool(context["wrapped"]),
	}


func _draw_spell_group(
	ctx: Dictionary,
	draw_count: int,
	inherited_mods: Array[Dictionary],
	depth: int
) -> Array[Dictionary]:
	var result_projs: Array[Dictionary] = []
	var active_mods: Array[Dictionary] = inherited_mods.duplicate(true)
	var remaining: int = draw_count
	var deck: Array = ctx["deck"] as Array
	var safety: int = 0

	while remaining > 0 and safety < 24:
		safety += 1
		var cur: int = int(ctx["cursor"])
		if cur >= deck.size():
			if not bool(ctx["wrapped"]) and cur > 0:
				ctx["wrapped"] = true
				ctx["cursor"] = 0
				cur = 0
			else:
				break

		var sid: String = str(deck[cur])
		ctx["cursor"] = cur + 1
		var spell: Dictionary = DataManager.get_spell(sid)
		if spell.is_empty():
			remaining -= 1
			continue

		var mana_cost: float = float(spell.get("mana_cost", 10.0))
		if float(ctx["mana_left"]) < mana_cost and result_projs.size() > 0:
			remaining -= 1
			continue
		ctx["mana_left"] = maxf(0.0, float(ctx["mana_left"]) - mana_cost)
		ctx["cast_delay"] = float(ctx["cast_delay"]) + float(spell.get("cast_delay_delta", 0.0))
		ctx["recharge_delta"] = float(ctx["recharge_delta"]) + float(spell.get("recharge_delta", 0.0))

		var stype: String = str(spell.get("spell_type", "PROJECTILE"))
		if stype == "MODIFIER":
			active_mods.append(spell)
		elif stype == "MULTICAST":
			var extra: int = maxi(int(spell.get("draw_count", 2)), 1)
			remaining += (extra - 1)
			ctx["spread_deg"] = float(ctx["spread_deg"]) + float(spell.get("spread_deg", 6.0))
		elif stype == "TRIGGER":
			remaining -= 1
			var proj_node: Dictionary = _build_projectile_node(spell, active_mods, float(ctx["spread_deg"]))
			if depth < MAX_TRIGGER_DEPTH:
				var sub_draws: int = maxi(int(spell.get("draw_count", 1)), 1)
				proj_node["on_hit_payload"] = _draw_spell_group(ctx, sub_draws, active_mods, depth + 1)
			result_projs.append(proj_node)
		else:
			remaining -= 1
			result_projs.append(_build_projectile_node(spell, active_mods, float(ctx["spread_deg"])))

	if result_projs.is_empty() and not active_mods.is_empty():
		var fallback: Dictionary = DataManager.get_spell("proj_taiyi_gold_sword")
		if not fallback.is_empty():
			result_projs.append(_build_projectile_node(fallback, active_mods, float(ctx["spread_deg"])))

	return result_projs


func _build_projectile_node(
	base_spell: Dictionary,
	mods: Array[Dictionary],
	spread_deg: float
) -> Dictionary:
	var dmg: float = float(base_spell.get("base_damage", 24.0))
	var mult: float = float(base_spell.get("damage_mult", 1.0))
	var speed: float = float(base_spell.get("speed", 500.0))
	var col_primary: String = str(base_spell.get("color_hex", "#F87171"))
	var col_secondary: String = str(base_spell.get("secondary_color_hex", col_primary))
	var combined_mods: Array = (base_spell.get("modifiers", []) as Array).duplicate(true)

	for m: Dictionary in mods:
		mult *= float(m.get("damage_mult", 1.15))
		col_secondary = str(m.get("color_hex", col_secondary))
		for sub_m: Variant in (m.get("modifiers", []) as Array):
			combined_mods.append(sub_m)

	return {
		"spell_id": str(base_spell.get("spell_id", "proj_taiyi_gold_sword")),
		"name": str(base_spell.get("name", "太乙庚金剑")),
		"element_tag": str(base_spell.get("element_tag", "metal")),
		"trigger_cond": str(base_spell.get("trigger_condition", "on_hit")),
		"damage": dmg * mult,
		"speed": speed,
		"spread_deg": spread_deg,
		"primary_color": col_primary,
		"secondary_color": col_secondary,
		"dual_tone": 1.0 if col_primary != col_secondary else 0.0,
		"modifiers": combined_mods,
		"on_hit_payload": [],
	}


func fuse_two_spells(spell_id_a: String, spell_id_b: String) -> Dictionary:
	var sa: Dictionary = DataManager.get_spell(spell_id_a)
	var sb: Dictionary = DataManager.get_spell(spell_id_b)
	if sa.is_empty() or sb.is_empty(): return {}
	var raw_mult: float = float(sa.get("damage_mult", 1.2)) * float(sb.get("damage_mult", 1.2))
	var clamped_mult: float = DataManager.clamp_fused_multiplier(raw_mult)
	var base_dmg: float = clampf(maxf(float(sa.get("base_damage", 28.0)), float(sb.get("base_damage", 28.0))) * 1.15, 18.0, 85.0)
	var merged_mods: Array = (sa.get("modifiers", []) as Array).duplicate(true)
	for m: Variant in (sb.get("modifiers", []) as Array): merged_mods.append(m)

	var fused_id: String = "fused_bagua_%d" % _fuse_counter
	_fuse_counter += 1
	var name_a: String = str(sa.get("name", "古法")).substr(0, 2)
	var name_b: String = str(sb.get("name", "神通")).substr(0, 2)
	var out_type: String = "TRIGGER" if (str(sa.get("spell_type")) == "TRIGGER" or str(sb.get("spell_type")) == "TRIGGER") else "PROJECTILE"

	var fused: Dictionary = {
		"spell_id": fused_id,
		"name": "【神通·%s%s】" % [name_a, name_b],
		"lore_desc": "乾坤八卦炉二合一熔炼神通，融合『%s』与『%s』本源道纹。" % [sa.get("name", ""), sb.get("name", "")],
		"spell_type": out_type,
		"rarity": "混沌至宝",
		"element_tag": str(sa.get("element_tag", "thunder")),
		"mana_cost": (float(sa.get("mana_cost", 15.0)) + float(sb.get("mana_cost", 15.0))) * 0.65,
		"cast_delay_delta": -0.02,
		"recharge_delta": 0.0,
		"base_damage": base_dmg,
		"damage_mult": clamped_mult,
		"speed": maxf(float(sa.get("speed", 520.0)), float(sb.get("speed", 520.0))),
		"draw_count": 1 if out_type == "TRIGGER" else 0,
		"color_hex": str(sa.get("color_hex", "#C084FC")),
		"secondary_color_hex": str(sb.get("color_hex", "#F87171")),
		"modifiers": merged_mods,
	}
	DataManager.spells_by_id[fused_id] = fused
	EventBus.furnace_fuse_completed.emit(fused, false)
	return fused
