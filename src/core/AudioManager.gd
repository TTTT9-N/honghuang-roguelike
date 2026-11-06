# @MODULE: AudioManager (全局音频与并发防爆音总管 - Autoload)
# @DEPENDS_ON: EventBus.gd, res://data/audio_manifest.json
# @GUARDRAIL: 严格遵循静态类型 GDScript 4.7；单文件 <= 200 行；强制 max_polyphony <= 3 与冷却防爆音。
extends Node

const MANIFEST_PATH: String = "res://data/audio_manifest.json"

var _bgm_player: AudioStreamPlayer = null
var _sfx_players: Dictionary = {}
var _sfx_meta: Dictionary = {}
var _last_play_ms: Dictionary = {}

var _exp_combo_count: int = 0
var _exp_last_pickup_sec: float = 0.0
var _exp_pitch_step: float = 0.04
var _exp_pitch_max: float = 1.85
var _exp_reset_sec: float = 1.2
var bgm_muted: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_load_audio_manifest()
	_connect_event_bus()


func _load_audio_manifest() -> void:
	if not FileAccess.file_exists(MANIFEST_PATH):
		return
	var raw: String = FileAccess.get_file_as_string(MANIFEST_PATH)
	var parsed: Variant = JSON.parse_string(raw)
	if typeof(parsed) != TYPE_DICTIONARY:
		return
	var data: Dictionary = parsed as Dictionary
	var rules: Dictionary = data.get("global_rules", {}) as Dictionary
	_exp_pitch_step = float(rules.get("exp_combo_pitch_step", 0.04))
	_exp_pitch_max = float(rules.get("exp_combo_pitch_max", 1.85))
	_exp_reset_sec = float(rules.get("exp_combo_reset_sec", 1.2))

	var bgm_cfg: Dictionary = (data.get("bgm", {}) as Dictionary).get("intro_loop", {}) as Dictionary
	var bgm_path: String = str(bgm_cfg.get("res_path", ""))
	if bgm_path != "" and ResourceLoader.exists(bgm_path):
		_bgm_player = AudioStreamPlayer.new()
		_bgm_player.stream = load(bgm_path) as AudioStream
		_bgm_player.volume_db = float(bgm_cfg.get("volume_db", -6.0))
		_bgm_player.finished.connect(_on_bgm_finished)
		add_child(_bgm_player)
		if DisplayServer.get_name() != "headless":
			_bgm_player.play()

	var sfx_list: Array = data.get("sfx", []) as Array
	for item: Variant in sfx_list:
		if typeof(item) != TYPE_DICTIONARY:
			continue
		var s: Dictionary = item as Dictionary
		var sid: String = str(s.get("sfx_id", ""))
		var spath: String = str(s.get("res_path", ""))
		if sid != "" and ResourceLoader.exists(spath):
			var player: AudioStreamPlayer = AudioStreamPlayer.new()
			player.stream = load(spath) as AudioStream
			player.max_polyphony = clampi(int(s.get("max_polyphony", 3)), 1, 3)
			player.volume_db = -4.0
			add_child(player)
			_sfx_players[sid] = player
			_sfx_meta[sid] = s
			_last_play_ms[sid] = 0


func _on_bgm_finished() -> void:
	if _bgm_player != null and not bgm_muted:
		_bgm_player.play()


func toggle_bgm() -> bool:
	bgm_muted = not bgm_muted
	if _bgm_player != null:
		_bgm_player.stream_paused = bgm_muted
	return not bgm_muted


func play_sfx(sfx_id: String, pitch_override: float = -1.0) -> void:
	if DisplayServer.get_name() == "headless" or not _sfx_players.has(sfx_id):
		return
	var now_ms: int = Time.get_ticks_msec()
	var meta: Dictionary = _sfx_meta.get(sfx_id, {}) as Dictionary
	var cd_ms: int = maxi(int(meta.get("cooldown_ms", 45)), 30)
	var last_ms: int = int(_last_play_ms.get(sfx_id, 0))
	if now_ms - last_ms < cd_ms:
		return
	_last_play_ms[sfx_id] = now_ms

	var player: AudioStreamPlayer = _sfx_players[sfx_id] as AudioStreamPlayer
	if pitch_override > 0.0:
		player.pitch_scale = pitch_override
	else:
		var rng_arr: Array = meta.get("pitch_random_range", [0.95, 1.05]) as Array
		if rng_arr.size() >= 2:
			player.pitch_scale = randf_range(float(rng_arr[0]), float(rng_arr[1]))
		else:
			player.pitch_scale = float(meta.get("pitch_base", 1.0))
	player.play()


func _connect_event_bus() -> void:
	EventBus.spell_cast_triggered.connect(func(_o: Vector2, _t: Vector2, blk: Dictionary) -> void:
		var tag: String = str(blk.get("primary_element", "sword"))
		if tag == "thunder":
			play_sfx("sfx_thunder_chain")
		elif tag == "fire":
			play_sfx("sfx_samadhi_fire")
		elif tag == "ice":
			play_sfx("sfx_ice_pierce")
		else:
			var p: float = 0.72 if bool(blk.get("is_giant", false)) else 1.0
			play_sfx("sfx_sword_cast", p)
	)
	EventBus.enemy_damaged.connect(func(_id: int, _amt: float, _crit: bool, _tag: String) -> void:
		play_sfx("sfx_enemy_hit")
	)
	EventBus.enemy_killed.connect(func(_id: int, _pos: Vector2, _exp: int) -> void:
		play_sfx("sfx_enemy_die")
	)
	EventBus.exp_orb_collected.connect(func(_amt: int) -> void:
		var now_sec: float = float(Time.get_ticks_msec()) / 1000.0
		if now_sec - _exp_last_pickup_sec > _exp_reset_sec:
			_exp_combo_count = 0
		else:
			_exp_combo_count += 1
		_exp_last_pickup_sec = now_sec
		var pitch: float = minf(0.90 + float(_exp_combo_count) * _exp_pitch_step, _exp_pitch_max)
		play_sfx("sfx_exp_pickup", pitch)
	)
	EventBus.player_level_up.connect(func(_lv: int, _opts: Array) -> void:
		play_sfx("sfx_level_up")
	)
	EventBus.furnace_fuse_completed.connect(func(_data: Dictionary, _ai: bool) -> void:
		play_sfx("sfx_bagua_fuse")
	)

func _exit_tree() -> void:
	if _bgm_player != null: _bgm_player.stop(); _bgm_player.stream = null
	for k: Variant in _sfx_players.keys():
		var p: AudioStreamPlayer = _sfx_players[k] as AudioStreamPlayer
		if p != null: p.stop(); p.stream = null
	_sfx_players.clear()
