# @MODULE: DataManager (法器、4格储物袋与23法术原语数据加载器 Autoload)
# @STATUS: ACTIVE (严格遵循 vault/02-CONTRACTS.md JSON Schema 与安全锁)
# @DEPENDS_ON: EventBus.gd, res://data/wands.json, res://data/skills.json
# @GUARDRAIL: 强制校验四大 spell_type 枚举；强制 Clamp 合成倍率 [1.2, 1.8] 与最小回气 >= 0.2s；单文件 <= 200 行。
extends Node

const WANDS_JSON_PATH: String = "res://data/wands.json"
const SKILLS_JSON_PATH: String = "res://data/skills.json"
const MONSTERS_JSON_PATH: String = "res://data/monsters.json"
const VALID_SPELL_TYPES: Array[String] = ["TRIGGER", "MULTICAST", "MODIFIER", "PROJECTILE"]
const MIN_RECHARGE_TIME: float = 0.20
const MIN_FUSE_MULT: float = 1.20
const MAX_FUSE_MULT: float = 1.80
const MAX_ACTIVE_PROJECTILES: int = 150
const MAX_TRIGGER_DEPTH: int = 3

var wands_by_id: Dictionary = {}
var spells_by_id: Dictionary = {}
var wand_upgrades_by_id: Dictionary = {}
var monsters_by_id: Dictionary = {}
var waves_config: Array[Dictionary] = []
var default_wand_id: String = "wand_qingping_box"
var is_loaded: bool = false


func _ready() -> void:
	load_all_data()
	var ok: bool = run_self_test()
	if not ok:
		push_error("[DataManager] Self-test failed! Check JSON schemas.")


func load_all_data() -> bool:
	wands_by_id.clear()
	spells_by_id.clear()
	wand_upgrades_by_id.clear()

	var wands_raw: Dictionary = _load_json_dict(WANDS_JSON_PATH)
	default_wand_id = str(wands_raw.get("default_wand_id", "wand_qingping_box"))
	var wand_list: Array = wands_raw.get("wands", [])
	for item: Variant in wand_list:
		if item is Dictionary:
			var w: Dictionary = (item as Dictionary).duplicate(true)
			var wid: String = str(w.get("wand_id", ""))
			if wid != "":
				w["capacity"] = clampi(int(w.get("capacity", 6)), 1, 10)
				w["bag_capacity"] = 4
				w["recharge_time"] = maxf(float(w.get("recharge_time", 0.5)), MIN_RECHARGE_TIME)
				wands_by_id[wid] = w

	var skills_raw: Dictionary = _load_json_dict(SKILLS_JSON_PATH)
	var spell_list: Array = skills_raw.get("spells", [])
	for item: Variant in spell_list:
		if item is Dictionary:
			var s: Dictionary = (item as Dictionary).duplicate(true)
			var sid: String = str(s.get("spell_id", ""))
			var stype: String = str(s.get("spell_type", ""))
			if sid != "" and VALID_SPELL_TYPES.has(stype):
				s["damage_mult"] = clampf(float(s.get("damage_mult", 1.0)), 0.5, MAX_FUSE_MULT)
				spells_by_id[sid] = s
			else:
				push_error("[DataManager] Invalid spell entry or spell_type: " + sid)

	var up_list: Array = skills_raw.get("wand_upgrades", [])
	for item: Variant in up_list:
		if item is Dictionary:
			var u: Dictionary = (item as Dictionary).duplicate(true)
			var uid: String = str(u.get("upgrade_id", ""))
			if uid != "":
				wand_upgrades_by_id[uid] = u

	monsters_by_id.clear()
	waves_config.clear()
	var mon_raw: Dictionary = _load_json_dict(MONSTERS_JSON_PATH)
	for m_item: Variant in (mon_raw.get("monsters", []) as Array):
		if m_item is Dictionary:
			var m: Dictionary = (m_item as Dictionary).duplicate(true)
			var mid: String = str(m.get("monster_id", ""))
			if mid != "":
				monsters_by_id[mid] = m
	for w_item: Variant in (mon_raw.get("waves", []) as Array):
		if w_item is Dictionary:
			waves_config.append((w_item as Dictionary).duplicate(true))

	is_loaded = (wands_by_id.size() > 0 and spells_by_id.size() > 0 and monsters_by_id.size() > 0)
	return is_loaded


func _load_json_dict(res_path: String) -> Dictionary:
	if not FileAccess.file_exists(res_path):
		push_error("[DataManager] File not found: " + res_path)
		return {}
	var file: FileAccess = FileAccess.open(res_path, FileAccess.READ)
	if file == null:
		return {}
	var content: String = file.get_as_text()
	var parsed: Variant = JSON.parse_string(content)
	if parsed is Dictionary:
		return parsed as Dictionary
	push_error("[DataManager] Invalid JSON root in: " + res_path)
	return {}


func get_wand(wand_id: String = "") -> Dictionary:
	var target_id: String = wand_id if wand_id != "" else default_wand_id
	if wands_by_id.has(target_id):
		return (wands_by_id[target_id] as Dictionary).duplicate(true)
	return {}


func get_spell(spell_id: String) -> Dictionary:
	if spells_by_id.has(spell_id):
		return (spells_by_id[spell_id] as Dictionary).duplicate(true)
	return {}


func get_spells_by_type(spell_type: String) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for sid: Variant in spells_by_id.keys():
		var s: Dictionary = spells_by_id[sid] as Dictionary
		if str(s.get("spell_type", "")) == spell_type:
			result.append(s.duplicate(true))
	return result


func clamp_fused_multiplier(raw_mult: float) -> float:
	return clampf(raw_mult, MIN_FUSE_MULT, MAX_FUSE_MULT)


func roll_level_up_draft(count: int = 3, upgrade_chance: float = 0.25) -> Array[Dictionary]:
	"""纯正法术编程池 + 法器淬炼改造三选一不放回混合抽取器 (已按 Codex 审计修复重复抽卡问题)"""
	var safe_count: int = clampi(count, 1, 6)
	var safe_chance: float = clampf(upgrade_chance, 0.0, 1.0)
	var options: Array[Dictionary] = []
	var spell_pool: Array = spells_by_id.keys().duplicate()
	var up_pool: Array = wand_upgrades_by_id.keys().duplicate()
	spell_pool.shuffle()
	up_pool.shuffle()
	for _i: int in range(safe_count):
		if up_pool.size() > 0 and (spell_pool.is_empty() or randf() < safe_chance):
			var uk: String = str(up_pool.pop_back())
			var item: Dictionary = (wand_upgrades_by_id[uk] as Dictionary).duplicate(true)
			item["draft_category"] = "WAND_UPGRADE"
			options.append(item)
		elif spell_pool.size() > 0:
			var sk: String = str(spell_pool.pop_back())
			var item: Dictionary = (spells_by_id[sk] as Dictionary).duplicate(true)
			item["draft_category"] = "SPELL"
			options.append(item)
	return options


func get_monster(monster_id: String) -> Dictionary:
	if monsters_by_id.has(monster_id):
		return (monsters_by_id[monster_id] as Dictionary).duplicate(true)
	return {}


func run_self_test() -> bool:
	var qingping: Dictionary = get_wand("wand_qingping_box")
	if qingping.is_empty() or int(qingping.get("bag_capacity", 0)) != 4:
		return false
	if spells_by_id.size() < 23 or wand_upgrades_by_id.size() < 6 or monsters_by_id.size() < 7:
		return false
	var clamped_high: float = clamp_fused_multiplier(9.99)
	if not is_equal_approx(clamped_high, MAX_FUSE_MULT):
		return false
	print_rich(
		"[color=green][PASS] DataManager Self-Test OK: Wands=%d | Spells=%d (4 Types) | WandUpgrades=%d | Monsters=%d | Waves=%d | BagCap=4[/color]"
		% [wands_by_id.size(), spells_by_id.size(), wand_upgrades_by_id.size(), monsters_by_id.size(), waves_config.size()]
	)
	return true
