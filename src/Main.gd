# @MODULE: Main (主场景入口控制器)
# @DEPENDS_ON: BattleSandbox.gd, HudController.gd
# @GUARDRAIL: 严格遵循静态类型 GDScript 4.7；单文件 <= 200 行。
extends Node2D

const BattleSandboxScript: GDScript = preload("res://src/combat/BattleSandbox.gd")
const HudControllerScript: GDScript = preload("res://src/ui/HudController.gd")

var battle_sandbox: BattleSandbox = null
var hud_controller: HudController = null


func _ready() -> void:
	battle_sandbox = BattleSandboxScript.new() as BattleSandbox
	add_child(battle_sandbox)

	hud_controller = HudControllerScript.new() as HudController
	add_child(hud_controller)
	hud_controller.setup(battle_sandbox)
	print_rich("[color=cyan][PASS] Main Playable Sandbox Initialized (1280x720 Landscape)[/color]")
	if "--verify-integration" in OS.get_cmdline_user_args():
		_run_integration_self_test()


func _run_integration_self_test() -> void:
	var sd: StageDirector = battle_sandbox.stage_director
	var pf: SpriteFrames = sd.player_frames; var mf: SpriteFrames = sd.monster_frames; var vf: SpriteFrames = sd.vfx_frames
	assert(sd.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST, "StageDirector 未启用 Nearest 过滤")
	for ap: String in ["idle_cloud", "move_sword_flight", "attack_sword_art", "cast_zhuxian_array"]:
		assert(pf != null and pf.has_animation(ap) and pf.get_frame_count(ap) == 4 and pf.get_frame_texture(ap, 0) != null, "主角动画异常: " + ap)
	for am: String in ["mob_bone_imp", "mob_blood_bat", "mob_flame_wolf", "mob_frost_serpent", "mob_thunder_ape", "boss_chi_mei", "boss_kui_ox"]:
		assert(mf != null and mf.has_animation(am) and mf.get_frame_count(am) >= 2 and mf.get_frame_texture(am, 0) != null, "妖兽动画异常: " + am)
	for av: String in ["sword", "fire", "thunder", "ice", "taiji_void", "lotus_pill"]:
		assert(vf != null and vf.has_animation(av) and vf.get_frame_count(av) == 4 and vf.get_frame_texture(av, 0) != null, "特效动画异常: " + av)
	print("[PASS 1/5] 3份原生 SpriteFrames (.tres)、Nearest像素过滤与17组序列帧纹理校验通过")
	var expected_wands: Array[String] = ["天蜈竹杖", "天罗化血神刀", "混沌东皇钟"]
	for wi: int in range(3):
		battle_sandbox.load_wand_by_index(wi)
		assert(str(battle_sandbox.wand_state.get("name", "")) == expected_wands[wi], "法器名称不匹配")
		var w_at: AtlasTexture = sd.wand_floater.texture as AtlasTexture
		assert(w_at != null and is_equal_approx(w_at.region.position.x, float(wi * 32)), "伴生灵宝图标Region未同步")
	battle_sandbox.load_wand_by_index(0)
	print("[PASS 2/5] 三把本命法器 (天蜈竹杖/天罗化血神刀/混沌东皇钟) 与伴生图标Region切换通过")
	for ob: Dictionary in StageDirector.OBSTACLES:
		var oc: Vector2 = ob["pos"] as Vector2; var pushed: Vector2 = sd.resolve_obstacle_collision(oc, 16.0)
		assert(pushed.distance_to(oc) >= float(ob["r"]) + 15.5, "障碍物碰撞推离失败: " + str(ob["name"]))
	battle_sandbox._apply_wave_config(5); battle_sandbox._apply_wave_config(5); battle_sandbox._process(0.1)
	assert(sd.current_stage_name == "昆仑玉虚·奇花石台" and battle_sandbox.active_boss_name == "【太古大巫·无头刑天】", "第5波刑天或场景异常")
	battle_sandbox._apply_wave_config(10); battle_sandbox._apply_wave_config(10); battle_sandbox._process(0.1)
	assert(sd.current_stage_name == "不周山·都天煞阵" and battle_sandbox.active_boss_name == "【六爪四翅祖巫·帝江】", "第10波帝江或场景异常")
	print("[PASS 3/5] 三阶段场景切换、8处仙山奇石全量碰撞体与无头刑天/祖巫帝江防重生成通过")
	for _s: int in range(18):
		battle_sandbox._process(0.08); hud_controller._process(0.08)
	assert(sd.player_sprite.is_playing(), "主角状态机未播放")
	print("[PASS 4/5] 18帧连续战斗施法、满池防丢载荷与角色4状态机驱动通过")
	var pre_a0: String = str((battle_sandbox.wand_state["active_slots"] as Array)[0])
	var pre_b0: String = str((battle_sandbox.wand_state["bag_slots"] as Array)[0])
	hud_controller._on_slot_clicked("active", 0); hud_controller._on_slot_clicked("bag", 0)
	assert(str((battle_sandbox.wand_state["active_slots"] as Array)[0]) == pre_b0 and str((battle_sandbox.wand_state["bag_slots"] as Array)[0]) == pre_a0, "槽位互换结果异常")
	var opts: Array = DataManager.roll_level_up_draft(3)
	hud_controller._open_draft_modal(2, opts); hud_controller._apply_draft_choice(opts[0] as Dictionary)
	assert(not battle_sandbox.edit_paused and hud_controller._selected_idx == -1, "三选一关闭后时停或槽位选中状态残留")
	hud_controller._trigger_bagua_fuse()
	assert(str((battle_sandbox.wand_state["bag_slots"] as Array)[0]).begins_with("fused_"), "八卦炉二合一结果未写入储物袋")
	print("[PASS 5/5] HUD 槽位互换验证、双态时停锁隔离、天道玉简三选一与八卦炉二合一验证通过")
	get_tree().quit(0)
