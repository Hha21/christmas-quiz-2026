class_name Actor
extends Node3D
## A character or prop on the island. Models face +Z. Plays its resting loop when nothing else is on.

var model: Node3D
var rest := "idle"
var _player: AnimationPlayer
var _turn: Tween
var _size: Tween


func _init(name: String, tint := Color.WHITE) -> void:
	model = Models.make(name, tint)
	add_child(model)
	var found := model.find_children("*", "AnimationPlayer", true, false)
	if found:
		_player = found[0]
		_player.playback_default_blend_time = 0.12


func _ready() -> void:
	loop(rest)


func has(anim: String) -> bool:
	return _player != null and _player.has_animation(anim)


## Play something once, then go back to resting.
func act(anim: String, speed := 1.0) -> void:
	if not has(anim):
		return
	_player.get_animation(anim).loop_mode = Animation.LOOP_NONE
	_player.stop(true)
	_player.play(anim, -1, speed)
	if has(rest):
		_player.queue(rest)


## Change the resting loop.
func loop(anim: String, speed := 1.0) -> void:
	rest = anim
	if not has(anim):
		return
	_player.get_animation(anim).loop_mode = Animation.LOOP_LINEAR
	_player.play(anim, -1, speed)
	# spread the crowd out, so nobody moves in step
	_player.advance(randf() * _player.get_animation(anim).length)


## Turn towards a point. `open` (0 to 1) swings part of the way round to the viewer, as an actor on a stage would.
func face(point: Vector3, secs := 0.25, open := 0.0) -> void:
	var flat := point - global_position
	if Vector2(flat.x, flat.z).length() > 0.01:
		var viewer := CameraRig.HOME_EYE - global_position
		turn_to(lerp_angle(atan2(flat.x, flat.z), atan2(viewer.x, viewer.z), open), secs)


func turn_to(yaw: float, secs := 0.25) -> void:
	if _turn:
		_turn.kill()
	_turn = create_tween()
	_turn.tween_property(self, "rotation:y", rotation.y + angle_difference(rotation.y, yaw), secs).set_trans(Tween.TRANS_SINE)


## Grow from nothing with a bounce, or shrink away and hide.
func pop_in(to := 1.0, secs := 0.45) -> void:
	show()
	scale = Vector3.ONE * 0.01
	_resize(to, secs, Tween.TRANS_BACK, Tween.EASE_OUT)


func pop_out(secs := 0.3) -> void:
	_resize(0.01, secs, Tween.TRANS_BACK, Tween.EASE_IN)
	_size.tween_callback(hide)


func resize(to: float, secs := 0.25) -> void:
	_resize(to, secs, Tween.TRANS_SINE, Tween.EASE_OUT)


func _resize(to: float, secs: float, trans: Tween.TransitionType, ease: Tween.EaseType) -> void:
	if _size:
		_size.kill()
	_size = create_tween()
	_size.tween_property(self, "scale", Vector3.ONE * to, secs).set_trans(trans).set_ease(ease)


## A quick wash of colour over the whole model.
func flash(colour: Color, secs := 0.5) -> void:
	create_tween().tween_method(func(a: float) -> void:
		Models.set_look(model, &"flash", Color(colour, a)), 0.85, 0.0, secs)
