class_name DiceTray
extends Node3D
## Dice that tumble up in front of the camera and settle above each team's card.

const DEPTH := 9.0
const SIZE := 0.62
## How far to turn the die so that each face looks at the camera.
const SHOW: Dictionary[int, Vector3] = {1: Vector3.ZERO, 2: Vector3(0, 90, 0), 3: Vector3(90, 0, 0),
	4: Vector3(-90, 0, 0), 5: Vector3(0, -90, 0), 6: Vector3(0, 180, 0)}
const ROLL_SECS := 1.25


## Where a point on the 1920 x 1080 canvas sits in front of the camera.
static func on_screen(at: Vector2) -> Vector3:
	var tall := 2.0 * tan(deg_to_rad(CameraRig.HOME_FOV / 2)) * DEPTH
	return Vector3((at.x / 1080.0 - 16.0 / 18.0) * tall, (0.5 - at.y / 1080.0) * tall, -DEPTH)


func roll(team: int, dice: Array[int], delay: float) -> void:
	var middle := HudLayout.card_center(team)
	for i in dice.size():
		var die := Models.make("die")
		Models.set_look(die, &"studio", 1.0)
		die.scale = Vector3.ONE * SIZE
		add_child(die)
		var x := middle.x + (i - (dice.size() - 1) / 2.0) * 120.0
		var rest := on_screen(Vector2(x, HudLayout.CARD_TOP - 66))
		var top := on_screen(Vector2(x + randf_range(-60, 60), 470 + randf_range(-50, 50)))
		var from := on_screen(Vector2(x - 160, 1180))
		die.position = from
		var lean := Basis.from_euler(Vector3(deg_to_rad(14), deg_to_rad(-16), 0))
		var facing := lean * Basis.from_euler(SHOW[dice[i]] * (PI / 180.0))
		var axis := Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-0.6, 0.6)).normalized()
		var tween := die.create_tween() # stops if the die is cleared away in mid air
		tween.tween_interval(delay + i * 0.12)
		tween.tween_method(func(t: float) -> void:
			var up := 1.0 - (1.0 - t) * (1.0 - t)
			die.position = from.lerp(top, up)
			die.basis = facing.rotated(axis, (1.0 - t * 0.45) * 16.0).scaled(Vector3.ONE * SIZE), 0.0, 1.0, ROLL_SECS * 0.42)
		tween.tween_method(func(t: float) -> void:
			var drop := 1.0 - absf(cos(t * PI * 1.5)) * pow(1.0 - t, 1.4)
			die.position = top.lerp(rest, clampf(drop, 0.0, 1.0))
			die.basis = facing.rotated(axis, 8.8 * pow(1.0 - t, 2.0)).scaled(Vector3.ONE * SIZE), 0.0, 1.0, ROLL_SECS * 0.58)


func clear() -> void:
	for die: Node3D in get_children():
		var tween := die.create_tween()
		tween.tween_property(die, "scale", Vector3.ONE * 0.01, 0.2)
		tween.tween_callback(die.queue_free)
