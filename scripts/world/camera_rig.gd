class_name CameraRig
extends Camera3D
## Moves between shots. Every close-up stays on the line from the subject to the home position,
## which tools/world/layout.py keeps clear of scenery.

const HOME_EYE := Vector3(0, 27, 41)
const HOME_PITCH := 28.3
const HOME_FOV := 38.7
const HOME_REACH := 46.0
const WIDE := 16.0 / 9.0
## The part of the picture between the caption and the team cards. 1 is the top or the right edge.
const CLEAR := Rect2(-0.90, -0.64, 1.80, 1.20)

## How hard the camera is shaking. It dies away by itself.
var shake := 0.0
var _eye := HOME_EYE
var _aim := Vector3.ZERO
var _tween: Tween
var _subject: Node3D
var _distance := 14.0
var _rise := 1.0
var _clock := 0.0


func _ready() -> void:
	fov = HOME_FOV
	near = 0.3
	far = 260.0
	_aim = _home_aim()
	current = true


func _home_aim() -> Vector3:
	return HOME_EYE + Vector3(0, -sin(deg_to_rad(HOME_PITCH)), -cos(deg_to_rad(HOME_PITCH))) * HOME_REACH


func _process(delta: float) -> void:
	_clock += delta
	if is_instance_valid(_subject):
		var aim := _subject.global_position + Vector3(0, _rise, 0)
		var k := 1.0 - exp(-5.0 * delta)
		_aim = _aim.lerp(aim, k)
		_eye = _eye.lerp(_clear_eye(aim, _distance), k)
	shake = maxf(0.0, shake - delta * maxf(shake, 0.35) * 1.8)
	var sway := Vector3(sin(_clock * 0.31), sin(_clock * 0.23 + 1.0), 0) * _eye.distance_to(_aim) * 0.0035
	var jolt := Vector3(sin(_clock * 47.0), sin(_clock * 61.0 + 2.0), 0) * shake * 0.5
	look_at_from_position(_eye + sway, _aim + jolt)


## Fly to a free position.
func fly(eye: Vector3, aim: Vector3, secs := 1.4, to_fov := HOME_FOV, trans := Tween.TRANS_SINE) -> void:
	_subject = null
	if _tween:
		_tween.kill()
	if secs <= 0.0:
		_eye = eye
		_aim = aim
		fov = to_fov
		return
	_tween = create_tween().set_parallel().set_trans(trans).set_ease(Tween.EASE_IN_OUT)
	_tween.tween_property(self, "_eye", eye, secs)
	_tween.tween_property(self, "_aim", aim, secs)
	_tween.tween_property(self, "fov", to_fov, secs)


## The whole island.
func home(secs := 1.5) -> void:
	fly(HOME_EYE, _home_aim(), secs)


func close_up(point: Vector3, distance := 13.0, secs := 1.0) -> void:
	var aim := point + Vector3(0, 1.0 + distance * 0.055, 0)
	fly(_clear_eye(aim, distance), aim, secs)


## Keep something moving in the middle of the picture until the next shot.
func follow(subject: Node3D, distance := 15.0, rise := 1.6) -> void:
	if _tween:
		_tween.kill()
	fov = HOME_FOV
	_distance = distance
	_rise = rise
	_subject = subject


## Fit several points in one shot, looking the same way as the home position.
func frame(points: Array[Vector3], secs := 1.2) -> void:
	var back := (HOME_EYE - _home_aim()).normalized()
	var up := back.cross(Vector3.RIGHT)
	var tall := tan(deg_to_rad(HOME_FOV / 2))
	var all: Array[Vector3] = points.duplicate()
	for p in points:
		all.append(p + Vector3.UP * 2.6) # leave room for the figure and its name tag
	var middle := all[0]
	var reach := 16.0
	while reach < HOME_REACH * 0.92:
		# near points look bigger, so finding the middle takes a few goes
		for i in 3:
			var off := _spread(all, middle, back, up, reach * tall, reach).get_center() - CLEAR.get_center()
			middle += (Vector3.RIGHT * off.x * WIDE + up * off.y) * reach * tall
		if CLEAR.encloses(_spread(all, middle, back, up, reach * tall, reach)):
			fly(middle + back * reach, middle, secs)
			return
		reach += 1.0
	home(secs)


## The part of the picture that some points cover, from -1 to 1 each way.
func _spread(points: Array[Vector3], middle: Vector3, back: Vector3, up: Vector3, half: float, reach: float) -> Rect2:
	var box := Rect2()
	for i in points.size():
		var from := points[i] - middle
		var closer := reach / maxf(reach - from.dot(back), 1.0)
		var at := Vector2(from.x / WIDE, from.dot(up)) * closer / half
		box = Rect2(at, Vector2.ZERO) if i == 0 else box.expand(at)
	return box


func _clear_eye(aim: Vector3, distance: float) -> Vector3:
	var out := HOME_EYE - aim
	var flat := Vector2(out.x, out.z)
	var pitch := clampf(atan2(out.y, flat.length()), deg_to_rad(15), deg_to_rad(27))
	flat = flat.normalized() * cos(pitch)
	return aim + Vector3(flat.x, sin(pitch), flat.y) * distance
