class_name BoardView
extends Node3D
## Draws the mountain, the trail, the tokens and the dice, and animates each round.

const MODELS := "res://assets/models/%s.glb"
const TILE_SCALE := 0.98
const TOKEN_SCALE := 1.7
const CROWD_SCALE := 1.15
const HOP_TIME := 0.30
const TILE_TINTS: Array[Color] = [Color("#fff0d2"), Color("#6f94cf")]
const EFFECT_TINTS := {"gift": Color("#ff8fa3"), "gust": Color("#a9e4ec")}
## Card centres in the HUD, so each team's dice land above its own card.
const DICE_Y := 770.0

var _tokens: Array[Node3D] = []
var _dice: Array[Node3D] = []
var _camera: Camera3D
var _noise := FastNoiseLite.new()


func _ready() -> void:
	_noise.seed = 12
	_noise.frequency = 0.09
	_build_light()
	_build_ground()
	_build_tiles()
	_build_scenery()
	_build_snowfall()
	_build_tokens()
	GameManager.move_started.connect(_on_move_started)
	GameManager.effects_started.connect(_on_effects_started)
	GameManager.state_changed.connect(_on_state_changed)
	GameManager.match_started.connect(_build_tokens)


# ---------------------------------------------------------------- world
func height(x: float, z: float) -> float:
	var climb := smoothstep(11.0, -12.0, z) * 6.0
	return climb + _noise.get_noise_2d(x, z) * 0.35 + maxf(0.0, absf(x) - 14.0) * 0.12


func tile_point(id: int) -> Vector3:
	var p := GameManager.graph.tiles[id].pos
	return Vector3(p.x, height(p.x, p.y) + 0.24, p.y)


func _build_light() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#0f2348")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#b3c5ea")
	env.ambient_light_energy = 0.42
	env.fog_enabled = true
	env.fog_light_color = Color("#1d3a6b")
	env.fog_density = 0.006
	var world := WorldEnvironment.new()
	world.environment = env
	add_child(world)
	var moon := DirectionalLight3D.new()
	moon.rotation_degrees = Vector3(-52, -38, 0)
	moon.light_color = Color("#ffe9cf")
	moon.light_energy = 0.62
	moon.shadow_enabled = true
	moon.directional_shadow_max_distance = 60.0
	add_child(moon)
	_camera = Camera3D.new()
	_camera.fov = 39.5
	add_child(_camera)
	_camera.look_at_from_position(Vector3(0, 25.0, 28.0), Vector3(0, 1.2, 1.9))


func _build_ground() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(0)
	var step := 1.0
	for i in range(-34, 34):
		for j in range(-26, 18):
			var c: Array[Vector3] = []
			for o: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]:
				var x := (i + o.x) * step
				var z := (j + o.y) * step
				c.append(Vector3(x, height(x, z), z))
			for k: int in [0, 1, 2, 0, 2, 3]:
				st.add_vertex(c[k])
	st.generate_normals()
	var ground := MeshInstance3D.new()
	ground.mesh = st.commit()
	ground.material_override = _flat(Color("#8ba4cd"), 0.95)
	add_child(ground)


func _flat(color: Color, rough := 0.6) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = rough
	return m


func _spawn(model: String, at: Vector3, size := 1.0, turn := 0.0, tint: Variant = null) -> Node3D:
	var n: Node3D = load(MODELS % model).instantiate()
	add_child(n)
	n.position = at
	n.scale = Vector3.ONE * size
	n.rotation.y = turn
	if tint is Color:
		for mi: MeshInstance3D in n.find_children("*", "MeshInstance3D", true, false):
			for s in mi.mesh.get_surface_count():
				var m := mi.mesh.surface_get_material(s)
				if m and m.resource_name.begins_with("Tint"):
					mi.set_surface_override_material(s, _flat(tint, 0.4))
	return n


## Flat strips between tiles, so the route and its forks are easy to follow.
func _build_path() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(0)
	for t: BoardTileData in GameManager.graph.tiles.values():
		for n in t.next:
			var a := tile_point(t.id) - Vector3(0, 0.10, 0)
			var b := tile_point(n) - Vector3(0, 0.10, 0)
			var side := (b - a).cross(Vector3.UP).normalized() * 0.26
			for v: Vector3 in [a - side, a + side, b + side, a - side, b + side, b - side]:
				st.set_normal(Vector3.UP)
				st.add_vertex(v)
	var path := MeshInstance3D.new()
	path.mesh = st.commit()
	var m := _flat(Color("#f3dcab"), 0.9)
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	path.material_override = m
	path.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(path)


func _build_tiles() -> void:
	_build_path()
	var graph := GameManager.graph
	for t: BoardTileData in graph.tiles.values():
		var at := tile_point(t.id)
		match t.type:
			"start", "finish", "junction":
				_spawn("tile_" + t.type, at, TILE_SCALE)
			"ice", "drift":
				_spawn("tile_" + t.type, at, TILE_SCALE, t.id * 0.8)
			_:
				_spawn("tile_standard", at, TILE_SCALE, 0.0, EFFECT_TINTS.get(t.type, TILE_TINTS[t.id % 2]))
		if t.type == "gift":
			_spawn("prop_gift", at + Vector3(0.42, 0.05, -0.36), 0.9, 0.5)
		elif t.type == "gust":
			_spawn("prop_wind", at + Vector3(-0.45, 0.05, -0.4), 1.0)
	var glow := OmniLight3D.new()
	glow.light_color = Color("#ffb45c")
	glow.light_energy = 2.2
	glow.omni_range = 7.0
	glow.position = tile_point(graph.finish_id) + Vector3(0, 2.2, 1.6)
	add_child(glow)


func _build_scenery() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 25
	var spots: Array[Vector2] = []
	for t: BoardTileData in GameManager.graph.tiles.values():
		spots.append(t.pos)
	var placed := 0
	for attempt in 900:
		if placed >= 62:
			break
		var p := Vector2(rng.randf_range(-19, 19), rng.randf_range(-15, 10.5))
		# Keep clear of the trail and of the workshop.
		if p.distance_to(GameManager.graph.tiles[GameManager.graph.finish_id].pos) < 3.8:
			continue
		if spots.any(func(s: Vector2) -> bool: return s.distance_to(p) < 1.95):
			continue
		spots.append(p)
		placed += 1
		_spawn("prop_pine", Vector3(p.x, height(p.x, p.y) - 0.05, p.y), rng.randf_range(0.55, 1.0), rng.randf() * TAU)
	for m: Vector3 in [Vector3(-15, 2.4, -23), Vector3(-6, 2.0, -25), Vector3(5, 2.2, -25), Vector3(14, 2.6, -23)]:
		_spawn("prop_mountain", m + Vector3(0, 2.0, 0), rng.randf_range(1.3, 1.8), rng.randf() * TAU)
	var home := tile_point(GameManager.graph.finish_id)
	for side: float in [-1.0, 1.0]:
		_spawn("prop_candy", home + Vector3(side * 1.45, -0.1, 0.9), 1.1, PI if side < 0 else 0.0)


## Only a few flakes: heavy snowfall turns to mush in a compressed video call.
func _build_snowfall() -> void:
	var snow := CPUParticles3D.new()
	snow.amount = 45
	snow.lifetime = 11.0
	snow.preprocess = 11.0
	snow.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	snow.emission_box_extents = Vector3(17, 0.5, 13)
	snow.position = Vector3(0, 14, 0)
	snow.direction = Vector3(0.2, -1, 0)
	snow.spread = 12.0
	snow.gravity = Vector3.ZERO
	snow.initial_velocity_min = 0.9
	snow.initial_velocity_max = 1.4
	var flake := SphereMesh.new()
	flake.radius = 0.07
	flake.height = 0.14
	flake.radial_segments = 6
	flake.rings = 3
	var m := _flat(Color.WHITE)
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	flake.material = m
	snow.mesh = flake
	add_child(snow)


# ---------------------------------------------------------------- tokens
func _build_tokens() -> void:
	for n in _tokens:
		n.queue_free()
	_tokens.clear()
	for i in GameManager.teams.size():
		var model: String = GameManager.tokens[GameManager.teams[i].token]["model"]
		_tokens.append(_spawn(model, Vector3.ZERO, TOKEN_SCALE, 0.0, GameManager.color_of(i)))
	_settle(false)


## Five fixed places around a tile, so tokens never overlap, even in mid-hop.
func _slot(team: int, sharing: int, order: int) -> Vector3:
	if sharing <= 1:
		return Vector3(0, 0.05, 0)
	var a := TAU * order / sharing + (0.0 if sharing == 2 else -PI / 2)
	var r := 0.54 if sharing == 2 else 0.70
	return Vector3(cos(a) * r, 0.05, sin(a) * r)


func _settle(animate := true) -> void:
	var by_tile := {}
	for i in GameManager.teams.size():
		by_tile.get_or_add(GameManager.teams[i].tile, []).append(i)
	for id: int in by_tile:
		var here: Array = by_tile[id]
		for k in here.size():
			var token := _tokens[here[k]]
			var to := tile_point(id) + _slot(here[k], here.size(), k)
			var size := Vector3.ONE * (TOKEN_SCALE if here.size() < 3 else CROWD_SCALE)
			if animate:
				var tw := create_tween().set_parallel()
				tw.tween_property(token, "position", to, 0.25).set_trans(Tween.TRANS_SINE)
				tw.tween_property(token, "scale", size, 0.25)
			else:
				token.position = to
				token.scale = size


func _hop_along(tw: Tween, team: int, path: Array[int], hop_height := 0.9, secs := HOP_TIME) -> void:
	var token := _tokens[team]
	var from := token.position
	for id in path:
		var to := tile_point(id) + _slot(team, 5, team)
		tw.tween_method(func(t: float) -> void:
			token.position = from.lerp(to, t) + Vector3.UP * sin(t * PI) * hop_height, 0.0, 1.0, secs)
		tw.tween_callback(Sfx.play.bind("hop", 0.9 + team * 0.08))
		from = to


func _on_state_changed(state: GameManager.State) -> void:
	match state:
		GameManager.State.ROUND_QUIZ, GameManager.State.HOST_INPUT_LOCK:
			_clear_dice()
			_settle(false)


# ---------------------------------------------------------------- dice and movement
func _on_move_started(plans: Array[MatchRules.MovePlan]) -> void:
	_clear_dice()
	Sfx.play("dice")
	for p in plans:
		for k in p.dice.size():
			_throw_die(p.team, k, p.dice.size(), p.dice[k])
	await get_tree().create_timer(2.0, true, false, false).timeout
	_put_dice_away()
	var longest := 0.1
	for p in plans:
		if p.path:
			var tw := create_tween()
			tw.tween_interval(p.team * 0.05)
			_hop_along(tw, p.team, p.path)
			longest = maxf(longest, p.team * 0.05 + p.path.size() * HOP_TIME)
	await get_tree().create_timer(longest + 0.15, true, false, false).timeout
	GameManager.movement_finished()


func _on_effects_started(plans: Array[MatchRules.MovePlan]) -> void:
	await get_tree().create_timer(0.9, true, false, false).timeout
	var sounds := {}
	for p in plans:
		if p.effect:
			sounds["gift" if p.effect in ["gift", "ice"] else "hazard"] = true
		if p.effect_path:
			var slide := p.effect in ["ice", "gust"]
			_hop_along(create_tween(), p.team, p.effect_path, 0.08 if slide else 1.1, 0.45)
	for s: String in sounds:
		Sfx.play(s)
	await get_tree().create_timer(1.1, true, false, false).timeout
	_settle()
	await get_tree().create_timer(0.35, true, false, false).timeout
	GameManager.effects_finished()


## Turn the die so the rolled face points at the camera. Opposite faces add up to 7.
static func face_rotation(value: int) -> Vector3:
	return {1: Vector3(PI / 2, 0, 0), 2: Vector3.ZERO, 3: Vector3(0, -PI / 2, 0),
		4: Vector3(0, PI / 2, 0), 5: Vector3(0, PI, 0), 6: Vector3(-PI / 2, 0, 0)}[value]


func _throw_die(team: int, index: int, count: int, value: int) -> void:
	var die: Node3D = load(MODELS % "dice").instantiate()
	_camera.add_child(die)
	for mi: MeshInstance3D in die.find_children("*", "MeshInstance3D", true, false):
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_dice.append(die)
	var x := HudLayout.card_center(team).x + (index - (count - 1) / 2.0) * 128.0
	var spot := _camera.to_local(_camera.project_position(Vector2(x, DICE_Y), 9.0))
	var size := 0.50
	die.scale = Vector3.ONE * size
	die.position = spot + Vector3(randf_range(-0.4, 0.4), 3.4, 0)
	# Square the die up to the camera, or dice near the screen edge look skewed.
	var land := Basis.looking_at(spot) * Basis.from_euler(Vector3(0.22, -0.24, 0.0)) * Basis.from_euler(face_rotation(value))
	var spin := Vector3(randf_range(7, 11), randf_range(5, 9), randf_range(-3, 3))
	var tw := create_tween().set_parallel()
	tw.tween_property(die, "position", spot, 0.95).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT).set_delay(team * 0.05)
	tw.tween_method(func(t: float) -> void:
		die.basis = (land * Basis.from_euler(spin * (1.0 - t))).scaled(Vector3.ONE * size), 0.0, 1.0, 1.1) \
		.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func _put_dice_away() -> void:
	for d in _dice:
		var tw := create_tween()
		tw.tween_property(d, "position:y", d.position.y - 2.5, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_IN)
		tw.tween_callback(d.hide)


func _clear_dice() -> void:
	for d in _dice:
		d.queue_free()
	_dice.clear()
