class_name Stage
extends Node3D
## The island, the playing pieces and the camera. Follows the match and acts out what happens.

## A token has just come to rest on its team's tile.
signal landed(team: int)

const TILE_TOP := 0.22
## The tiles on the wooden bridge over the frozen river.
const BRIDGE := [27, 28]
const HOP_SECS := 0.30
const THROW_HEIGHT := 5.5
## Where tokens stand when they share a tile, and how much they shrink to fit.
const SLOTS: Array[Array] = [[], [Vector2.ZERO], [Vector2(-0.66, 0), Vector2(0.66, 0)],
	[Vector2(-0.80, 0.25), Vector2(0.80, 0.25), Vector2(0, -0.6)],
	[Vector2(-0.68, 0.5), Vector2(0.68, 0.5), Vector2(-0.68, -0.6), Vector2(0.68, -0.6)],
	[Vector2(-1.15, 0.45), Vector2(0, 0.62), Vector2(1.15, 0.45), Vector2(-0.6, -0.62), Vector2(0.6, -0.62)]]
const SLOT_SIZE: Array[float] = [1.0, 1.0, 0.86, 0.78, 0.72, 0.70]
const CAST: PackedStringArray = ["humbug", "yeti", "santa", "sleigh_team", "present", "snowball", "swag_sack",
	"cracker", "mug", "wheel", "die", "toboggan", "camera", "rocket", "trophy"]

var graph: BoardGraph
var island := Island.new()
var rig := CameraRig.new()
var dice := DiceTray.new()
var life := WorldLife.new()
var show_time := Show.new()
var tokens: Array[Token] = []
var tiles: Dictionary[int, Node3D] = {}
var acts: Acts
var _last_state := GameManager.State.TITLE
var _scene: Array[Tween] = []
var _props: Array[Node] = []
var _sharpness := 1.0
var _slow_checks := 0


func _ready() -> void:
	graph = GameManager.graph
	Models.warm_up(CAST)
	add_child(island)
	add_child(rig)
	rig.add_child(dice)
	life.stage = self
	add_child(life)
	show_time.stage = self
	add_child(show_time)
	acts = Acts.new(self)
	for id in graph.tiles:
		_lay_tile(graph.tiles[id])
	_fit_picture()
	get_viewport().size_changed.connect(_fit_picture)
	Settings.changed.connect(_fit_picture)
	if OS.has_feature("web"):
		var clock := Timer.new()
		clock.wait_time = 2.5
		clock.autostart = true
		clock.timeout.connect(_keep_smooth)
		add_child(clock)
	GameManager.match_started.connect(_set_out_tokens)
	GameManager.board_reset.connect(reset)
	GameManager.move_started.connect(_on_move)
	GameManager.beat_started.connect(func(b: Beat) -> void: acts.open(b))
	GameManager.beat_resolved.connect(func(b: Beat) -> void: acts.play(b))
	GameManager.state_changed.connect(_on_state)
	_set_out_tokens()
	show_time.title()


## In a browser, a slow phone or laptop gets a softer picture instead of a jerky one.
func _keep_smooth() -> void:
	if get_window().has_focus() and Engine.get_frames_per_second() < 26.0 and Engine.time_scale == 1.0:
		_slow_checks += 1
		if _slow_checks >= 2 and _sharpness > 0.5:
			_slow_checks = 0
			_sharpness -= 0.17
			_fit_picture()
	else:
		_slow_checks = 0


## Never draw the 3D picture at more than about 1080p: a video call can't show more, and it saves the graphics card.
func _fit_picture() -> void:
	var tall := float(get_viewport().get_window().size.y)
	var simple := Settings.graphics == 1
	get_viewport().scaling_3d_scale = clampf((800.0 if simple else 1080.0) * _sharpness / tall, 0.25, 1.0)
	get_viewport().msaa_3d = Viewport.MSAA_DISABLED if simple else Viewport.MSAA_4X
	island.moon.shadow_enabled = not simple


func _lay_tile(t: BoardTileData) -> void:
	var kind := t.type if Models.exists("tile_" + t.type) else "normal"
	var node := Models.make("tile_" + kind)
	node.position = t.pos
	add_child(node)
	tiles[t.id] = node


func _set_out_tokens() -> void:
	for t in tokens:
		t.queue_free()
	tokens.clear()
	for i in GameManager.teams.size():
		var token := Token.new(i)
		add_child(token)
		tokens.append(token)
	place_all()


## Put every token straight onto its team's tile.
func place_all() -> void:
	for t in tokens:
		t.tile = GameManager.teams[t.team].tile
		t.moving = false
		t.show()
		t.rotation = Vector3.ZERO
		t.loop("idle")
	settle(0.0)


# ---------------------------------------------------------------- places
func top_of(id: int) -> Vector3:
	return graph.tiles[id].pos + Vector3(0, TILE_TOP, 0)


## Shuffle tokens that share a tile so that all of them can be seen.
func settle(secs := 0.25) -> void:
	for id in tiles:
		var here := tokens.filter(func(t: Token) -> bool: return t.tile == id and not t.moving)
		for i in here.size():
			var to := _slot(id, i, here.size())
			var token: Token = here[i]
			if secs <= 0.0:
				token.position = to
				token.scale = Vector3.ONE * SLOT_SIZE[here.size()]
				token.face_front(0.01)
			elif token.position.distance_to(to) > 0.02 or absf(token.scale.x - SLOT_SIZE[here.size()]) > 0.01:
				tween().tween_property(token, "position", to, secs).set_trans(Tween.TRANS_SINE)
				token.resize(SLOT_SIZE[here.size()], secs)


func _slot(id: int, i: int, count: int) -> Vector3:
	var at: Vector2 = SLOTS[count][i]
	return top_of(id) + Vector3(at.x, 0, at.y) * (1.0 if id == graph.start_id or id == graph.finish_id else 0.85)


## Where a token will stand once it joins whoever is already on a tile.
func arrival(id: int, token: Token) -> Vector3:
	var others := tokens.filter(func(t: Token) -> bool: return t != token and t.tile == id and not t.moving).size()
	return _slot(id, others, others + 1)


# ---------------------------------------------------------------- scenes
## Every tween made here belongs to the current scene, so the whole scene can be stopped at once.
func tween() -> Tween:
	_scene = _scene.filter(func(t: Tween) -> bool: return t.is_valid())
	var t := create_tween()
	_scene.append(t)
	return t


func cue() -> Cue:
	return Cue.new(tween())


## A character or prop that only exists for this scene.
func bring(name: String, at: Vector3, tint := Color.WHITE) -> Actor:
	var actor := Actor.new(name, tint)
	add_child(actor)
	actor.global_position = at
	_props.append(actor)
	return actor


func keep(node: Node) -> void:
	_props.append(node)


## Stop whatever is going on and clear up after it.
func end_scene() -> void:
	for t in _scene:
		t.kill()
	_scene.clear()
	for p in _props:
		if is_instance_valid(p):
			p.queue_free()
	_props.clear()
	dice.clear()
	Sfx.stop_loops()


func reset() -> void:
	end_scene()
	rig.shake = 0.0
	life.release_train()
	place_all()


func _on_state(state: GameManager.State) -> void:
	var S := GameManager.State
	var before := _last_state
	_last_state = state
	if before in [S.TITLE, S.SETUP_PLAYERS, S.INTRO] and state not in [S.TITLE, S.SETUP_PLAYERS, S.INTRO]:
		end_scene()
		show_time.skip_intro()
	match state:
		S.INTRO:
			show_time.intro()
		S.GAME_OVER:
			show_time.finale()
		S.SETUP_PLAYERS:
			if before == S.GAME_OVER:
				show_time.title()
		_:
			acts.on_state(state)
			_choose_tune(state)


func _choose_tune(state: GameManager.State) -> void:
	var S := GameManager.State
	match state:
		S.ROUND_QUIZ:
			Sfx.music("humbug" if GameManager.news == "hijack" else ("final" if GameManager.is_final_round() else "quiz"))
		S.NEWS_FLASH:
			Sfx.music("humbug" if GameManager.news in ["hijack", "raid"] else "board")
		S.ROLL_AND_MOVE:
			Sfx.music("board")


# ---------------------------------------------------------------- dice and moving
func _on_move(plans: Array[MatchRules.MovePlan]) -> void:
	end_scene()
	var c := cue()
	var rolling := plans.filter(func(p: MatchRules.MovePlan) -> bool: return not p.dice.is_empty())
	rig.home(1.0)
	if rolling:
		c.say("dice_shake").wait(0.25)
		c.do(func() -> void:
			for k in rolling.size():
				dice.roll(rolling[k].team, rolling[k].dice, k * 0.10))
		c.wait(DiceTray.ROLL_SECS * 0.75).say("dice_roll").wait(DiceTray.ROLL_SECS * 0.25 + 0.75)
	else:
		c.say("aww").wait(0.9)
	var points: Array[Vector3] = []
	var longest := 0.0
	var order := MatchRules.ranking(graph, GameManager.teams)
	order.reverse()
	for p in plans:
		points.append(top_of(tokens[p.team].tile))
		if p.path:
			points.append(top_of(p.path[-1]))
	c.do(func() -> void:
		rig.frame(points, 1.1)
		for i in order.size():
			if plans[order[i]].path:
				travel(order[i], plans[order[i]].path, "shove" if plans[order[i]].backwards else "hop", i * 0.22))
	for i in order.size():
		if plans[order[i]].path:
			longest = maxf(longest, i * 0.22 + travel_secs(plans[order[i]].path.size(), "shove" if plans[order[i]].backwards else "hop"))
	c.wait(longest + 0.45)
	c.do(dice.clear).wait(0.15)
	c.do(GameManager.movement_finished)


## How long `travel` takes, so a scene can wait for it.
func travel_secs(tiles_moved: int, style: String) -> float:
	match style:
		"hop", "carried":
			return tiles_moved * HOP_SECS + 0.1
		"bounce":
			return tiles_moved * 0.42 + 0.1
		"slide":
			return 0.55 + tiles_moved * 0.30
		"shove":
			return 0.45 + tiles_moved * 0.22
		"thrown":
			return 1.5
		"swap":
			return 1.0
	return 1.0


## Move a token along some tiles. It ends in its place on the last one.
func travel(team: int, path: Array[int], style: String, delay := 0.0) -> void:
	var token := tokens[team]
	var secs := travel_secs(path.size(), style)
	var points: Array[Vector3] = [token.position]
	for id in path:
		points.append(top_of(id))
	token.moving = true
	var t := tween()
	if delay > 0.0:
		t.tween_interval(delay)
	t.tween_callback(settle)
	t.tween_callback(func() -> void:
		points[0] = token.position
		points[-1] = arrival(path[-1], token)
		token.resize(1.0))
	match style:
		"hop", "carried", "bounce":
			_hop(t, token, path, points, style, (secs - 0.1) / path.size())
		"swap":
			t.tween_callback(func() -> void:
				Fx.smoke(self, token.global_position + Vector3.UP)
				token.pop_out(0.3))
			t.tween_interval(0.5)
			t.tween_callback(func() -> void:
				token.position = points[-1]
				token.pop_in()
				Fx.smoke(self, token.global_position + Vector3.UP))
			t.tween_interval(0.5)
		"thrown":
			t.tween_callback(token.loop.bind("scared"))
			t.tween_method(func(k: float) -> void:
				# tumble around the middle of the figure, not its feet
				var spin := Basis(Vector3.RIGHT, -k * TAU * 2.0)
				token.rotation = spin.get_euler()
				token.position = points[0].lerp(points[-1], k) + Vector3.UP * (4.0 * THROW_HEIGHT * k * (1.0 - k) + 1.0) - spin * Vector3.UP, 0.0, 1.0, secs)
			t.tween_callback(func() -> void:
				token.rotation = Vector3.ZERO
				Fx.snow_puff(self, token.global_position, 30, 0.9)
				Sfx.play("land", 0.8))
		_:
			_slide(t, token, points, style, secs)
	t.tween_callback(func() -> void:
		token.tile = path[-1]
		token.moving = false
		token.loop("idle")
		token.face_front()
		_bounce_tile(path[-1])
		settle()
		landed.emit(token.team))


func _hop(t: Tween, token: Token, path: Array[int], points: Array[Vector3], style: String, secs: float) -> void:
	var high := 2.6 if style == "bounce" else 1.15
	for i in path.size():
		t.tween_callback(func() -> void:
			token.act("hop", 0.45 / secs)
			var way := points[i + 1] - points[i]
			# turn part of the way towards the next tile, so the face stays in view
			token.turn_to(clampf(atan2(way.x, way.z), -1.25, 1.25), 0.1))
		t.tween_method(func(k: float) -> void:
			token.position = points[i].lerp(points[i + 1], k) + Vector3.UP * high * 4.0 * k * (1.0 - k), 0.0, 1.0, secs)
		t.tween_callback(func() -> void:
			Fx.snow_puff(self, token.global_position, 7, 0.4)
			Sfx.play(_step_sound(path[i]), 0.94 + 0.02 * token.team))


func _slide(t: Tween, token: Token, points: Array[Vector3], style: String, secs: float) -> void:
	t.tween_callback(func() -> void:
		token.loop("dizzy" if style == "slide" else "scared")
		if style == "slide":
			Sfx.play("ice_slide"))
	t.tween_method(func(k: float) -> void:
		var f := k * (points.size() - 1)
		var i := mini(int(f), points.size() - 2)
		token.position = points[i].lerp(points[i + 1], f - i)
		if style == "slide":
			token.rotation.y = k * TAU * 2.0
		elif Engine.get_process_frames() % 4 == 0:
			Fx.snow_puff(self, token.global_position, 5, 0.5), 0.0, 1.0, secs).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


func _step_sound(id: int) -> String:
	if graph.tiles[id].type == "ice":
		return "hop_ice"
	return "hop_wood" if id in BRIDGE else "hop_snow"


## The tile dips and springs back when somebody lands on it.
func _bounce_tile(id: int) -> void:
	var tile := tiles[id]
	var y := graph.tiles[id].pos.y
	var t := create_tween()
	t.tween_property(tile, "position:y", y - 0.12, 0.07)
	t.tween_property(tile, "position:y", y, 0.35).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
