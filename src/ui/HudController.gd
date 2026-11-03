# @MODULE: HudController (1280x720横屏HUD、单法器+4格储物袋时停互换、三选一与八卦炉面板)
# @DEPENDS_ON: EventBus.gd, DataManager.gd, AudioManager.gd, BattleSandbox.gd
# @GUARDRAIL: 严格遵循静态类型 GDScript 4.7；单文件 <= 200 行；预留右上微信胶囊安全区。
class_name HudController
extends CanvasLayer

var sandbox: Node2D = null
var lbl_status: Label = null
var lbl_wand_title: Label = null
var hbox_active_slots: HBoxContainer = null
var hbox_bag_slots: HBoxContainer = null
var btn_auto_pilot: Button = null
var btn_vfx_eye: Button = null
var btn_resume: Button = null
var draft_panel: PanelContainer = null
var draft_vbox: VBoxContainer = null
var _selected_pool: String = ""
var _selected_idx: int = -1

func setup(sb: Node2D) -> void:
	sandbox = sb
	_build_hud()
	EventBus.wand_slots_updated.connect(func(_w: String, _a: Array, _b: Array) -> void: _refresh_slot_buttons())
	EventBus.player_level_up.connect(func(lv: int, opts: Array) -> void: _open_draft_modal(lv, opts))
	_refresh_slot_buttons()

func _build_hud() -> void:
	var root: Control = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT); root.mouse_filter = Control.MOUSE_FILTER_IGNORE; add_child(root)
	lbl_status = Label.new(); lbl_status.position = Vector2(20, 14)
	lbl_status.add_theme_font_size_override("font_size", 15); root.add_child(lbl_status)
	var top_box: VBoxContainer = VBoxContainer.new(); top_box.position = Vector2(310, 8); top_box.custom_minimum_size = Vector2(640, 125); root.add_child(top_box)
	lbl_wand_title = Label.new(); lbl_wand_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl_wand_title.add_theme_font_size_override("font_size", 15); top_box.add_child(lbl_wand_title)
	hbox_active_slots = HBoxContainer.new(); hbox_active_slots.alignment = BoxContainer.ALIGNMENT_CENTER; top_box.add_child(hbox_active_slots)
	var bag_row: HBoxContainer = HBoxContainer.new(); bag_row.alignment = BoxContainer.ALIGNMENT_CENTER; top_box.add_child(bag_row)
	hbox_bag_slots = HBoxContainer.new(); bag_row.add_child(hbox_bag_slots)
	btn_resume = Button.new(); btn_resume.text = "▶️ 完成调槽·恢复战斗"; btn_resume.visible = false
	btn_resume.pressed.connect(func() -> void: _selected_pool = ""; _selected_idx = -1; btn_resume.visible = false; EventBus.wand_edit_mode_toggled.emit(false); _refresh_slot_buttons())
	bag_row.add_child(btn_resume)
	btn_vfx_eye = Button.new(); btn_vfx_eye.position = Vector2(970, 14); btn_vfx_eye.size = Vector2(165, 36)
	btn_vfx_eye.text = "👁️ 灵光护目:100%[V]"; btn_vfx_eye.pressed.connect(_toggle_vfx_opacity); root.add_child(btn_vfx_eye)
	var btn_sw: Button = Button.new(); btn_sw.position = Vector2(970, 56); btn_sw.size = Vector2(165, 36); btn_sw.text = "🗡️ 切换本命法器[Tab]"
	btn_sw.pressed.connect(func() -> void: sandbox.call("load_wand_by_index", int(sandbox.get("current_wand_idx")) + 1)); root.add_child(btn_sw)
	btn_auto_pilot = Button.new(); btn_auto_pilot.position = Vector2(24, 652); btn_auto_pilot.size = Vector2(175, 46)
	btn_auto_pilot.text = "🤖 神识托管: 关 [G]"; btn_auto_pilot.pressed.connect(_toggle_auto_pilot); root.add_child(btn_auto_pilot)
	var btn_draft: Button = Button.new(); btn_draft.position = Vector2(215, 652); btn_draft.size = Vector2(195, 46); btn_draft.text = "🎁 天道赐法·三选一[Space]"
	btn_draft.pressed.connect(func() -> void: _open_draft_modal(int(sandbox.get("player_level")), DataManager.roll_level_up_draft(3))); root.add_child(btn_draft)
	var btn_fuse: Button = Button.new(); btn_fuse.position = Vector2(425, 652); btn_fuse.size = Vector2(215, 46); btn_fuse.text = "🔥 乾坤八卦炉二合一 [F]"
	btn_fuse.pressed.connect(_trigger_bagua_fuse); root.add_child(btn_fuse)
	var btn_wave: Button = Button.new(); btn_wave.position = Vector2(655, 652); btn_wave.size = Vector2(195, 46); btn_wave.text = "⏭️ 跃迁下一波兽潮 [N]"
	btn_wave.pressed.connect(func() -> void: sandbox.call("_apply_wave_config", int(sandbox.get("wave_index")) + 1)); root.add_child(btn_wave)
	draft_panel = PanelContainer.new(); draft_panel.position = Vector2(320, 175); draft_panel.custom_minimum_size = Vector2(640, 340); draft_panel.visible = false; root.add_child(draft_panel)
	draft_vbox = VBoxContainer.new(); draft_panel.add_child(draft_vbox)

func _process(_delta: float) -> void:
	if sandbox == null: return
	var w: Dictionary = sandbox.get("wand_state") as Dictionary
	var shuf_txt: String = "⚠️乱序随机" if bool(w.get("is_shuffle", false)) else "✅道心稳固(左→右)"
	var wrap_txt: String = " | 🔄周天回绕生效!" if bool(sandbox.get("last_wrap_triggered")) else ""
	lbl_wand_title.text = "【%s】 %s | 灵力: %d/%d%s | 点击任意两槽即时互换(时停)" % [
		str(w.get("name", "法器")), shuf_txt, int(w.get("current_mana", 0.0)), int(w.get("mana_max", 300.0)), wrap_txt
	]
	var bname: String = str(sandbox.get("active_boss_name"))
	var boss_txt: String = " | ⚠️%s HP:%d/%d" % [bname, int(sandbox.get("active_boss_hp")), int(sandbox.get("active_boss_max_hp"))] if bname != "" else ""
	lbl_status.text = "不周山 第%d/10波 | 境界 Lv.%d (灵气%d/%d) | 斩妖:%d | 弹幕:%d/150%s\n操作: WASD/左下拖拽 | 点槽位时停编程 | Space三选一 | F八卦炉 | N跳波测夔牛 | Tab换法器" % [
		int(sandbox.get("wave_index")), int(sandbox.get("player_level")), int(sandbox.get("player_exp")),
		int(sandbox.get("player_next_exp")), int(sandbox.get("kill_count")), (sandbox.get("projectiles") as Array).size(), boss_txt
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
	btn_auto_pilot.text = "🤖 神识托管: 开 [G]" if next_val else "🤖 神识托管: 关 [G]"

func _toggle_vfx_opacity() -> void:
	sandbox.vfx_opacity = 0.45 if sandbox.vfx_opacity > 0.7 else 1.0
	btn_vfx_eye.text = "👁️ 灵光护目:%d%%[V]" % int(sandbox.vfx_opacity * 100.0)

func _refresh_slot_buttons() -> void:
	if sandbox == null: return
	for c: Node in hbox_active_slots.get_children(): c.queue_free()
	for c: Node in hbox_bag_slots.get_children(): c.queue_free()
	var act: Array = sandbox.wand_state.get("active_slots", []) as Array
	var bag: Array = sandbox.wand_state.get("bag_slots", []) as Array
	for i: int in range(act.size()): hbox_active_slots.add_child(_make_slot_btn("active", i, str(act[i])))
	for j: int in range(bag.size()): hbox_bag_slots.add_child(_make_slot_btn("bag", j, str(bag[j])))

func _make_slot_btn(pool: String, idx: int, sid: String) -> Button:
	var btn: Button = Button.new()
	btn.custom_minimum_size = Vector2(92, 42) if pool == "active" else Vector2(88, 36)
	var sp: Dictionary = DataManager.get_spell(sid)
	var prefix: String = "[槽%d]" % (idx + 1) if pool == "active" else "[袋%d]" % (idx + 1)
	if sp.is_empty():
		btn.text = "%s 空" % prefix
		btn.modulate = Color(0.7, 0.7, 0.7)
	else:
		btn.text = "%s\n%s" % [prefix, str(sp.get("name", sid)).substr(0, 6)]
		btn.tooltip_text = "%s (%s)\n%s" % [str(sp.get("name", "")), str(sp.get("spell_type", "")), str(sp.get("lore_desc", ""))]
		btn.modulate = Color(str(sp.get("color_hex", "#F87171")))
	if _selected_pool == pool and _selected_idx == idx: btn.modulate = Color(1.4, 1.4, 0.4)
	btn.pressed.connect(func() -> void: _on_slot_clicked(pool, idx))
	return btn

func _on_slot_clicked(pool: String, idx: int) -> void:
	EventBus.wand_edit_mode_toggled.emit(true)
	btn_resume.visible = true
	if _selected_pool == "":
		_selected_pool = pool; _selected_idx = idx
		AudioManager.play_sfx("sfx_slot_drag_snap", 0.95)
	else:
		var arr1: Array = sandbox.wand_state["active_slots" if _selected_pool == "active" else "bag_slots"] as Array
		var arr2: Array = sandbox.wand_state["active_slots" if pool == "active" else "bag_slots"] as Array
		var tmp: Variant = arr1[_selected_idx]
		arr1[_selected_idx] = arr2[idx]; arr2[idx] = tmp
		_selected_pool = ""; _selected_idx = -1
		sandbox.wand_state["cursor"] = 0
		AudioManager.play_sfx("sfx_slot_drag_snap", 1.12)
	_refresh_slot_buttons()

func _trigger_bagua_fuse() -> void:
	var bag: Array = sandbox.wand_state.get("bag_slots", []) as Array
	var idxs: Array[int] = []
	for i: int in range(bag.size()):
		if str(bag[i]) != "": idxs.append(i)
	if idxs.size() >= 2:
		var fused: Dictionary = sandbox.compiler.fuse_two_spells(str(bag[idxs[0]]), str(bag[idxs[1]]))
		if not fused.is_empty():
			bag[idxs[0]] = str(fused["spell_id"]); bag[idxs[1]] = ""
			_refresh_slot_buttons()

func _open_draft_modal(lv: int, opts: Array) -> void:
	EventBus.wand_edit_mode_toggled.emit(true)
	draft_panel.visible = true
	for c: Node in draft_vbox.get_children(): c.queue_free()
	var title: Label = Label.new()
	title.text = "⚡ 天道赐法 · 肉鸽三选一 (境界 Lv.%d) — 点击词条直接入袋或淬炼法器" % lv
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	draft_vbox.add_child(title)
	for item_v: Variant in opts:
		var item: Dictionary = item_v as Dictionary
		var b: Button = Button.new()
		b.custom_minimum_size = Vector2(600, 74)
		var cat: String = str(item.get("draft_category", "SPELL"))
		b.text = "【%s】 %s — %s" % [str(item.get("spell_type", cat)), str(item.get("name", "")), str(item.get("lore_desc", ""))]
		b.pressed.connect(func() -> void: _apply_draft_choice(item))
		draft_vbox.add_child(b)

func _apply_draft_choice(item: Dictionary) -> void:
	var w: Dictionary = sandbox.wand_state
	if str(item.get("draft_category", "")) == "WAND_UPGRADE":
		var field: String = str(item.get("target_field", ""))
		var op: String = str(item.get("op", ""))
		var val: Variant = item.get("value")
		if field == "capacity" and op == "add":
			var new_cap: int = clampi(int(w.get("capacity", 6)) + int(val), 1, 10)
			w["capacity"] = new_cap
			while (w["active_slots"] as Array).size() < new_cap: (w["active_slots"] as Array).append("")
		elif field == "is_shuffle": w["is_shuffle"] = false
		elif op == "mul": w[field] = maxf(float(w.get(field, 0.2)) * float(val), 0.04)
		elif op == "add": w[field] = float(w.get(field, 100.0)) + float(val)
	else:
		var sid: String = str(item.get("spell_id", ""))
		var bag: Array = w.get("bag_slots", []) as Array
		var placed: bool = false
		for i: int in range(bag.size()):
			if str(bag[i]) == "": bag[i] = sid; placed = true; break
		if not placed:
			var act: Array = w.get("active_slots", []) as Array
			for j: int in range(act.size()):
				if str(act[j]) == "": act[j] = sid; placed = true; break
			if not placed and not bag.is_empty(): bag[0] = sid
	draft_panel.visible = false
	btn_resume.visible = false
	EventBus.wand_edit_mode_toggled.emit(false)
	_refresh_slot_buttons()
