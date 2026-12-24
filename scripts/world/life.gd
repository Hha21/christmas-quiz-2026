class_name WorldLife
extends Node3D
## Everything that moves by itself: the train, skaters, rides, villagers, smoke and weather.

const EXPRESS_SECS := 4.4
const CRUISE := 2.6
## Cars from front to back: model, then how far behind the engine it runs.
const TRAIN: Array[Array] = [["loco", 0.0], ["tender", 2.15], ["coach", 4.25], ["coach", 6.95], ["guards_van", 9.35]]
const TRAIN_SCALE := 0.9
## The radius of each pair of wheels, so they roll at the right speed.
const WHEELS: Dictionary[String, Array] = {"loco": [0.19, 0.34, 0.34], "tender": [0.23, 0.23], "coach": [0.21, 0.21], "guards_van": [0.21, 0.21]}
const CABLE := 0.72
const VILLAGE_STOP := Vector2(21.6, 11.0)
const MOUNTAIN_STOP := Vector2(11.2, -4.1)
## model, x, z, turn in degrees, resting loop
const PEOPLE: Array[Array] = [
	["villager_a", -7.0, 7.9, 30, "idle"], ["villager_b", -2.9, 6.9, -20, "idle"], ["villager_c", -8.9, 7.7, 10, "wave"],
	["villager_d", 2.9, 4.5, 0, "idle"], ["villager_a", 8.6, 4.6, 10, "wave"], ["villager_b", 11.6, 4.8, -10, "idle"],
	["villager_c", 19.6, 12.2, 30, "wave"], ["villager_d", -15.6, 8.4, 0, "idle"], ["villager_b", -19.3, 8.6, 20, "wave"],
	["carol_singers", -3.4, 7.6, -10, "sing"], ["elf", -2.5, -12.5, 20, "wave"], ["elf", 2.9, -13.1, -15, "dance"],
	["elf", 5.6, -13.5, -10, "hammer"], ["reindeer", 6.7, -13.7, 65, "graze"], ["reindeer", 9.0, -13.8, -40, "idle"],
	["penguin", -1.0, 12.3, 60, "idle"], ["penguin", 13.0, 11.4, -40, "cheer"], ["penguin", 18.2, -6.0, 20, "idle"],
	["penguin", 17.4, -6.2, 50, "waddle"], ["villager_a", 21.2, -4.0, -20, "wave"],
]
## model, middle x, z, how far it circles in x and z, seconds per lap
const SKATERS: Array[Array] = [["skater_a", 3.2, 8.35, 3.1, 0.85, 9.0], ["skater_b", 9.9, 8.3, 2.9, 0.8, -10.5], ["skater_c", 5.8, 12.0, 3.4, 0.45, 11.0]]
## Where smoke rises, as an offset from the ground under each building: x, z, then height.
const CHIMNEYS: Array[Vector3] = [Vector3(1.4, -15.65, 6.0), Vector3(-1.6, -15.4, 6.5), Vector3(23.5, -6.15, 4.3),
	Vector3(-13.9, 6.6, 4.0), Vector3(-10.9, 6.7, 3.8), Vector3(-21.7, 6.7, 3.7), Vector3(-17.2, 3.6, 3.6), Vector3(-7.7, 3.4, 3.7)]

var stage: Stage
var _railway := Curve3D.new()
var _chute := Curve3D.new()
var _lift := Curve3D.new()
var _cars: Array[Actor] = []
var _train_at := 40.0
var _train_free := true
var _passenger: Token
var _skaters: Array[Actor] = []
var _cabins: Array[Actor] = []
var _crowd: Array[Actor] = []
var _engine_smoke: CPUParticles3D
var _carousel: Actor
var _wheel: Actor
var _snow: GPUParticles3D
var _clock := 0.0
var _rods_at := Vector3.ZERO


func _ready() -> void:
	_load_path(_railway, "railway")
	_load_path(_chute, "chute")
	_load_path(_lift, "lift")
	_snow = stage.island.get_node("Snowfall")
	for car: Array in TRAIN:
		if Models.exists(car[0]):
			var node := _add(car[0], Vector3.ZERO)
			node.scale = Vector3.ONE * TRAIN_SCALE
			_cars.append(node)
			if _part(node, "rods"):
				_rods_at = _part(node, "rods").position
	if _cars:
		_engine_smoke = Fx.plume(1.5, 16, 1.8)
		_engine_smoke.local_coords = false
		_cars[0].add_child(_engine_smoke)
		_engine_smoke.position = Vector3(0, 1.95, 0.7)
	for p: Array in PEOPLE:
		if Models.exists(p[0]):
			var who := _add(p[0], _ground(p[1], p[2]))
			who.rotation.y = deg_to_rad(p[3])
			who.loop(p[4])
			_crowd.append(who)
	for k: Array in SKATERS:
		if Models.exists(k[0]):
			var who := _add(k[0], Vector3.ZERO)
			who.loop("glide")
			_skaters.append(who)
	for at in CHIMNEYS:
		var smoke := Fx.plume()
		add_child(smoke)
		smoke.position = _ground(at.x, at.y) + Vector3.UP * at.z
	if Models.exists("carousel"):
		_carousel = _add("carousel", _ground(17.1, 4.55))
	if Models.exists("ferris_wheel"):
		_wheel = _add("ferris_wheel", _ground(-9.6, -15.2))
	if Models.exists("gondola") and _lift.point_count > 1:
		for i in 6:
			_cabins.append(_add("gondola", Vector3.ZERO))


func _load_path(curve: Curve3D, name: String) -> void:
	curve.bake_interval = 0.1
	for p: Array in stage.island.paths.get(name, []):
		curve.add_point(Vector3(p[0], p[1], p[2]))


func _add(name: String, at: Vector3) -> Actor:
	var actor := Actor.new(name)
	add_child(actor)
	actor.position = at
	return actor


func _ground(x: float, z: float) -> Vector3:
	return Vector3(x, stage.island.height(x, z), z)


func _process(delta: float) -> void:
	_clock += delta
	if _train_free:
		# wait in the tunnel for a moment between trips
		_train_at += CRUISE * delta
		if _train_at > _railway.get_baked_length() + 22.0:
			_train_at = -4.0
	_place_train()
	for i in _skaters.size():
		_skate(_skaters[i], SKATERS[i])
	if _carousel:
		_part(_carousel, "top").rotation.y = _clock * 0.5
		for i in 6:
			var ride := _part(_carousel, "ride_%d" % i)
			if ride:
				ride.position.y = 0.18 * sin(_clock * 2.0 + i * 2.1)
	if _wheel:
		_part(_wheel, "wheel").rotation.z = _clock * 0.16
		for i in 8:
			var cabin := _part(_wheel, "cabin_%d" % i)
			if cabin:
				cabin.rotation.z = -_clock * 0.16
	var length := _lift.get_baked_length()
	for i in _cabins.size():
		_ride_cable(_cabins[i], fposmod(_clock * 0.9 + i * length * 2.0 / _cabins.size(), length * 2.0), length)


## Cabins go up one cable and come down the other, crossing over inside the stations.
func _ride_cable(cabin: Actor, gone: float, length: float) -> void:
	var at := pingpong(gone, length)
	var way := _lift.sample_baked(minf(at + 0.5, length)) - _lift.sample_baked(maxf(at - 0.5, 0.0))
	var side := way.cross(Vector3.UP).normalized() * (1.0 if gone < length else -1.0)
	cabin.position = _lift.sample_baked(at) + side * CABLE * smoothstep(0.0, 1.2, minf(at, length - at))
	cabin.rotation.y = atan2(-side.z, side.x)


func _part(of: Actor, name: String) -> Node3D:
	return of.model.find_child(name, true, false)


func _skate(who: Actor, k: Array) -> void:
	var a: float = _clock * TAU / k[5]
	who.position = Vector3(k[1] + cos(a) * k[3], stage.island.height(k[1], k[2]), k[2] + sin(a) * k[4])
	var way := Vector2(-sin(a) * k[3], cos(a) * k[4]) * signf(k[5])
	who.rotation.y = atan2(way.x, way.y)


# ---------------------------------------------------------------- the train
func _place_train() -> void:
	var length := _railway.get_baked_length()
	for i in _cars.size():
		var at := _train_at - float(TRAIN[i][1]) * TRAIN_SCALE
		var car := _cars[i]
		car.visible = at > 0.4 and at < length - 0.4
		if not car.visible:
			continue
		var here := _railway.sample_baked(at, true)
		var way := _railway.sample_baked(minf(at + 0.6, length), true) - _railway.sample_baked(maxf(at - 0.6, 0.0), true)
		car.global_transform = Transform3D(Basis.looking_at(way, Vector3.UP, true).scaled(Vector3.ONE * TRAIN_SCALE), here)
		_roll_wheels(car, TRAIN[i][0], at)
	if _engine_smoke:
		_engine_smoke.emitting = _cars[0].visible
	if is_instance_valid(_passenger):
		var coach := _cars[2] if _cars.size() > 2 else null
		if coach:
			_passenger.global_position = coach.to_global(Vector3(0, 0.55, 0))
			_passenger.rotation.y = 0.0


func _roll_wheels(car: Actor, name: String, gone: float) -> void:
	for k in WHEELS[name].size():
		var wheels := _part(car, "wheels_%d" % (k + 1))
		if wheels:
			wheels.rotation.x = fposmod(gone / (WHEELS[name][k] * TRAIN_SCALE), TAU)
	var rods := _part(car, "rods")
	if rods:
		# the rods hang from a pin on the driving wheels, so they go round without turning over
		var a := gone / (0.34 * TRAIN_SCALE)
		rods.position = _rods_at + Vector3(0, 0.16 * (1.0 - cos(a)), -0.16 * sin(a))


## How far along the line the engine is when its first coach stands at a platform.
func _stop_at(place: Vector2) -> float:
	return _railway.get_closest_offset(Vector3(place.x, 2.0, place.y)) + float(TRAIN[2][1]) * TRAIN_SCALE


func platform() -> Vector3:
	return _railway.sample_baked(_railway.get_closest_offset(Vector3(VILLAGE_STOP.x, 1.0, VILLAGE_STOP.y)))


## Bring the train into the village station. Returns how long that takes.
func summon_train() -> float:
	_train_free = false
	var stop := _stop_at(VILLAGE_STOP)
	_train_at = stop - 15.0
	stage.tween().tween_property(self, "_train_at", stop, 2.5).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	return 2.5


func seat() -> Node3D:
	return _cars[2] if _cars.size() > 2 else self


func board(token: Token) -> void:
	_passenger = token


func express() -> void:
	stage.tween().tween_property(self, "_train_at", _stop_at(MOUNTAIN_STOP), EXPRESS_SECS).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


func alight(_token: Token) -> void:
	_passenger = null


func release_train() -> void:
	_passenger = null
	_train_free = true


# ---------------------------------------------------------------- places and weather
func chute() -> Curve3D:
	return _chute


func great_tree() -> Vector3:
	return _ground(-5.1, 5.3) + Vector3.UP * 4.0


func lair() -> Vector3:
	return _ground(-20.6, 0.4)


func set_aurora(strength: float) -> void:
	var sky := stage.island.sky
	var now: float = sky.get_shader_parameter("aurora") if sky.get_shader_parameter("aurora") != null else 1.0
	create_tween().tween_method(func(v: float) -> void: sky.set_shader_parameter("aurora", v), now, strength, 1.6)


func set_blizzard(on: bool) -> void:
	_snow.speed_scale = 4.5 if on else 1.0
	_snow.amount_ratio = 1.0
	var env := stage.island.environment
	create_tween().tween_property(env, "fog_density", 0.016 if on else 0.0036, 1.4)


## A flurry of flakes, for when somebody shakes the globe.
func snow_storm(secs: float) -> void:
	for i in 5:
		Fx.burst(stage, Vector3(-16 + i * 8, 2 + i % 2 * 3, 6 - i % 3 * 5), Color(0.92, 0.96, 1.0, 0.9), 120, 13.0, 0.42, secs, -3.0, 70.0)
	_snow.speed_scale = 5.0
	create_tween().tween_property(_snow, "speed_scale", 1.0, secs)


func crowd_rests() -> void:
	for i in _crowd.size():
		_crowd[i].loop(PEOPLE[i][4])


func everyone_cheers() -> void:
	for who in _crowd:
		who.act("cheer")


## Whoever knows how to dance, dances.
func everyone_dances() -> void:
	for who in _crowd:
		if who.has("dance"):
			who.loop("dance")
