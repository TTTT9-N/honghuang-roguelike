# @MODULE: StageDirector (基础自然草地与树林场景、角色4状态动画、树木山石碰撞与清爽受击粒子)
# @DEPENDS_ON: EventBus.gd, DataManager.gd
# @GUARDRAIL: 严格遵循静态类型 GDScript 4.7；单文件 <= 200 行；结构清晰、易于扩展。
class_name StageDirector
extends Node2D

const STAGE_PATHS: Array[String] = ["res://assets/sprites/stage_kunlun.png", "res://assets/sprites/stage_buzhoushan.png", "res://assets/sprites/stage_liuboshan.png"]
const LANDMARKS_PATH: String = "res://assets/sprites/landmarks_honghuang.png"
const PLAYER_SHEET_PATH: String = "res://assets/sprites/player_cultivator_sheet.png"; const MONSTERS_SHEET_PATH: String = "res://assets/sprites/monsters_sheet.png"
const VFX_SHEET_PATH: String = "res://assets/sprites/vfx_spells_sheet.png"; const ICONS_SHEET_PATH: String = "res://assets/sprites/wands_and_spells_icons.png"
const PLAYER_TRES_PATH: String = "res://assets/sprites/player_sprite_frames.tres"; const MONSTERS_TRES_PATH: String = "res://assets/sprites/monsters_sprite_frames.tres"; const VFX_TRES_PATH: String = "res://assets/sprites/vfx_sprite_frames.tres"

const OBSTACLES: Array[Dictionary] = [
	{"pos": Vector2(260.0, 250.0), "r": 22.0, "col": 0, "name": "莽莽古木"}, {"pos": Vector2(480.0, 235.0), "r": 20.0, "col": 1, "name": "苍翠松林"},
	{"pos": Vector2(840.0, 255.0), "r": 22.0, "col": 2, "name": "黑风山青竹林"}, {"pos": Vector2(195.0, 485.0), "r": 22.0, "col": 3, "name": "双生古木簇"},
	{"pos": Vector2(440.0, 545.0), "r": 18.0, "col": 4, "name": "奇花瑶草丛"}, {"pos": Vector2(760.0, 535.0), "r": 20.0, "col": 5, "name": "开凿青玉石台"},
	{"pos": Vector2(1015.0, 300.0), "r": 18.0, "col": 6, "name": "幽泉山涧叠石"}, {"pos": Vector2(960.0, 540.0), "r": 18.0, "col": 7, "name": "仙府碧玉柱"}
]
const BORDER_TREES: Array[Dictionary] = [
	{"pos": Vector2(55.0, 175.0), "col": 0}, {"pos": Vector2(135.0, 155.0), "col": 1}, {"pos": Vector2(230.0, 150.0), "col": 3}, {"pos": Vector2(990.0, 155.0), "col": 2},
	{"pos": Vector2(1195.0, 170.0), "col": 0}, {"pos": Vector2(48.0, 310.0), "col": 2}, {"pos": Vector2(52.0, 580.0), "col": 1}, {"pos": Vector2(140.0, 635.0), "col": 0},
	{"pos": Vector2(890.0, 640.0), "col": 3}, {"pos": Vector2(1190.0, 610.0), "col": 1}, {"pos": Vector2(1220.0, 450.0), "col": 4}, {"pos": Vector2(610.0, 645.0), "col": 4}
]

var stage_texs: Array[Texture2D] = []; var landmarks_tex: Texture2D = null
var player_tex: Texture2D = null; var monsters_tex: Texture2D = null; var vfx_tex: Texture2D = null; var icons_tex: Texture2D = null
var player_frames: SpriteFrames = null; var monster_frames: SpriteFrames = null; var vfx_frames: SpriteFrames = null
var player_sprite: AnimatedSprite2D = null; var wand_floater: Sprite2D = null
var current_stage_idx: int = 0; var current_stage_name: String = "黑风山·翠竹幽涧"
var _anim_state: String = "idle_cloud"; var _anim_lock: float = 0.0; var _facing_left: bool = false
var hit_particles: Array[Dictionary] = []; var shockwaves: Array[Dictionary] = []; var leaf_motes: Array[Dictionary] = []

func setup_stage(parent_sandbox: Node2D) -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST; z_index = -10
	_load_and_verify_textures(); _build_native_sprite_frames(); _create_player_scene_nodes(parent_sandbox); _init_leaf_motes()

func _load_and_verify_textures() -> void:
	stage_texs.clear()
	for sp: String in STAGE_PATHS: stage_texs.append(load(sp) as Texture2D)
	landmarks_tex = load(LANDMARKS_PATH) as Texture2D
	player_tex = load(PLAYER_SHEET_PATH) as Texture2D; monsters_tex = load(MONSTERS_SHEET_PATH) as Texture2D
	vfx_tex = load(VFX_SHEET_PATH) as Texture2D; icons_tex = load(ICONS_SHEET_PATH) as Texture2D
	assert(stage_texs.size() == 3 and stage_texs[0] != null and stage_texs[1] != null and stage_texs[2] != null, "三阶段场景底图缺失！")
	assert(landmarks_tex != null and player_tex != null and monsters_tex != null and vfx_tex != null and icons_tex != null, "核心精灵图集缺失！")

func _init_leaf_motes() -> void:
	leaf_motes.clear()
	for i: int in range(18):
		leaf_motes.append({"pos": Vector2(randf_range(60.0, 1220.0), randf_range(140.0, 680.0)), "spd": randf_range(12.0, 24.0), "phase": randf() * TAU, "col": Color("#D9F99D") if i % 2 == 0 else Color("#FEF08A")})

func _is_frames_valid(sf: SpriteFrames, anims: Array[String], min_cnt: int) -> bool:
	if sf == null: return false
	for a: String in anims:
		if not sf.has_animation(a) or sf.get_frame_count(a) < min_cnt or sf.get_frame_texture(a, 0) == null: return false
	return true

func _build_native_sprite_frames() -> void:
	var p_states: Array[String] = ["idle_cloud", "move_sword_flight", "attack_sword_art", "cast_zhuxian_array"]
	var m_names: Array[String] = ["mob_bone_imp", "mob_blood_bat", "mob_flame_wolf", "mob_frost_serpent", "mob_thunder_ape"]
	var all_m: Array[String] = ["mob_bone_imp", "mob_blood_bat", "mob_flame_wolf", "mob_frost_serpent", "mob_thunder_ape", "boss_chi_mei", "boss_kui_ox"]
	var v_names: Array[String] = ["sword", "fire", "thunder", "ice", "taiji_void", "lotus_pill"]
	if ResourceLoader.exists(PLAYER_TRES_PATH) and ResourceLoader.exists(MONSTERS_TRES_PATH) and ResourceLoader.exists(VFX_TRES_PATH):
		player_frames = load(PLAYER_TRES_PATH) as SpriteFrames; monster_frames = load(MONSTERS_TRES_PATH) as SpriteFrames; vfx_frames = load(VFX_TRES_PATH) as SpriteFrames
		if _is_frames_valid(player_frames, p_states, 4) and _is_frames_valid(monster_frames, all_m, 2) and _is_frames_valid(vfx_frames, v_names, 4): return
	player_frames = SpriteFrames.new()
	var p_fps: Array[float] = [7.0, 10.0, 12.0, 10.0]
	for r: int in range(4):
		var st: String = p_states[r]; player_frames.add_animation(st); player_frames.set_animation_speed(st, p_fps[r]); player_frames.set_animation_loop(st, true)
		for c: int in range(4):
			var at: AtlasTexture = AtlasTexture.new(); at.atlas = player_tex; at.region = Rect2(c * 32, r * 32, 32, 32)
			player_frames.add_frame(st, at)
	monster_frames = SpriteFrames.new()
	for mr: int in range(5):
		var mn: String = m_names[mr]; monster_frames.add_animation(mn); monster_frames.set_animation_speed(mn, 8.0); monster_frames.set_animation_loop(mn, true)
		for mc: int in range(4):
			var mat: AtlasTexture = AtlasTexture.new(); mat.atlas = monsters_tex; mat.region = Rect2(mc * 32, mr * 32, 32, 32)
			monster_frames.add_frame(mn, mat)
	for b_idx: int in range(2):
		var bn: String = "boss_chi_mei" if b_idx == 0 else "boss_kui_ox"; monster_frames.add_animation(bn); monster_frames.set_animation_speed(bn, 5.0); monster_frames.set_animation_loop(bn, true)
		for bc: int in range(2):
			var bat: AtlasTexture = AtlasTexture.new(); bat.atlas = monsters_tex; bat.region = Rect2(b_idx * 128 + bc * 64, 160, 64, 64)
			monster_frames.add_frame(bn, bat)
	vfx_frames = SpriteFrames.new()
	for vr: int in range(6):
		var vn: String = v_names[vr]; vfx_frames.add_animation(vn); vfx_frames.set_animation_speed(vn, 12.0); vfx_frames.set_animation_loop(vn, true)
		for vc: int in range(4):
			var vat: AtlasTexture = AtlasTexture.new(); vat.atlas = vfx_tex; vat.region = Rect2(vc * 32, vr * 32, 32, 32)
			vfx_frames.add_frame(vn, vat)
	if OS.has_feature("editor"):
		ResourceSaver.save(player_frames, PLAYER_TRES_PATH); ResourceSaver.save(monster_frames, MONSTERS_TRES_PATH); ResourceSaver.save(vfx_frames, VFX_TRES_PATH)

func _create_player_scene_nodes(parent_sandbox: Node2D) -> void:
	player_sprite = AnimatedSprite2D.new()
	player_sprite.name = "ImmortalPlayerSprite"; player_sprite.sprite_frames = player_frames
	player_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST; player_sprite.scale = Vector2(2.0, 2.0); player_sprite.z_index = 10
	player_sprite.play("idle_cloud"); parent_sandbox.add_child(player_sprite)
	wand_floater = Sprite2D.new()
	wand_floater.name = "CompanionWandRelic"; wand_floater.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	wand_floater.scale = Vector2(1.0, 1.0); wand_floater.z_index = 9; parent_sandbox.add_child(wand_floater)
	update_wand_relic_icon(0)

func update_wand_relic_icon(wand_idx: int) -> void:
	if wand_floater == null or icons_tex == null: return
	var at: AtlasTexture = AtlasTexture.new(); at.atlas = icons_tex; at.region = Rect2(clampi(wand_idx, 0, 2) * 32, 0, 32, 32)
	wand_floater.texture = at

func get_monster_frame_tex(mid: String, frame_idx: int) -> Texture2D:
	if monster_frames == null or not monster_frames.has_animation(mid): return null
	var cnt: int = monster_frames.get_frame_count(mid)
	return monster_frames.get_frame_texture(mid, posmod(frame_idx, cnt)) if cnt > 0 else null

func get_vfx_frame_tex(elem: String, frame_idx: int) -> Texture2D:
	if vfx_frames == null: return null
	var anim: String = {"fire": "fire", "blood": "fire", "thunder": "thunder", "ice": "ice", "chaos": "taiji_void", "void": "taiji_void", "poison": "lotus_pill", "lotus_pill": "lotus_pill"}.get(elem, "sword")
	if not vfx_frames.has_animation(anim): return null
	var cnt: int = vfx_frames.get_frame_count(anim)
	return vfx_frames.get_frame_texture(anim, posmod(frame_idx, cnt)) if cnt > 0 else null

func trigger_player_action(action_anim: String, lock_duration: float) -> void:
	if action_anim == "cast_zhuxian_array" or _anim_state != "cast_zhuxian_array":
		_anim_state = action_anim; _anim_lock = maxf(_anim_lock, lock_duration)
		if player_sprite != null and player_sprite.animation != _anim_state: player_sprite.play(_anim_state)

func update_player_and_stage(delta: float, p_pos: Vector2, move_dir: Vector2, wave_idx: int, is_paused: bool = false) -> void:
	current_stage_idx = 0 if wave_idx <= 4 else (1 if wave_idx <= 9 else 2)
	current_stage_name = ["黑风山·翠竹幽涧", "昆仑玉虚·奇花石台", "不周山·都天煞阵"][current_stage_idx]
	if is_paused:
		if player_sprite != null and player_sprite.is_playing(): player_sprite.pause()
		return
	if player_sprite != null and not player_sprite.is_playing(): player_sprite.play(_anim_state)
	_anim_lock = maxf(0.0, _anim_lock - delta)
	if move_dir.x < -0.05: _facing_left = true
	elif move_dir.x > 0.05: _facing_left = false
	if _anim_lock <= 0.0:
		var next_st: String = "move_sword_flight" if move_dir.length_squared() > 0.01 else "idle_cloud"
		if _anim_state != next_st:
			_anim_state = next_st
			if player_sprite != null: player_sprite.play(_anim_state)
	if player_sprite != null: player_sprite.position = p_pos; player_sprite.flip_h = _facing_left
	if wand_floater != null:
		var bob: float = sin(Time.get_ticks_msec() * 0.006) * 4.0
		wand_floater.position = p_pos + Vector2(28.0 if _facing_left else -28.0, -16.0 + bob)
	for m: Dictionary in leaf_motes:
		var mp: Vector2 = m["pos"] as Vector2
		mp.x += float(m["spd"]) * delta; mp.y += sin(Time.get_ticks_msec() * 0.002 + float(m["phase"])) * 10.0 * delta
		if mp.x > 1250.0: mp.x = 30.0; mp.y = randf_range(140.0, 680.0)
		m["pos"] = mp
	for i: int in range(hit_particles.size() - 1, -1, -1):
		hit_particles[i]["pos"] = (hit_particles[i]["pos"] as Vector2) + (hit_particles[i]["vel"] as Vector2) * delta
		hit_particles[i]["ttl"] = float(hit_particles[i]["ttl"]) - delta
		if float(hit_particles[i]["ttl"]) <= 0.0: hit_particles.remove_at(i)
	for j: int in range(shockwaves.size() - 1, -1, -1):
		shockwaves[j]["r"] = float(shockwaves[j]["r"]) + float(shockwaves[j]["speed"]) * delta
		shockwaves[j]["ttl"] = float(shockwaves[j]["ttl"]) - delta
		if float(shockwaves[j]["ttl"]) <= 0.0: shockwaves.remove_at(j)
	queue_redraw()

func resolve_obstacle_collision(pos: Vector2, entity_radius: float) -> Vector2:
	var out: Vector2 = pos.clamp(Vector2(64.0, 156.0), Vector2(1216.0, 676.0))
	for ob: Dictionary in OBSTACLES:
		var opos: Vector2 = ob["pos"] as Vector2; var min_d: float = float(ob["r"]) + entity_radius
		var diff: Vector2 = out - opos; var dsq: float = diff.length_squared()
		if dsq < min_d * min_d: out = opos + (diff.normalized() if dsq > 0.001 else Vector2.UP) * min_d
	return out

func spawn_hit_burst(pos: Vector2, element: String, is_big: bool = false) -> void:
	var col: Color = {"fire": Color("#F59E0B"), "thunder": Color("#D8B4FE"), "ice": Color("#67E8F9"), "chaos": Color("#C084FC"), "poison": Color("#4ADE80")}.get(element, Color("#FEF08A"))
	var cnt: int = 7 if is_big else 4
	for i: int in range(cnt):
		if hit_particles.size() >= 100: break
		var ang: float = TAU * float(i) / float(cnt) + randf_range(-0.3, 0.3)
		hit_particles.append({"pos": pos, "vel": Vector2(cos(ang), sin(ang)) * randf_range(60.0, 150.0), "col": col, "ttl": 0.25, "sz": 4.0 if is_big else 2.8})
	if is_big: spawn_shockwave(pos, 56.0, col)

func spawn_shockwave(pos: Vector2, max_r: float, col: Color) -> void:
	if shockwaves.size() < 12: shockwaves.append({"pos": pos, "r": 8.0, "speed": max_r * 3.0, "col": col, "ttl": 0.28})

func draw_foreground_vfx(canvas: CanvasItem) -> void:
	for sw: Dictionary in shockwaves:
		var sc: Color = sw["col"] as Color; sc.a = clampf(float(sw["ttl"]) * 3.0, 0.0, 0.8)
		canvas.draw_arc(sw["pos"] as Vector2, float(sw["r"]), 0.0, TAU, 28, sc, 2.2)
	for pt: Dictionary in hit_particles:
		var pc: Color = pt["col"] as Color; pc.a = clampf(float(pt["ttl"]) * 3.5, 0.0, 1.0)
		canvas.draw_circle(pt["pos"] as Vector2, float(pt["sz"]), pc)

func _draw() -> void:
	if current_stage_idx < stage_texs.size() and stage_texs[current_stage_idx] != null:
		draw_texture_rect(stage_texs[current_stage_idx], Rect2(0, 0, 1280, 720), false)
	if landmarks_tex != null:
		for bt: Dictionary in BORDER_TREES:
			var bpos: Vector2 = bt["pos"] as Vector2; var bcol: int = int(bt["col"])
			draw_texture_rect_region(landmarks_tex, Rect2(bpos - Vector2(32, 38), Vector2(64, 64)), Rect2(bcol * 64, 0, 64, 64), Color.WHITE)
		for ob: Dictionary in OBSTACLES:
			var opos: Vector2 = ob["pos"] as Vector2; var idx: int = int(ob["col"])
			draw_texture_rect_region(landmarks_tex, Rect2(opos - Vector2(32, 38), Vector2(64, 64)), Rect2(idx * 64, 0, 64, 64), Color.WHITE)
	for m: Dictionary in leaf_motes:
		var mc: Color = m["col"] as Color; mc.a = 0.65
		draw_circle(m["pos"] as Vector2, 2.5, mc)
