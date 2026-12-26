class_name Acts
extends RefCounted
## One small scene for every event. Each scene is a running order (see cue.gd) that ends by telling
## the game manager it has finished.

const PLUM := Color("#6b3fa0")
const TOFFEE := Color("#8a4b1c")
const READ := 1.9   # long enough to read a one-line result

var s: Stage
var rig: CameraRig


func _init(stage: Stage) -> void:
	s = stage
	rig = stage.rig


## The first half of a scene that has to wait for the host.
func open(b: Beat) -> void:
	s.end_scene()
	GameManager.caption.emit(EventWords.opening(b))
	if b.ask != Beat.Ask.NOTHING:
		call("_ask_" + b.kind, b)


## The scene itself, or its second half once the host has chosen.
func play(b: Beat) -> void:
	if b.ask == Beat.Ask.NOTHING:
		s.end_scene()
	var c := s.cue()
	call("_" + b.kind, b, c)
	c.do(GameManager.beat_finished)


# ---------------------------------------------------------------- shared moves
func _token(team: int) -> Token:
	return s.tokens[team]


func _tell(b: Beat) -> void:
	GameManager.caption.emit(EventWords.result(b))


func _cards() -> void:
	GameManager.teams_changed.emit()


## A spot beside a token, to its right for the viewer and a little nearer.
func _beside(team: int, right := 2.3, nearer := 0.5) -> Vector3:
	var at := _token(team).global_position
	var spot := Vector3(at.x + right, 0, at.z + nearer)
	spot.y = maxf(s.island.height(spot.x, spot.z), at.y - 0.4)
	return spot


## Everything the event changed on the trail, with the camera following along.
func _travel(b: Beat, c: Cue) -> void:
	if b.moves.is_empty():
		return
	var longest := 0.0
	for m in b.moves:
		longest = maxf(longest, s.travel_secs(m.path.size(), m.style))
	c.do(func() -> void:
		if b.moves.size() == 1 and b.moves[0].style != "thrown":
			rig.follow(_token(b.moves[0].team), 16.0)
		else:
			var points: Array[Vector3] = []
			for m in b.moves:
				var from := _token(m.team).global_position
				var to := s.top_of(m.path[-1])
				points.append_array([from, to])
				if m.style == "thrown":
					points.append((from + to) / 2 + Vector3.UP * Stage.THROW_HEIGHT)
			rig.frame(points, 0.8)
		for m in b.moves:
			s.travel(m.team, m.path, m.style))
	c.wait(longest + 0.2)


## A wrapped present drops from the sky, bounces and opens.
func _drop_present(team: int, c: Cue) -> void:
	c.do(func() -> void:
		var at := _beside(team, 1.7, 0.9)
		var gift := s.bring("present", at + Vector3.UP * 9.0, GameManager.color_of(team))
		var t := s.tween()
		t.tween_property(gift, "position", at, 0.55).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		t.tween_callback(func() -> void:
			Fx.snow_puff(s, at, 20)
			Sfx.play("land")
			gift.act("wobble"))
		t.tween_interval(0.55)
		t.tween_callback(func() -> void:
			gift.act("open")
			Sfx.play("present_open")
			Fx.sparkle(s, at + Vector3.UP * 1.2)
			_token(team).act("cheer")
			_cards())
		t.tween_interval(1.0)
		t.tween_callback(gift.pop_out))
	c.wait(1.6)


func _baron(at: Vector3, towards: Vector3) -> Actor:
	var baron := s.bring("humbug", at)
	Fx.smoke(s, at + Vector3.UP * 1.2)
	baron.pop_in()
	baron.face(towards, 0.01, 0.35)
	Sfx.play("humbug_sneak")
	return baron


func _baron_leaves(baron: Actor) -> void:
	Fx.smoke(s, baron.global_position + Vector3.UP * 1.2)
	baron.pop_out()
	Sfx.play("humbug_laugh", 1.06, -5.0)


# ---------------------------------------------------------------- tiles
func _present(b: Beat, c: Cue) -> void:
	c.do(rig.close_up.bind(_token(b.team).global_position, 12.0, 0.8)).wait(0.45)
	_drop_present(b.team, c)
	c.do(_tell.bind(b)).wait(READ - 0.2)


func _humbug(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	var stand := _beside(b.team)
	var baron: Array[Actor] = []
	c.do(rig.close_up.bind(token.global_position + Vector3(0.9, 0.3, 0), 12.5, 0.9)).wait(0.5)
	c.do(func() -> void:
		baron.append(_baron(stand, token.global_position))
		token.loop("scared")
		token.face(stand, 0.25, 0.4))
	c.wait(0.5).do(func() -> void:
		baron[0].face(rig.global_position)
		baron[0].act("laugh")
		Sfx.play("humbug_laugh")
		var names: Array = EventWords.PRANKS.keys()
		if b.card != "steal":
			names.erase("steal")
		GameManager.reel.emit(PackedStringArray(names.map(func(k: String) -> String: return EventWords.PRANKS[k])), names.find(b.card), 1.6))
	c.wait(2.3)
	match b.card:
		"steal":
			c.do(func() -> void:
				baron[0].face(token.global_position, 0.25, 0.35)
				baron[0].act("snatch"))
			c.wait(0.45).do(func() -> void:
				Sfx.play("humbug_snatch")
				var gift := Models.make("present", GameManager.color_of(b.team))
				_hand_over(baron[0], gift, 0.7)
				token.loop("idle")
				token.act("sad")
				_cards()
				_tell(b))
			c.wait(0.6).do(func() -> void:
				baron[0].loop("sneak")
				baron[0].turn_to(1.4)
				s.tween().tween_property(baron[0], "position", stand + Vector3(3.2, 0, 0.4), 1.2))
			c.wait(1.2).do(func() -> void: _baron_leaves(baron[0])).wait(0.6)
		"shove":
			c.do(func() -> void:
				baron[0].face(token.global_position, 0.25, 0.35)
				baron[0].act("push"))
			c.wait(0.5).say("land", 0.7).do(_tell.bind(b))
			_travel(b, c)
			c.do(func() -> void:
				token.act("dizzy")
				_baron_leaves(baron[0])
				_cards())
			c.wait(1.3)
		"swap":
			c.do(func() -> void:
				baron[0].act("throw")
				Sfx.play("sparkle", 0.7)
				Fx.sparkle(s, token.global_position + Vector3.UP * 1.4, Color("#c79bff"), 50))
			c.wait(0.7).do(_tell.bind(b))
			_travel(b, c)
			c.do(func() -> void:
				_baron_leaves(baron[0])
				_cards()).wait(1.3)
		"toffee":
			c.do(func() -> void:
				baron[0].face(token.global_position, 0.25, 0.35)
				baron[0].act("throw"))
			c.wait(0.7).do(func() -> void:
				_puddle(token.global_position)
				Fx.burst(s, token.global_position + Vector3.UP, TOFFEE, 30, 4.0, 0.5, 0.8)
				Sfx.play("snowball_hit", 0.7)
				token.act("sad")
				token.flash(TOFFEE, 1.4)
				_cards()
				_tell(b))
			c.wait(READ).do(func() -> void: _baron_leaves(baron[0])).wait(0.5)
		"soft":
			c.do(func() -> void:
				baron[0].act("soft")
				Sfx.play("soft_centre")
				Fx.sparkle(s, stand + Vector3.UP * 1.6, Color("#ff9ecb"), 40)
				token.loop("idle")
				_tell(b))
			c.wait(1.5)
			_drop_present(b.team, c)
			c.do(func() -> void:
				if b.moves:
					s.tween().tween_property(baron[0], "position", s.top_of(b.moves[0].path[-1]) + Vector3(2.0, 0, 0.5), s.travel_secs(b.moves[0].path.size(), "carried"))
					baron[0].loop("dance"))
			_travel(b, c)
			c.do(func() -> void: token.act("cheer")).wait(0.9)
			c.do(func() -> void: _baron_leaves(baron[0])).wait(0.4)


## Put something in a character's hands. Both the Baron and the yeti have a "hold" point between their palms.
func _hand_over(who: Actor, thing: Node3D, size: float) -> void:
	var hold: Node3D = who.model.find_child("hold", true, false)
	(hold if hold else who).add_child(thing)
	thing.scale = Vector3.ONE * size
	thing.position = Vector3(0, -0.4 * size, 0) if hold else Vector3(0, 1.0, 1.1)


## Keep a token in somebody's hands for a while.
func _carry(token: Token, who: Actor, secs: float) -> void:
	var hold: Node3D = who.model.find_child("hold", true, false)
	var from := token.global_position
	s.tween().tween_method(func(k: float) -> void:
		var to := (hold if hold else who).global_position - Vector3(0, 0.7, 0)
		token.global_position = from.lerp(to, minf(k * 5.0, 1.0)), 0.0, 1.0, secs)


## A sticky patch that stays under a token until the scene ends.
func _puddle(at: Vector3) -> void:
	var blob := MeshInstance3D.new()
	var shape := SphereMesh.new()
	shape.radius = 1.15
	shape.height = 0.34
	var m := StandardMaterial3D.new()
	m.albedo_color = TOFFEE
	m.emission_enabled = true
	m.emission = TOFFEE * 0.35
	m.roughness = 0.15
	if Island.in_browser_style:
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED # there is no moon to light it
	shape.material = m
	blob.mesh = shape
	s.add_child(blob)
	s.keep(blob)
	blob.global_position = at + Vector3(0, 0.03, 0)
	blob.scale = Vector3(0.1, 1, 0.1)
	s.tween().tween_property(blob, "scale", Vector3.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


var _ball: Actor


func _ask_snowball(b: Beat) -> void:
	var token := _token(b.team)
	rig.close_up(token.global_position, 13.0, 0.9)
	token.act("cheer")
	_ball = s.bring("snowball", _beside(b.team, 2.1, 0.4))
	_ball.pop_in(1.5, 0.9)
	Sfx.play("rumble", 1.3, -6.0)


func _snowball(b: Beat, c: Cue) -> void:
	var target := _token(b.choice)
	var from := _ball.global_position
	var to := target.global_position + Vector3.UP * 0.8
	c.do(func() -> void:
		target.loop("scared")
		Sfx.play("snowball_throw")
		rig.frame([from, to, from.lerp(to, 0.5) + Vector3.UP * 4.0] as Array[Vector3], 0.7)
		var high := clampf(from.distance_to(to) * 0.3, 3.0, 9.0)
		s.tween().tween_method(func(k: float) -> void:
			_ball.global_position = from.lerp(to, k) + Vector3.UP * high * 4.0 * k * (1.0 - k)
			_ball.rotation.x = k * 12.0, 0.0, 1.0, 1.15))
	c.wait(1.15).do(func() -> void:
		_ball.hide()
		Fx.burst(s, to, Color(0.9, 0.95, 1.0), 70, 8.0, 0.8, 1.0)
		Sfx.play("snowball_hit")
		rig.shake = 0.7
		if b.presents.get(b.choice, 0) < 0:
			Sfx.play("present_lost")
		_cards()
		_tell(b))
	_travel(b, c)
	c.do(func() -> void:
		target.loop("idle")
		target.act("dizzy" if b.moves else "cheer")).wait(READ - 0.4)


var _santa_actor: Actor


func _ask_santa(b: Beat) -> void:
	var token := _token(b.team)
	rig.close_up(token.global_position + Vector3(0.9, 0.3, 0), 12.5, 0.9)
	_santa_actor = s.bring("santa", _beside(b.team, 2.4, 0.3))
	_santa_actor.pop_in()
	_santa_actor.face(token.global_position, 0.01, 0.5)
	Fx.sparkle(s, _santa_actor.global_position + Vector3.UP * 1.5)
	Sfx.play("santa_hoho")
	_santa_actor.act("laugh")


func _santa(b: Beat, c: Cue) -> void:
	c.do(func() -> void: _santa_actor.act("give")).wait(0.7)
	_drop_present(b.team, c)
	c.do(rig.close_up.bind(_token(b.choice).global_position, 12.0, 0.9)).wait(0.7)
	_drop_present(b.choice, c)
	c.do(_tell.bind(b)).wait(READ - 0.4)


func _train(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	var secs := s.life.summon_train()
	c.do(func() -> void:
		rig.close_up(s.life.platform() + Vector3(-1.5, 0.5, 0), 19.0, 1.1)
		token.moving = true
		Sfx.play("train_whistle")
		Sfx.start_loop("train_chug")).wait(secs)
	c.do(func() -> void:
		token.act("hop", 0.8)
		var seat := s.life.seat()
		var from := token.global_position
		var t := s.tween()
		t.tween_method(func(k: float) -> void:
			token.global_position = from.lerp(seat.global_position, k) + Vector3.UP * 7.0 * k * (1.0 - k), 0.0, 1.0, 0.6)
		t.tween_callback(s.life.board.bind(token)))
	c.wait(0.8).say("train_whistle", 1.05).do(func() -> void:
		rig.follow(token, 21.0, 0.5)
		s.life.express())
	c.wait(WorldLife.EXPRESS_SECS).do(func() -> void:
		var path := b.moves[0].path if b.moves else [token.tile] as Array[int]
		s.life.alight(token)
		token.moving = false
		_tell(b)
		s.travel(b.team, [path[-1]] as Array[int], "bounce")
		_cards())
	c.wait(0.8).do(func() -> void:
		token.act("cheer")
		Sfx.stop_loop("train_chug", 1.5)
		s.life.release_train()).wait(READ - 0.4)


func _toboggan(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	var path := s.life.chute()
	var sled: Array[Actor] = []
	var ride: Array[Tween] = []
	c.do(rig.close_up.bind(token.global_position, 13.0, 0.8)).wait(0.5)
	c.do(func() -> void:
		token.moving = true
		sled.append(s.bring("toboggan", path.sample_baked(0.0), GameManager.color_of(b.team)))
		sled[0].pop_in()
		sled[0].face(path.sample_baked(1.5), 0.01)
		Sfx.play("sparkle")).wait(0.35)
	c.do(func() -> void:
		var from := token.global_position
		s.tween().tween_method(func(k: float) -> void:
			token.global_position = from.lerp(sled[0].global_position + Vector3.UP * 0.35, k) + Vector3.UP * 6.0 * k * (1.0 - k), 0.0, 1.0, 0.45)).wait(0.6)
	c.do(func() -> void:
		Sfx.play("toboggan")
		token.loop("scared")
		rig.follow(sled[0], 14.0)
		var length := path.get_baked_length()
		ride.append(s.tween())
		ride[0].tween_method(func(k: float) -> void:
			var at := path.sample_baked(k * length)
			var ahead := path.sample_baked(minf(k * length + 0.6, length + 0.01))
			sled[0].global_position = at
			if ahead.distance_to(at) > 0.05:
				sled[0].look_at(at + (ahead - at).normalized() * 2.0, Vector3.UP, true)
			token.global_transform = Transform3D(sled[0].global_basis.orthonormalized(), at + sled[0].global_basis.y * 0.35)
			if Engine.get_process_frames() % 3 == 0:
				Fx.snow_puff(s, at, 5, 0.6), 0.0, 1.0, 1.7).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN))
	c.wait(1.7).do(func() -> void:
		ride[0].kill() # or its last step tilts the token again
		Fx.snow_puff(s, sled[0].global_position, 40, 1.1)
		Sfx.play("land")
		rig.shake = 0.5
		token.rotation = Vector3.ZERO
		token.loop("idle")
		sled[0].pop_out(0.6)
		if b.moves:
			s.travel(b.team, [b.moves[0].path[-1]] as Array[int], "bounce"))
	c.wait(0.75).do(rig.close_up.bind(s.top_of(b.moves[0].path[-1] if b.moves else token.tile), 12.0, 0.6))
	_drop_present(b.team, c)
	c.do(_tell.bind(b)).wait(READ - 0.4)


func _yeti(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	var stand := _beside(b.team, 2.9, -0.5)
	var yeti: Array[Actor] = []
	c.do(func() -> void:
		rig.close_up(token.global_position + Vector3(1.0, 0.8, 0), 15.0, 0.9)
		Sfx.play("yeti_step")
		rig.shake = 0.5).wait(0.7)
	c.do(func() -> void:
		yeti.append(s.bring("yeti", stand + Vector3(4.0, 0, -0.5)))
		yeti[0].pop_in()
		yeti[0].face(token.global_position, 0.01, 0.5)
		yeti[0].loop("stomp")
		token.loop("scared")
		token.face(stand, 0.25, 0.4)
		Fx.snow_puff(s, yeti[0].global_position, 30, 1.0)
		s.tween().tween_property(yeti[0], "position", stand, 1.0))
	for i in 2:
		c.say("yeti_step").do(func() -> void: rig.shake = 0.45).wait(0.5)
	c.do(func() -> void:
		yeti[0].loop("idle")
		yeti[0].act("roar")
		Sfx.play("yeti_roar")).wait(0.5).do(func() -> void: rig.shake = 1.0).wait(1.4)
	if b.card == "bribe":
		c.do(func() -> void:
			yeti[0].act("happy")
			Sfx.play("present_open")
			Fx.sparkle(s, stand + Vector3.UP * 2.4)
			token.loop("idle")
			token.act("cheer")
			_cards()).wait(1.4)
	c.do(func() -> void:
		yeti[0].act("throw")
		token.moving = true
		var hold := s.tween()
		hold.tween_interval(0.38)
		hold.tween_callback(func() -> void: _carry(token, yeti[0], 0.5))).wait(0.9)
	c.say("yeti_throw").do(_tell.bind(b))
	_travel(b, c)
	c.do(func() -> void:
		token.moving = false
		token.act("dizzy" if b.card == "grump" else "cheer")
		s.settle()
		yeti[0].pop_out()
		_cards()).wait(1.4)


func _wheel(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	var stand := _beside(b.team, 2.9, -0.8)
	var secs := 3.4
	c.do(rig.close_up.bind(token.global_position + Vector3(1.9, 1.1, 0), 13.5, 0.9)).wait(0.3)
	c.do(func() -> void:
		var wheel := s.bring("wheel", stand)
		wheel.pop_in()
		Models.set_look(wheel, &"studio", 0.75)
		wheel.face(CameraRig.HOME_EYE, 0.01)
		_label_wheel(wheel)
		token.face(stand)
		Fx.sparkle(s, stand + Vector3.UP * 2)
		Sfx.play("sparkle")
		var disc: Node3D = wheel.model.find_child("wheel", true, false)
		# wedge 0 starts at the top, and the wheel must stop with the drawn wedge there
		var stop := TAU * 5.0 + b.wedge * TAU / 8.0
		var last := [0]
		var t := s.tween()
		t.tween_interval(0.7)
		t.tween_method(func(k: float) -> void:
			var turn := stop * k
			disc.rotation.z = turn
			var tick := int(turn / (TAU / 8.0) + 0.5)
			if tick != last[0]:
				last[0] = tick
				Sfx.play("wheel_tick", randf_range(0.97, 1.03)), 0.0, 1.0, secs).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT))
	c.wait(0.7 + secs + 0.25).do(func() -> void:
		_tell(b)
		_cards()
		var bad := b.card == "back2"
		Sfx.play("aww" if bad else "wheel_win")
		token.act("sad" if bad else "cheer")
		if not bad:
			Fx.confetti(s, stand + Vector3.UP * 3.0, 60)).wait(1.2)
	_travel(b, c)
	c.wait(0.8)


func _label_wheel(wheel: Actor) -> void:
	var disc: Node3D = wheel.model.find_child("wheel", true, false)
	for i in Events.WEDGES.size():
		var l := Label3D.new()
		l.text = EventWords.WEDGES[Events.WEDGES[i]].replace(" ", "\n")
		l.font = UiKit.DISPLAY
		l.font_size = 96 if l.text.length() < 4 else 52
		l.outline_size = 22
		l.outline_modulate = UiKit.NIGHT
		l.pixel_size = 0.0042
		l.line_spacing = -14
		l.double_sided = false
		var a := -TAU * i / 8.0
		l.position = Vector3(sin(-a), cos(a), 0) * 0.98 + Vector3(0, 0, 0.16)
		l.rotation.z = a
		disc.add_child(l)


func _ask_camera(b: Beat) -> void:
	var token := _token(b.team)
	rig.close_up(token.global_position + Vector3(0.7, 0.2, 0), 12.0, 0.9)
	var cam := s.bring("camera", _beside(b.team, 2.4, 1.2))
	cam.pop_in()
	cam.face(token.global_position, 0.01)
	cam.name = "SceneCamera"
	Sfx.play("drumroll")
	token.face(cam.global_position)


func _camera(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	c.do(func() -> void:
		Sfx.play("reveal")
		for p in s.find_children("SceneCamera", "", false, false):
			(p as Actor).act("flash")).wait(0.35)
	c.do(func() -> void:
		token.flash(Color.WHITE, 0.5)
		token.act("cheer" if b.choice == 1 else "sad")
		Sfx.play("cheer_big" if b.choice == 1 else "aww")
		if b.choice == 1:
			Fx.confetti(s, token.global_position + Vector3.UP * 2.0)
		_tell(b)).wait(1.3)
	_travel(b, c)
	c.wait(0.6)


func _cracker(b: Beat, c: Cue) -> void:
	var one := _token(b.team)
	var two := _token(b.other)
	var middle := s.top_of(one.tile)
	c.do(func() -> void:
		rig.close_up(middle + Vector3(0, 0.3, 0), 12.0, 0.9)
		one.moving = true
		two.moving = true
		Fx.smoke(s, two.global_position + Vector3.UP, Color(0.8, 0.88, 1.0, 0.9))
		two.pop_out(0.25)).wait(0.5)
	c.do(func() -> void:
		two.position = middle + Vector3(2.6, 0.1, 0.5)
		two.pop_in()
		two.turn_to(-0.7)
		one.turn_to(0.7)
		s.tween().tween_property(one, "position", middle + Vector3(-2.6, 0.1, 0.5), 0.35)
		var cracker := s.bring("cracker", middle + Vector3(0, 0.9, 0.6))
		cracker.name = "SceneCracker"
		cracker.pop_in()).wait(0.8)
	c.do(func() -> void:
		GameManager.caption.emit(b.words["ask"])
		Sfx.play("drumroll", 1.0, -4.0)).wait(2.6)
	c.do(func() -> void:
		for p in s.find_children("SceneCracker", "", false, false):
			(p as Actor).act("pull")).wait(0.8)
	c.do(func() -> void:
		Sfx.play("cracker_snap")
		rig.shake = 0.8
		Fx.confetti(s, middle + Vector3.UP * 1.4, 120)
		Fx.sparkle(s, middle + Vector3.UP * 1.2)
		GameManager.caption.emit(b.words["answer"])).wait(0.5)
	c.do(func() -> void:
		Sfx.play("cheer_small")
		(one if b.card == "win" else two).act("cheer")
		(two if b.card == "win" else one).act("sad")).wait(2.3)
	c.do(func() -> void:
		_tell(b)
		two.pop_out(0.25)
		s.tween().tween_property(one, "position", s.arrival(one.tile, one), 0.4)).wait(0.45)
	c.do(func() -> void:
		one.moving = false
		two.moving = false
		two.position = s.arrival(two.tile, two)
		two.pop_in()
		s.settle()).wait(0.5)
	_travel(b, c)
	c.wait(0.7)


func _cocoa(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	c.do(rig.close_up.bind(token.global_position + Vector3(0.7, 0.2, 0), 12.0, 0.8)).wait(0.4)
	c.do(func() -> void:
		var at := _beside(b.team, 2.0, 0.6)
		var mug := s.bring("mug", at + Vector3.UP * 8.0)
		var t := s.tween()
		t.tween_property(mug, "position", at, 0.5).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
		t.tween_callback(func() -> void:
			var steam := Fx.plume(1.3, 12, 1.6)
			mug.add_child(steam)
			steam.position = Vector3(0, 1.4, 0)
			Sfx.play("cocoa"))).wait(0.9)
	c.do(func() -> void:
		token.act("cheer")
		token.flash(Color("#ff9a3d"), 1.6)
		_cards()
		_tell(b)).wait(READ + 0.3)


func _ice(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	c.do(func() -> void:
		rig.close_up(token.global_position, 13.0, 0.8)
		Sfx.play("ice_crack")
		token.loop("scared")).wait(1.1)
	if b.card == "crack":
		c.do(func() -> void:
			Fx.burst(s, token.global_position, Color(0.65, 0.9, 1.0), 50, 6.0, 0.5, 0.9)
			Sfx.play("ice_crack", 0.8)
			rig.shake = 0.6)
	c.do(_tell.bind(b))
	_travel(b, c)
	c.do(func() -> void:
		token.loop("idle")
		token.act("cheer" if b.card == "glide" else "dizzy")
		_cards()).wait(READ - 0.4)


## Santa's sleigh swoops in, picks the team up and flies it along.
func _sleigh(b: Beat, c: Cue) -> void:
	var token := _token(b.team)
	var from := token.global_position
	var to := s.top_of(b.moves[0].path[-1]) if b.moves else from
	var sleigh: Array[Actor] = []
	c.do(func() -> void:
		rig.close_up(from + Vector3.UP, 19.0, 0.9)
		sleigh.append(s.bring("sleigh_team", from + Vector3(-26, 13, -6)))
		sleigh[0].loop("fly")
		sleigh[0].scale = Vector3.ONE * 0.8
		Sfx.play("sleigh_by")
		Sfx.start_loop("sleigh_bells")
		_cards()
		_fly(sleigh[0], [from + Vector3(-26, 13, -6), from + Vector3(-12, 4.5, 1.5), from + Vector3(-1.5, 1.6, 1.8)], 1.7))
	c.wait(1.75).do(func() -> void:
		Sfx.play("santa_hoho")
		token.moving = true
		token.act("hop")
		s.tween().tween_property(token, "global_position", from + Vector3(-2.0, 2.9, 1.8), 0.4)).wait(0.45)
	c.do(func() -> void:
		rig.follow(sleigh[0], 21.0)
		Sfx.play("hooves")
		token.loop("cheer")
		_ride(token, sleigh[0], 2.6)
		var high := maxf(from.y, to.y) + 7.0
		_fly(sleigh[0], [from + Vector3(-1.5, 1.6, 1.8), Vector3(lerpf(from.x, to.x, 0.2) + 5.0, high, from.z + 2.0),
			Vector3(lerpf(from.x, to.x, 0.8) + 3.0, high, to.z + 2.5), to + Vector3(-0.5, 1.8, 1.6)], 2.6))
	c.wait(2.6).do(func() -> void:
		_tell(b)
		token.loop("idle")
		if b.moves:
			s.travel(b.team, [b.moves[0].path[-1]] as Array[int], "bounce")
		else:
			token.moving = false
			s.settle()
		var last := sleigh[0].global_position
		_fly(sleigh[0], [last, last + Vector3(9, 5, -1), last + Vector3(30, 17, -12)], 2.2)
		rig.close_up(to, 16.0, 0.9)
		Sfx.stop_loop("sleigh_bells", 2.0))
	c.wait(0.6).do(func() -> void:
		token.act("cheer")
		Fx.sparkle(s, to + Vector3.UP * 1.5)
		_cards()).wait(1.6)


## Fly along a smooth curve, nose first.
func _fly(who: Actor, points: Array, secs: float) -> void:
	var curve := Curve3D.new()
	for i in points.size():
		var before: Vector3 = points[maxi(i - 1, 0)]
		var after: Vector3 = points[mini(i + 1, points.size() - 1)]
		curve.add_point(points[i], (before - after) / 6.0, (after - before) / 6.0)
	var length := curve.get_baked_length()
	s.tween().tween_method(func(k: float) -> void:
		var at := curve.sample_baked(k * length, true)
		var way := curve.sample_baked(minf(k * length + 0.8, length), true) - curve.sample_baked(maxf(k * length - 0.8, 0.0), true)
		who.global_position = at
		if way.length() > 0.05:
			who.global_basis = Basis.looking_at(way * Vector3(1, 0.75, 1), Vector3.UP, true).scaled(who.scale), 0.0, 1.0, secs).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)


## Keep a token in the sleigh's back seat.
func _ride(token: Token, sleigh: Actor, secs: float) -> void:
	s.tween().tween_method(func(_k: float) -> void:
		token.global_position = sleigh.to_global(SEAT)
		token.rotation.y = sleigh.rotation.y, 0.0, 1.0, secs)


## Where a passenger sits, in the sleigh model's own space.
const SEAT := Vector3(0, 0.72, -0.27)


# ---------------------------------------------------------------- news
func _shake(b: Beat, c: Cue) -> void:
	c.do(rig.home.bind(0.9)).wait(1.0)
	c.do(func() -> void:
		Sfx.play("rumble")
		rig.shake = 3.0
		s.life.snow_storm(2.6)
		for t in s.tokens:
			t.loop("scared")).wait(1.5)
	c.do(func() -> void:
		for m in b.moves:
			s.travel(m.team, m.path, m.style)).wait(1.3)
	c.do(func() -> void:
		for t in s.tokens:
			t.loop("idle")
			t.act("dizzy")
		_tell(b)
		_cards()).wait(READ + 0.4)


func _flypast(b: Beat, c: Cue) -> void:
	var token := _token(b.other)
	var at := token.global_position
	c.do(func() -> void:
		rig.close_up(at + Vector3.UP * 1.5, 20.0, 1.1)
		Sfx.play("sleigh_by")
		Sfx.start_loop("sleigh_bells")
		var sleigh := s.bring("sleigh_team", at + Vector3(-28, 14, -5))
		sleigh.loop("fly")
		sleigh.scale = Vector3.ONE * 0.8
		_fly(sleigh, [at + Vector3(-28, 14, -5), at + Vector3(-7, 6.5, 0), at + Vector3(6, 7, 0), at + Vector3(32, 16, -10)], 4.2)).wait(1.7)
	c.say("santa_hoho").do(func() -> void: token.act("look")).wait(0.3)
	_drop_present(b.other, c)
	c.do(func() -> void:
		_tell(b)
		Sfx.stop_loop("sleigh_bells", 1.5))
	_travel(b, c)
	c.do(_cards).wait(READ - 0.5)


func _raid(b: Beat, c: Cue) -> void:
	var token := _token(b.other)
	var stand := _beside(b.other)
	var baron: Array[Actor] = []
	c.do(rig.close_up.bind(token.global_position + Vector3(0.9, 0.3, 0), 12.5, 1.0)).wait(0.7)
	c.do(func() -> void:
		baron.append(_baron(stand, token.global_position))
		token.loop("scared")
		token.face(stand)).wait(0.6)
	c.do(func() -> void:
		baron[0].face(rig.global_position)
		baron[0].act("laugh")
		Sfx.play("humbug_laugh")).wait(1.8)
	c.do(func() -> void:
		baron[0].face(token.global_position, 0.25, 0.35)
		baron[0].act("snatch" if b.card == "loot" else "push")).wait(0.5)
	c.do(func() -> void:
		Sfx.play("humbug_snatch")
		_tell(b)
		_cards()
		if b.card == "loot":
			var sack := Models.make("swag_sack")
			_hand_over(baron[0], sack, 0.6))
	_travel(b, c)
	c.do(func() -> void:
		token.loop("idle")
		token.act("sad")).wait(1.2)
	c.do(func() -> void: _baron_leaves(baron[0])).wait(0.7)


func _ask_scavenger(_b: Beat) -> void:
	rig.home(1.0)
	Sfx.play("news_sting")
	for t in s.tokens:
		t.act("look")


func _scavenger(b: Beat, c: Cue) -> void:
	if b.choice < 0:
		c.say("sad_trombone").do(_tell.bind(b)).wait(READ + 0.4)
		return
	c.do(rig.close_up.bind(_token(b.choice).global_position, 12.5, 0.9)).say("cheer_big").wait(0.6)
	_drop_present(b.choice, c)
	c.do(_tell.bind(b))
	_travel(b, c)
	c.wait(READ - 0.6)


# ---------------------------------------------------------------- the rest of the match
func on_state(state: GameManager.State) -> void:
	var S := GameManager.State
	match state:
		S.NEWS_FLASH:
			s.end_scene()
			_news(GameManager.news)
		S.ROUND_QUIZ:
			s.end_scene()
			rig.home(2.0)
		S.REVEAL_ANSWER:
			for i in s.tokens.size():
				s.tokens[i].act("cheer" if GameManager.teams[i].pick == GameManager.question.correct_index else "sad")
			if GameManager.news == "power_cut" and GameManager.right_answers() >= Events.lights_needed(GameManager.teams.size()):
				Sfx.play("lights_on")
				s.island.light_up(s.life.great_tree(), 2.5)
		S.NEXT_TURN:
			s.end_scene()
			_after_the_storm()
			var best := MatchRules.ranking(s.graph, GameManager.teams)[0]
			rig.close_up(_token(best).global_position, 24.0, 1.4)


## News that changes the whole round sets the scene here. The rest is acted out as an event.
func _news(news: String) -> void:
	Sfx.play("news_sting")
	match news:
		"aurora":
			rig.fly(Vector3(0, 13, 34), Vector3(0, 19.5, -20), 2.2, 52.0)
			s.life.set_aurora(2.6)
			Sfx.play("choir")
		"blizzard":
			rig.home(1.2)
			s.life.set_blizzard(true)
			Sfx.start_loop("wind_blizzard")
		"power_cut":
			rig.home(1.0)
			s.island.black_out(s.life.great_tree())
			Sfx.play("rumble", 0.8)
			Sfx.play("gasp")
		"hijack":
			var lair := s.life.lair()
			rig.fly(lair + Vector3(6, 3.2, 13), lair + Vector3(0.4, 1.7, 0), 1.6)
			var baron := s.bring("humbug", lair)
			baron.pop_in(1.25)
			baron.turn_to(0.4, 0.01)
			baron.act("laugh")
			baron.rest = "dance"
			Fx.smoke(s, lair + Vector3.UP * 1.5)
			Sfx.play("humbug_laugh")


func _after_the_storm() -> void:
	match GameManager.news:
		"aurora":
			s.life.set_aurora(1.0)
		"blizzard":
			s.life.set_blizzard(false)
			Sfx.stop_loop("wind_blizzard")
		"power_cut":
			s.island.light_up(s.life.great_tree(), 2.5)
