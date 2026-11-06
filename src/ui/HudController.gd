# @MODULE: HudController (1280x720玄青鎏金灵玉中式修仙HUD、零GC槽位按钮复用池、时停互换、三选一与八卦炉面板)
# @DEPENDS_ON: EventBus.gd, DataManager.gd, AudioManager.gd, BattleSandbox.gd
# @GUARDRAIL: 严格遵循静态类型 GDScript 4.7；单文件 <= 200 行；预留右上微信胶囊安全区；零free锁冲突。
class_name HudController
extends CanvasLayer

const ICONS_PATH: String = "res://assets/sprites/wands_and_spells_icons.png"
const SPELL_ICON_MAP: Dictionary = {
	"trigger_qingping_sword": 0, "trigger_soul_chaser": 1, "trigger_meteor_fall": 2, "trigger_styx_blood": 3, "multicast_double": 4, "multicast_triple": 5, "multicast_hexa_burst": 6,
	"mod_thunder_chain": 7, "mod_poison_swamp": 8, "mod_samadhi_trail": 9, "mod_giant_sword": 10, "mod_pierce_qi": 11, "mod_sword_orbit": 12, "mod_blood_leech": 13, "mod_rapid_seal": 14,
	"proj_taiyi_gold_sword": 15, "proj_samadhi_fire": 16, "proj_xuanyin_ice": 17, "proj_heaven_thunder": 18, "proj_chaos_blackhole": 19, "proj_qiankun_brick": 20, "proj_karma_lotus": 21, "proj_pangu_axe": 22,
	"up_wand_capacity_plus": 23, "up_wand_unshuffle": 24, "up_wand_cast_delay": 25, "up_wand_recharge": 26, "up_wand_mana_max": 27, "up_wand_mana_regen": 28
}
var icons_tex: Texture2D = null; var sandbox: BattleSandbox = null; var lbl_status: Label = null; var lbl_wand_title: Label = null
var hbox_active_slots: HBoxContainer = null; var hbox_bag_slots: HBoxContainer = null
var _active_btns: Array[Button] = []; var _bag_btns: Array[Button] = []; var _draft_btns: Array[Button] = []
var btn_auto_pilot: Button = null; var btn_vfx_eye: Button = null; var btn_resume: Button = null; var btn_sw: Button = null
var draft_panel: PanelContainer = null; var draft_title: Label = null; var _selected_pool: String = ""; var _selected_idx: int = -1
var _slot_paused: bool = false; var _draft_paused: bool = false; var _current_draft_opts: Array = []

func setup(sb: BattleSandbox) -> void:
	sandbox = sb; if ResourceLoader.exists(ICONS_PATH): icons_tex = load(ICONS_PATH) as Texture2D
	_build_hud(); _refresh_slot_buttons()
	EventBus.wand_slots_updated.connect(func(_w: String, _a: Array, _b: Array) -> void: _selected_pool = ""; _selected_idx = -1; _refresh_slot_buttons())
	EventBus.player_level_up.connect(func(lv: int, opts: Array) -> void: _open_draft_modal(lv, opts))

func _sync_pause_state() -> void:
	btn_resume.visible = _slot_paused and not _draft_paused; EventBus.wand_edit_mode_toggled.emit(_slot_paused or _draft_paused)

func _make_jade_style(bg: Color, border: Color, bw: int = 2, rad: int = 8) -> StyleBoxFlat:
	var st: StyleBoxFlat = StyleBoxFlat.new(); st.bg_color = bg; st.border_color = border
	st.set_border_width_all(bw); st.set_corner_radius_all(rad); st.content_margin_left = 8.0; st.content_margin_right = 8.0; return st

func _apply_btn_jade_theme(b: Button, bg: Color, border: Color, font_col: Color = Color("#F8FAFC")) -> void:
	b.add_theme_stylebox_override("normal", _make_jade_style(bg, border, 2, 7)); b.add_theme_stylebox_override("hover", _make_jade_style(bg.lightened(0.14), border.lightened(0.25), 2, 7))
	b.add_theme_stylebox_override("pressed", _make_jade_style(bg.darkened(0.15), Color("#FDE68A"), 2, 7)); b.add_theme_color_override("font_color", font_col)

func _get_icon_atlas(col: int, row: int) -> AtlasTexture:
	if icons_tex == null: return null
	var at: AtlasTexture = AtlasTexture.new(); at.atlas = icons_tex; at.region = Rect2(col * 32, row * 32, 32, 32); return at

func _build_hud() -> void:
	var root: Control = Control.new(); root.set_anchors_preset(Control.PRESET_FULL_RECT); root.mouse_filter = Control.MOUSE_FILTER_IGNORE; root.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST; add_child(root)
	var st_panel: PanelContainer = PanelContainer.new(); st_panel.position = Vector2(12, 8); st_panel.custom_minimum_size = Vector2(246, 86)
	st_panel.add_theme_stylebox_override("panel", _make_jade_style(Color(0.03, 0.11, 0.13, 0.82), Color("#2D7A73"), 1, 8)); root.add_child(st_panel)
	lbl_status = Label.new(); lbl_status.add_theme_font_size_override("font_size", 12); lbl_status.add_theme_color_override("font_color", Color("#E2F8F5")); st_panel.add_child(lbl_status)
	var top_panel: PanelContainer = PanelContainer.new(); top_panel.position = Vector2(265, 6); top_panel.custom_minimum_size = Vector2(695, 118)
	top_panel.add_theme_stylebox_override("panel", _make_jade_style(Color(0.04, 0.13, 0.15, 0.86), Color("#D97706"), 2, 10)); root.add_child(top_panel)
	var top_box: VBoxContainer = VBoxContainer.new(); top_panel.add_child(top_box)
	lbl_wand_title = Label.new(); lbl_wand_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl_wand_title.add_theme_font_size_override("font_size", 13); lbl_wand_title.add_theme_color_override("font_color", Color("#FDE68A")); top_box.add_child(lbl_wand_title)
	hbox_active_slots = HBoxContainer.new(); hbox_active_slots.alignment = BoxContainer.ALIGNMENT_CENTER; top_box.add_child(hbox_active_slots)
	var bag_row: HBoxContainer = HBoxContainer.new(); bag_row.alignment = BoxContainer.ALIGNMENT_CENTER; top_box.add_child(bag_row)
	hbox_bag_slots = HBoxContainer.new(); bag_row.add_child(hbox_bag_slots)
	for i: int in range(10):
		var ab: Button = Button.new(); ab.custom_minimum_size = Vector2(82, 40); var idx_a: int = i
		ab.pressed.connect(func() -> void: _on_slot_clicked("active", idx_a)); hbox_active_slots.add_child(ab); _active_btns.append(ab)
	for j: int in range(4):
		var bb: Button = Button.new(); bb.custom_minimum_size = Vector2(86, 36); var idx_b: int = j
		bb.pressed.connect(func() -> void: _on_slot_clicked("bag", idx_b)); hbox_bag_slots.add_child(bb); _bag_btns.append(bb)
	btn_resume = Button.new(); btn_resume.text = "▶️ 结束内视·恢复御剑"; btn_resume.visible = false; _apply_btn_jade_theme(btn_resume, Color("#144238"), Color("#4ADE80"), Color("#FEF08A"))
	btn_resume.pressed.connect(func() -> void: _selected_pool = ""; _selected_idx = -1; _slot_paused = false; _sync_pause_state(); _refresh_slot_buttons()); bag_row.add_child(btn_resume)
	btn_vfx_eye = Button.new(); btn_vfx_eye.position = Vector2(970, 12); btn_vfx_eye.size = Vector2(168, 38); btn_vfx_eye.text = "👁️ 灵瞳护目:100%[V]"
	_apply_btn_jade_theme(btn_vfx_eye, Color("#0C2629"), Color("#38BDF8")); btn_vfx_eye.pressed.connect(_toggle_vfx_opacity); root.add_child(btn_vfx_eye)
	btn_sw = Button.new(); btn_sw.position = Vector2(970, 56); btn_sw.size = Vector2(168, 40); btn_sw.text = "轮转本命灵宝[Tab]"; btn_sw.icon = _get_icon_atlas(0, 0)
	_apply_btn_jade_theme(btn_sw, Color("#1A2436"), Color("#F59E0B"), Color("#FDE68A")); btn_sw.pressed.connect(func() -> void: sandbox.call("load_wand_by_index", int(sandbox.get("current_wand_idx")) + 1)); root.add_child(btn_sw)
	btn_auto_pilot = Button.new(); btn_auto_pilot.position = Vector2(24, 654); btn_auto_pilot.size = Vector2(180, 46); btn_auto_pilot.text = "☯️ 神识托管: 关 [G]"
	_apply_btn_jade_theme(btn_auto_pilot, Color("#0C2629"), Color("#4ADE80")); btn_auto_pilot.pressed.connect(_toggle_auto_pilot); root.add_child(btn_auto_pilot)
	var btn_draft: Button = Button.new(); btn_draft.position = Vector2(218, 654); btn_draft.size = Vector2(200, 46); btn_draft.text = "天道赐法·玉简[Space]"; btn_draft.icon = _get_icon_atlas(4, 0)
	_apply_btn_jade_theme(btn_draft, Color("#102A38"), Color("#38BDF8")); btn_draft.pressed.connect(func() -> void: _open_draft_modal(int(sandbox.get("player_level")), DataManager.roll_level_up_draft(3))); root.add_child(btn_draft)
	var btn_fuse: Button = Button.new(); btn_fuse.position = Vector2(432, 654); btn_fuse.size = Vector2(215, 46); btn_fuse.text = "乾坤炉·二合一 [F]"; btn_fuse.icon = _get_icon_atlas(7, 0)
	_apply_btn_jade_theme(btn_fuse, Color("#261832"), Color("#F59E0B"), Color("#FDE68A")); btn_fuse.pressed.connect(_trigger_bagua_fuse); root.add_child(btn_fuse)
	var btn_wave: Button = Button.new(); btn_wave.position = Vector2(660, 654); btn_wave.size = Vector2(200, 46); btn_wave.text = "破境·跃迁下一波 [N]"; btn_wave.icon = _get_icon_atlas(3, 0)
	_apply_btn_jade_theme(btn_wave, Color("#1D1B38"), Color("#C084FC")); btn_wave.pressed.connect(func() -> void: sandbox.call("_apply_wave_config", int(sandbox.get("wave_index")) + 1)); root.add_child(btn_wave)
	draft_panel = PanelContainer.new(); draft_panel.position = Vector2(310, 175); draft_panel.custom_minimum_size = Vector2(660, 345); draft_panel.visible = false
	draft_panel.add_theme_stylebox_override("panel", _make_jade_style(Color(0.04, 0.13, 0.15, 0.95), Color("#F59E0B"), 3, 12)); root.add_child(draft_panel)
	var dvbox: VBoxContainer = VBoxContainer.new(); draft_panel.add_child(dvbox)
	draft_title = Label.new(); draft_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER; draft_title.add_theme_color_override("font_color", Color("#FDE68A")); dvbox.add_child(draft_title)
	for k: int in range(3):
		var db: Button = Button.new(); db.custom_minimum_size = Vector2(620, 76); var d_idx: int = k; _apply_btn_jade_theme(db, Color("#0E292D"), Color("#4ADE80"))
		db.pressed.connect(func() -> void: if d_idx < _current_draft_opts.size(): _apply_draft_choice(_current_draft_opts[d_idx] as Dictionary)); dvbox.add_child(db); _draft_btns.append(db)

func _process(_delta: float) -> void:
	if sandbox == null: return
	var w: Dictionary = sandbox.get("wand_state") as Dictionary
	var shuf_txt: String = "⚠️走火乱序" if bool(w.get("is_shuffle", false)) else "☯️道心稳固(左→右)"
	var wrap_txt: String = " | 🔄周天回绕!" if bool(sandbox.get("last_wrap_triggered")) else ""
	var pause_txt: String = " | ⏳【神识内视·时停调槽】" if bool(sandbox.get("edit_paused")) else ""
	lbl_wand_title.text = "【%s】 %s | 灵力: %d/%d%s%s" % [str(w.get("name", "法器")), shuf_txt, int(w.get("current_mana", 0.0)), int(w.get("mana_max", 300.0)), wrap_txt, pause_txt]
	var bname: String = str(sandbox.get("active_boss_name"))
	var boss_txt: String = " | ⚠️%s %d/%d" % [bname, int(sandbox.get("active_boss_hp")), int(sandbox.get("active_boss_max_hp"))] if bname != "" else ""
	var stg_name: String = str(sandbox.stage_director.current_stage_name) if sandbox.stage_director != null else "黑风山·翠竹幽涧"
	lbl_status.text = "%s | 第%d/10波 | Lv.%d (%d/%d)\n斩妖:%d | 弹幕:%d/150%s\nWASD御剑 | 点槽时停 | Space玉简 | F八卦炉 | N跳波" % [
		stg_name, sandbox.wave_index, sandbox.player_level, sandbox.player_exp, sandbox.player_next_exp, sandbox.kill_count, sandbox.projectiles.size(), boss_txt
	]

func _unhandled_key_input(event: InputEvent) -> void:
	if not (event is InputEventKey and (event as InputEventKey).pressed and not (event as InputEventKey).echo): return
	var kc: Key = (event as InputEventKey).keycode
	if kc == KEY_G: _toggle_auto_pilot()
	elif kc == KEY_V: _toggle_vfx_opacity()
	elif kc == KEY_TAB: sandbox.call("load_wand_by_index", int(sandbox.get("current_wand_idx")) + 1)
	elif kc == KEY_SPACE: _open_draft_modal(int(sandbox.get("player_level")), DataManager.roll_level_up_draft(3))
	elif kc == KEY_F: _trigger_bagua_fuse()
	elif kc == KEY_N: sandbox.call("_apply_wave_config", int(sandbox.get("wave_index")) + 1)

func _toggle_auto_pilot() -> void:
	var next_val: bool = not sandbox.auto_pilot_enabled
	EventBus.auto_pilot_toggled.emit(next_val)
	btn_auto_pilot.text = "☯️ 神识托管: 开 [G]" if next_val else "☯️ 神识托管: 关 [G]"

func _toggle_vfx_opacity() -> void:
	sandbox.vfx_opacity = 0.45 if sandbox.vfx_opacity > 0.7 else 1.0
	btn_vfx_eye.text = "👁️ 灵瞳护目:%d%%[V]" % int(sandbox.vfx_opacity * 100.0)

func _refresh_slot_buttons() -> void:
	if sandbox == null: return
	if btn_sw != null: btn_sw.icon = _get_icon_atlas(sandbox.current_wand_idx, 0)
	var act: Array = sandbox.wand_state.get("active_slots", []) as Array; var bag: Array = sandbox.wand_state.get("bag_slots", []) as Array
	var btn_w: float = 64.0 if act.size() > 7 else 82.0
	for i: int in range(_active_btns.size()):
		var b: Button = _active_btns[i]; b.visible = (i < act.size()); b.custom_minimum_size = Vector2(btn_w, 40.0)
		if b.visible: _update_single_slot_btn(b, "active", i, str(act[i]))
	for j: int in range(_bag_btns.size()):
		var bb: Button = _bag_btns[j]; bb.visible = (j < bag.size())
		if bb.visible: _update_single_slot_btn(bb, "bag", j, str(bag[j]))

func _update_single_slot_btn(btn: Button, pool: String, idx: int, sid: String) -> void:
	var sp: Dictionary = DataManager.get_spell(sid)
	var prefix: String = "窍%d" % (idx + 1) if pool == "active" else "囊%d" % (idx + 1)
	var is_sel: bool = (_selected_pool == pool and _selected_idx == idx)
	if sp.is_empty():
		btn.text = "%s\n空窍" % prefix; btn.icon = _get_icon_atlas(7, 0); btn.tooltip_text = "空灵窍（点击可互换符箓）"
		_apply_btn_jade_theme(btn, Color("#0A1E22"), Color("#FDE68A") if is_sel else Color("#2A5C5A"), Color("#94A3B8"))
	else:
		var s_idx: int = int(SPELL_ICON_MAP.get(sid, 23))
		btn.icon = _get_icon_atlas(s_idx % 8, 1 + (s_idx / 8))
		btn.text = "%s\n%s" % [prefix, str(sp.get("name", sid)).substr(0, 4)]
		btn.tooltip_text = "%s (%s)\n%s" % [str(sp.get("name", "")), str(sp.get("spell_type", "")), str(sp.get("lore_desc", ""))]
		var b_col: Color = Color("#FDE68A") if is_sel else Color(str(sp.get("color_hex", "#4ADE80")))
		_apply_btn_jade_theme(btn, Color("#163832") if is_sel else Color("#0E282C"), b_col, Color("#FEF08A") if is_sel else Color("#F8FAFC"))

func _on_slot_clicked(pool: String, idx: int) -> void:
	if _draft_paused: return
	_slot_paused = true; _sync_pause_state()
	if _selected_pool == "":
		_selected_pool = pool; _selected_idx = idx; AudioManager.play_sfx("sfx_slot_drag_snap", 0.95)
	else:
		var arr1: Array = sandbox.wand_state["active_slots" if _selected_pool == "active" else "bag_slots"] as Array
		var arr2: Array = sandbox.wand_state["active_slots" if pool == "active" else "bag_slots"] as Array
		if _selected_idx >= 0 and _selected_idx < arr1.size() and idx >= 0 and idx < arr2.size():
			var tmp: Variant = arr1[_selected_idx]; arr1[_selected_idx] = arr2[idx]; arr2[idx] = tmp
			sandbox.wand_state["cursor"] = 0; AudioManager.play_sfx("sfx_slot_drag_snap", 1.12)
		_selected_pool = ""; _selected_idx = -1
	_refresh_slot_buttons()

func _trigger_bagua_fuse() -> void:
	var bag: Array = sandbox.wand_state.get("bag_slots", []) as Array; var idxs: Array[int] = []
	for i: int in range(bag.size()):
		if str(bag[i]) != "": idxs.append(i)
	if idxs.size() >= 2:
		var fused: Dictionary = sandbox.compiler.fuse_two_spells(str(bag[idxs[0]]), str(bag[idxs[1]]))
		if not fused.is_empty():
			bag[idxs[0]] = str(fused["spell_id"]); bag[idxs[1]] = ""; _refresh_slot_buttons()
			if sandbox.stage_director != null: sandbox.stage_director.trigger_player_action("cast_zhuxian_array", 0.55); sandbox.stage_director.spawn_shockwave(sandbox.player_pos, 180.0, Color("#F59E0B"))

func _open_draft_modal(lv: int, opts: Array) -> void:
	if opts.is_empty(): return
	_selected_pool = ""; _selected_idx = -1; _draft_paused = true; draft_panel.visible = true; _current_draft_opts = opts; _sync_pause_state()
	draft_title.text = "☯️ 天道赐法 · 昆仑玉简三选一 (境界 Lv.%d) — 择一道符入锦囊或淬炼本命灵宝" % lv
	for i: int in range(_draft_btns.size()):
		var b: Button = _draft_btns[i]; b.visible = (i < opts.size())
		if b.visible:
			var item: Dictionary = opts[i] as Dictionary; var sid: String = str(item.get("spell_id", item.get("upgrade_id", "")))
			var s_idx: int = int(SPELL_ICON_MAP.get(sid, 23)); var cat: String = str(item.get("draft_category", "SPELL"))
			b.icon = _get_icon_atlas(s_idx % 8, 1 + (s_idx / 8))
			b.text = "【%s】 %s — %s" % [str(item.get("spell_type", cat)), str(item.get("name", "")), str(item.get("lore_desc", item.get("desc", "")))]

func _apply_draft_choice(item: Dictionary) -> void:
	var w: Dictionary = sandbox.wand_state
	if str(item.get("draft_category", "")) == "WAND_UPGRADE":
		var field: String = str(item.get("target_field", "")); var op: String = str(item.get("op", "")); var val: Variant = item.get("value")
		if field == "capacity" and op == "add":
			var new_cap: int = clampi(int(w.get("capacity", 6)) + int(val), 1, 10); w["capacity"] = new_cap
			while (w["active_slots"] as Array).size() < new_cap: (w["active_slots"] as Array).append("")
		elif field == "is_shuffle": w["is_shuffle"] = false
		elif op == "mul": w[field] = maxf(float(w.get(field, 0.2)) * float(val), 0.04)
		elif op == "add": w[field] = float(w.get(field, 100.0)) + float(val)
	else:
		var sid: String = str(item.get("spell_id", "")); var bag: Array = w.get("bag_slots", []) as Array; var placed: bool = false
		for i: int in range(bag.size()):
			if str(bag[i]) == "": bag[i] = sid; placed = true; break
		if not placed:
			var act: Array = w.get("active_slots", []) as Array
			for j: int in range(act.size()):
				if str(act[j]) == "": act[j] = sid; placed = true; break
			if not placed and not bag.is_empty(): bag[0] = sid
	draft_panel.visible = false; _draft_paused = false; _slot_paused = false; _sync_pause_state(); _refresh_slot_buttons()
