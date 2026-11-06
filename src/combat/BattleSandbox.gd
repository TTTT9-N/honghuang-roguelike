# @MODULE: BattleSandbox (1280x720横屏幸存者10波兽潮、无头刑天/祖巫帝江双Boss、神识托管与万剑归一弹幕池)
# @DEPENDS_ON: EventBus.gd, DataManager.gd, WandCompiler.gd, AudioManager.gd, StageDirector.gd
# @GUARDRAIL: 严格遵循静态类型 GDScript 4.7；单文件 <= 200 行；同屏弹幕锁死 <= 150。
class_name BattleSandbox
extends Node2D

const MAX_PROJECTILES: int = 150; const MAX_ENEMIES: int = 160
const WandCompilerScript: GDScript = preload("res://src/synth/WandCompiler.gd"); const StageDirectorScript: GDScript = preload("res://src/combat/StageDirector.gd")
var compiler: RefCounted = WandCompilerScript.new(); var stage_director: StageDirector = null
var player_pos: Vector2 = Vector2(640.0, 410.0); var _player_move_dir: Vector2 = Vector2.ZERO; var player_exp: int = 0; var player_next_exp: int = 30; var player_level: int = 1; var kill_count: int = 0
var wave_index: int = 1; var wave_elapsed: float = 0.0; var wave_duration: float = 20.0; var spawn_interval: float = 0.50; var active_boss_name: String = ""; var active_boss_hp: float = 0.0; var active_boss_max_hp: float = 1.0
var last_wrap_triggered: bool = false; var auto_pilot_enabled: bool = false; var edit_paused: bool = false; var vfx_opacity: float = 1.0
var wand_ids: Array[String] = ["wand_qingping_box", "wand_zhuxian_chart", "wand_chaos_bell"]; var current_wand_idx: int = 0; var wand_state: Dictionary = {}
var enemies: Array[Dictionary] = []; var projectiles: Array[Dictionary] = []; var exp_orbs: Array[Dictionary] = []; var vfx_lines: Array[Dictionary] = []; var float_texts: Array[Dictionary] = []
var _cast_timer: float = 0.0; var _spawn_timer: float = 0.0; var _enemy_seq: int = 1; var _joy_active: bool = false; var _joy_origin: Vector2 = Vector2(160.0, 560.0); var _joy_curr: Vector2 = Vector2(160.0, 560.0)

func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST; stage_director = StageDirectorScript.new() as StageDirector; add_child(stage_director); stage_director.setup_stage(self)
	load_wand_by_index(0); _apply_wave_config(1); for _i: int in range(6): _spawn_wave_monster("")
	EventBus.auto_pilot_toggled.connect(func(on: bool) -> void: auto_pilot_enabled = on)
	EventBus.wand_edit_mode_toggled.connect(func(paused: bool) -> void: edit_paused = paused)

func _apply_wave_config(w_idx: int) -> void:
	wave_index = clampi(w_idx, 1, maxi(DataManager.waves_config.size(), 10)); wave_elapsed = 0.0
	var cfg: Dictionary = DataManager.waves_config[wave_index - 1] if wave_index <= DataManager.waves_config.size() else {}
	wave_duration = float(cfg.get("duration", 22.0)); spawn_interval = float(cfg.get("spawn_interval", 0.42)); var boss_id: String = str(cfg.get("boss_id", ""))
	if boss_id != "" and not _has_alive_monster(boss_id): _spawn_wave_monster(boss_id); AudioManager.play_sfx("sfx_boss_warning")
	EventBus.wave_started.emit(wave_index, wave_duration, 1.0 / maxf(spawn_interval, 0.1))

func _has_alive_monster(mid: String) -> bool:
	for e: Dictionary in enemies:
		if str(e.get("mid", "")) == mid: return true
	return false

func load_wand_by_index(idx: int) -> void:
	current_wand_idx = posmod(idx, wand_ids.size()); var wid: String = wand_ids[current_wand_idx]; wand_state = DataManager.get_wand(wid).duplicate(true)
	var cap: int = clampi(int(wand_state.get("capacity", 6)), 1, 10); var bcap: int = clampi(int(wand_state.get("bag_capacity", 4)), 1, 4)
	var init_s: Array = (wand_state.get("initial_slots", []) as Array).slice(0, cap); var init_b: Array = (wand_state.get("initial_bag_slots", []) as Array).slice(0, bcap)
	while init_s.size() < cap: init_s.append("")
	while init_b.size() < bcap: init_b.append("")
	wand_state["active_slots"] = init_s; wand_state["bag_slots"] = init_b; wand_state["cursor"] = 0; wand_state["current_mana"] = float(wand_state.get("mana_max", 300.0))
	if stage_director != null: stage_director.update_wand_relic_icon(current_wand_idx)
	EventBus.wand_slots_updated.emit(wid, init_s, init_b)

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and (event as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
		var mb: InputEventMouseButton = event as InputEventMouseButton
		if mb.pressed and mb.position.x < 520.0 and mb.position.y > 220.0: _joy_active = true; _joy_origin = mb.position; _joy_curr = mb.position
		elif not mb.pressed: _joy_active = false
	elif event is InputEventMouseMotion and _joy_active: _joy_curr = _joy_origin + ((event as InputEventMouseMotion).position - _joy_origin).limit_length(56.0)

func _process(delta: float) -> void:
	if not edit_paused:
		wave_elapsed += delta
		if wave_elapsed >= wave_duration and wave_index < 10: _apply_wave_config(wave_index + 1)
		_update_player(delta); _update_wand_casting(delta); _update_projectiles_and_enemies(delta); _update_orbs_and_vfx(delta)
	if stage_director != null: stage_director.update_player_and_stage(delta, player_pos, _player_move_dir, wave_index, edit_paused)
	queue_redraw()

func _update_player(delta: float) -> void:
	var dir: Vector2 = Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	dir += Vector2(float(Input.is_key_pressed(KEY_D)) - float(Input.is_key_pressed(KEY_A)), float(Input.is_key_pressed(KEY_S)) - float(Input.is_key_pressed(KEY_W)))
	if _joy_active and (_joy_curr - _joy_origin).length() > 6.0: dir = (_joy_curr - _joy_origin).normalized()
	elif auto_pilot_enabled and dir.length_squared() < 0.01:
		var repulse: Vector2 = Vector2.ZERO
		for e: Dictionary in enemies:
			var d: Vector2 = player_pos - (e["pos"] as Vector2); var dsq: float = maxf(d.length_squared(), 100.0)
			if dsq < 65000.0: repulse += d.normalized() * (65000.0 / dsq)
		if repulse.length_squared() > 0.05: dir = (repulse + (Vector2(640.0, 410.0) - player_pos) * 0.008).normalized()
		elif not exp_orbs.is_empty(): dir = ((exp_orbs[0]["pos"] as Vector2) - player_pos).normalized()
	_player_move_dir = dir.normalized() if dir.length_squared() > 0.01 else Vector2.ZERO
	var next_p: Vector2 = player_pos + _player_move_dir * 235.0 * delta
	player_pos = stage_director.resolve_obstacle_collision(next_p, 16.0) if stage_director != null else next_p.clamp(Vector2(48.0, 150.0), Vector2(1232.0, 680.0))

func _update_wand_casting(delta: float) -> void:
	wand_state["current_mana"] = minf(float(wand_state.get("mana_max", 300.0)), float(wand_state.get("current_mana", 300.0)) + float(wand_state.get("mana_charge_speed", 120.0)) * delta)
	_cast_timer -= delta
	if _cast_timer > 0.0 or enemies.is_empty(): return
	var target_pos: Vector2 = _find_nearest_enemy_pos(player_pos, -1); var res: Dictionary = compiler.call("compile_next_cast", wand_state) as Dictionary
	last_wrap_triggered = bool(res.get("wrapped", false)); var projs: Array = res.get("projectiles", []) as Array
	if not projs.is_empty():
		_spawn_projectile_batch(player_pos, target_pos, projs)
		if stage_director != null: stage_director.trigger_player_action("cast_zhuxian_array" if last_wrap_triggered else "attack_sword_art", 0.42 if last_wrap_triggered else 0.26)
	var wait_t: float = float(res.get("cast_delay", 0.15))
	if bool(res.get("recharged", false)): wait_t += maxf(float(wand_state.get("recharge_time", 0.5)) + float(res.get("recharge_delta", 0.0)), 0.18)
	_cast_timer = wait_t

func _spawn_projectile_batch(origin: Vector2, target: Vector2, projs: Array) -> void:
	var base_dir: Vector2 = (target - origin).normalized(); var n: int = projs.size()
	if base_dir.length_squared() < 0.01: base_dir = Vector2.RIGHT
	for i: int in range(n):
		var cfg: Dictionary = projs[i] as Dictionary
		if projectiles.size() >= MAX_PROJECTILES:
			projectiles[0]["damage"] = float(projectiles[0]["damage"]) + float(cfg.get("damage", 26.0))
			projectiles[0]["scale"] = minf(float(projectiles[0].get("scale", 1.0)) + 0.25, 2.4); continue
		var sp: float = deg_to_rad(float(cfg.get("spread_deg", 0.0))); var tcond: String = str(cfg.get("trigger_cond", "on_hit"))
		var ang: float = (float(i) - float(n - 1) * 0.5) * 0.16 + randf_range(-sp * 0.5, sp * 0.5)
		projectiles.append({"pos": origin, "prev_pos": origin, "vel": base_dir.rotated(ang) * float(cfg.get("speed", 520.0)), "damage": float(cfg.get("damage", 26.0)), "ttl": 0.65 if tcond == "on_timer_or_hit" else 1.65, "tcond": tcond, "scale": 1.0, "col1": Color(str(cfg.get("primary_color", "#F87171"))), "element": str(cfg.get("element_tag", "sword")), "mods": cfg.get("modifiers", []) as Array, "payload": cfg.get("on_hit_payload", []) as Array})
	if n > 0: EventBus.spell_cast_triggered.emit(origin, target, {"primary_element": (projs[0] as Dictionary).get("element_tag", "sword"), "is_giant": projectiles.size() > 80})

func _update_projectiles_and_enemies(delta: float) -> void:
	_spawn_timer -= delta
	if _spawn_timer <= 0.0 and enemies.size() < MAX_ENEMIES: _spawn_timer = spawn_interval; _spawn_wave_monster("")
	active_boss_name = ""
	for e: Dictionary in enemies:
		var edir: Vector2 = (player_pos - (e["pos"] as Vector2)).normalized()
		var npos: Vector2 = (e["pos"] as Vector2) + edir * float(e["speed"]) * delta
		e["pos"] = stage_director.resolve_obstacle_collision(npos, 14.0) if stage_director != null and not bool(e.get("is_boss", false)) else npos
		e["flash"] = maxf(0.0, float(e.get("flash", 0.0)) - delta); e["flip"] = edir.x > 0.08
		if bool(e.get("is_boss", false)): active_boss_name = str(e.get("name", "")); active_boss_hp = float(e["hp"]); active_boss_max_hp = float(e["max_hp"])
	for i: int in range(projectiles.size() - 1, -1, -1):
		var p: Dictionary = projectiles[i]; p["prev_pos"] = p["pos"]; p["pos"] = (p["pos"] as Vector2) + (p["vel"] as Vector2) * delta; p["ttl"] = float(p["ttl"]) - delta
		var ppos: Vector2 = p["pos"] as Vector2; var hit_idx: int = -1
		for j: int in range(enemies.size()):
			var r_hit: float = 24.5 * float(p.get("scale", 1.0)) * float(enemies[j].get("scale", 1.0))
			if ppos.distance_squared_to(enemies[j]["pos"] as Vector2) < r_hit * r_hit: hit_idx = j; break
		if hit_idx >= 0: projectiles.remove_at(i); _on_projectile_hit_enemy(p, hit_idx)
		elif float(p["ttl"]) <= 0.0:
			projectiles.remove_at(i); var t_payload: Array = p.get("payload", []) as Array
			if str(p.get("tcond", "")) == "on_timer_or_hit" and not t_payload.is_empty(): _spawn_projectile_batch(ppos, _find_nearest_enemy_pos(ppos, -1), t_payload)

func _on_projectile_hit_enemy(p: Dictionary, e_idx: int) -> void:
	var e: Dictionary = enemies[e_idx]; var epos: Vector2 = e["pos"] as Vector2; var dmg: float = float(p["damage"])
	e["hp"] = float(e["hp"]) - dmg; e["flash"] = 0.12
	float_texts.append({"pos": epos + Vector2(0, -14), "text": "-%d" % int(dmg), "col": p["col1"], "ttl": 0.45})
	EventBus.enemy_damaged.emit(int(e["id"]), dmg, dmg > 50.0, str(p["element"]))
	var payload: Array = p.get("payload", []) as Array
	if stage_director != null: stage_director.spawn_hit_burst(epos, str(p["element"]), not payload.is_empty() or dmg > 45.0)
	if not payload.is_empty(): _spawn_projectile_batch(epos, _find_nearest_enemy_pos(epos, int(e["id"])), payload); vfx_lines.append({"a": epos - Vector2(22, 22), "b": epos + Vector2(22, 22), "col": Color("#C084FC"), "ttl": 0.18})
	for m: Variant in (p.get("mods", []) as Array):
		if typeof(m) == TYPE_DICTIONARY and str((m as Dictionary).get("mod_id", "")) == "chain_lightning" and enemies.size() > 1: vfx_lines.append({"a": epos, "b": _find_nearest_enemy_pos(epos, int(e["id"])), "col": Color("#38BDF8"), "ttl": 0.22})
	if float(e["hp"]) <= 0.0:
		var exp_val: int = int(e.get("exp", 8)); exp_orbs.append({"pos": epos, "exp": exp_val}); kill_count += 1
		if str(e.get("mid", "")) == "boss_kui_ox": float_texts.append({"pos": Vector2(430, 260), "text": "🎉 斩杀六爪四翅祖巫·帝江！十波洪荒杀劫通关！", "col": Color("#FBBF24"), "ttl": 5.0})
		EventBus.enemy_killed.emit(int(e["id"]), epos, exp_val); enemies.remove_at(e_idx)

func _spawn_wave_monster(force_mid: String) -> void:
	var mid: String = force_mid
	if mid == "":
		var cfg: Dictionary = DataManager.waves_config[wave_index - 1] if wave_index <= DataManager.waves_config.size() else {}
		var pool: Array = cfg.get("pool", ["mob_bone_imp"]) as Array
		mid = str(pool[randi() % maxi(pool.size(), 1)]) if not pool.is_empty() else "mob_bone_imp"
	var mcfg: Dictionary = DataManager.get_monster(mid); var tier: String = str(mcfg.get("tier", "normal")); var ang: float = randf() * TAU
	var sp: Vector2 = (Vector2(640.0, 410.0) + Vector2(cos(ang), sin(ang)) * 540.0).clamp(Vector2(30.0, 150.0), Vector2(1250.0, 695.0))
	var hp_val: float = float(mcfg.get("hp", 42.0))
	var m_row: int = {"mob_bone_imp": 0, "mob_blood_bat": 1, "mob_flame_wolf": 2, "mob_frost_serpent": 3, "mob_thunder_ape": 4}.get(mid, 0)
	enemies.append({"id": _enemy_seq, "mid": mid, "mrow": m_row, "name": str(mcfg.get("name", "妖兽")), "pos": sp, "hp": hp_val, "max_hp": hp_val, "speed": float(mcfg.get("speed", 88.0)), "elite": tier != "normal", "is_boss": tier == "boss" or tier == "miniboss", "scale": float(mcfg.get("scale", 1.0)), "col": Color(str(mcfg.get("color_hex", "#EF4444"))), "exp": int(mcfg.get("exp", 8)), "flash": 0.0, "flip": false})
	_enemy_seq += 1

func _update_orbs_and_vfx(delta: float) -> void:
	for i: int in range(exp_orbs.size() - 1, -1, -1):
		var opos: Vector2 = exp_orbs[i]["pos"] as Vector2; var d: float = opos.distance_to(player_pos)
		if d < 175.0: exp_orbs[i]["pos"] = opos.move_toward(player_pos, 420.0 * delta)
		if d < 24.0:
			var gain: int = int(exp_orbs[i]["exp"]); player_exp += gain; exp_orbs.remove_at(i); EventBus.exp_orb_collected.emit(gain)
			if player_exp >= player_next_exp:
				player_exp -= player_next_exp; player_level += 1; player_next_exp = int(float(player_next_exp) * 1.35); EventBus.player_level_up.emit(player_level, DataManager.roll_level_up_draft(3))
	for i: int in range(vfx_lines.size() - 1, -1, -1):
		vfx_lines[i]["ttl"] = float(vfx_lines[i]["ttl"]) - delta
		if float(vfx_lines[i]["ttl"]) <= 0.0: vfx_lines.remove_at(i)
	for i: int in range(float_texts.size() - 1, -1, -1):
		float_texts[i]["pos"] = (float_texts[i]["pos"] as Vector2) + Vector2(0, -32.0 * delta); float_texts[i]["ttl"] = float(float_texts[i]["ttl"]) - delta
		if float(float_texts[i]["ttl"]) <= 0.0: float_texts.remove_at(i)

func _find_nearest_enemy_pos(from_pos: Vector2, exclude_id: int) -> Vector2:
	var best_pos: Vector2 = from_pos + Vector2.RIGHT * 200.0; var best_d: float = 99999999.0
	for e: Dictionary in enemies:
		if int(e["id"]) != exclude_id and from_pos.distance_squared_to(e["pos"] as Vector2) < best_d:
			best_d = from_pos.distance_squared_to(e["pos"] as Vector2); best_pos = e["pos"] as Vector2
	return best_pos

func _draw() -> void:
	var ticks: int = Time.get_ticks_msec(); var anim_f: int = (ticks / 140) % 4
	var orb_tex: Texture2D = stage_director.get_vfx_frame_tex("lotus_pill", anim_f) if stage_director != null else null
	for orb: Dictionary in exp_orbs:
		if orb_tex != null: draw_texture_rect(orb_tex, Rect2((orb["pos"] as Vector2) - Vector2(12, 12), Vector2(24, 24)), false)
	for e: Dictionary in enemies:
		var ep: Vector2 = e["pos"] as Vector2; var sc: float = float(e.get("scale", 1.0)) * 22.0
		var col: Color = Color(2.5, 2.5, 2.5, 1.0) if float(e["flash"]) > 0.0 else Color.WHITE
		var ef: int = ((ticks / 130) + int(e["id"])) % 4
		var mtex: Texture2D = stage_director.get_monster_frame_tex(str(e.get("mid", "mob_bone_imp")), ef) if stage_director != null else null
		if mtex != null:
			draw_set_transform(ep, 0.0, Vector2(-1.0 if bool(e.get("flip", false)) else 1.0, 1.0))
			draw_texture_rect(mtex, Rect2(-sc, -sc, sc * 2.0, sc * 2.0), false, col)
	for p: Dictionary in projectiles:
		var c1: Color = Color(1, 1, 1, vfx_opacity); var sc: float = float(p.get("scale", 1.0)); var ppos: Vector2 = p["pos"] as Vector2
		draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
		draw_line(p["prev_pos"] as Vector2, ppos, Color(p["col1"] as Color, vfx_opacity * 0.72), 3.0 * sc)
		var vtex: Texture2D = stage_director.get_vfx_frame_tex(str(p.get("element", "sword")), anim_f) if stage_director != null else null
		if vtex != null:
			draw_set_transform(ppos, (p["vel"] as Vector2).angle(), Vector2(sc, sc))
			draw_texture_rect(vtex, Rect2(-16, -16, 32, 32), false, c1)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	if stage_director != null: stage_director.draw_foreground_vfx(self)
	for l: Dictionary in vfx_lines:
		var lc: Color = l["col"] as Color; lc.a = vfx_opacity; draw_line(l["a"] as Vector2, l["b"] as Vector2, lc, 3.0)
	for ft: Dictionary in float_texts:
		draw_string(ThemeDB.fallback_font, ft["pos"] as Vector2, str(ft["text"]), HORIZONTAL_ALIGNMENT_LEFT, -1, 15, ft["col"] as Color)
	if _joy_active:
		draw_arc(_joy_origin, 48.0, 0.0, TAU, 28, Color(1, 1, 1, 0.25), 2.0); draw_circle(_joy_curr, 18.0, Color(0.22, 0.74, 0.97, 0.55))
