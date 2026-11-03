# @MODULE: Main (主场景入口控制器)
# @DEPENDS_ON: BattleSandbox.gd, HudController.gd
# @GUARDRAIL: 严格遵循静态类型 GDScript 4.7；单文件 <= 200 行。
extends Node2D

const BattleSandboxScript: GDScript = preload("res://src/combat/BattleSandbox.gd")
const HudControllerScript: GDScript = preload("res://src/ui/HudController.gd")

var battle_sandbox: Node2D = null
var hud_controller: CanvasLayer = null


func _ready() -> void:
	battle_sandbox = BattleSandboxScript.new()
	add_child(battle_sandbox)

	hud_controller = HudControllerScript.new()
	add_child(hud_controller)
	hud_controller.call("setup", battle_sandbox)
	print_rich("[color=cyan][PASS] Main Playable Sandbox Initialized (1280x720 Landscape)[/color]")
