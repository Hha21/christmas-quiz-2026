class_name Show
extends Node3D
## The snow globe on the title screen, the dive into it, and the party at the end.

const CENTRE := Vector3(0, 11, -1)
const RADIUS := 33.6
const FOG := 0.0036
const TILT := 0.31
## Where the other teams stand at the party, beside the finish.
const PARTY: Array[Vector3] = [Vector3(-2.7, 0, -0.1), Vector3(2.9, 0, 0.5), Vector3(4.4, 0, 0.2), Vector3(-4.1, 0, -1.1)]

var stage: Stage
var rig: CameraRig
var _globe := Node3D.new()
var _clock := 0.0
var _on_title := false


func _ready() -> void:
	rig = stage.rig
	var dome := MeshInstance3D.new()
	var ball := SphereMesh.new()
	ball.radius = RADIUS
	ball.height = RADIUS * 2.0
	ball.radial_segments = 96
	ball.rings = 48
	var glass := ShaderMaterial.new()
	glass.shader = load("res://assets/shaders/glass.gdshader")
	ball.material = glass
	dome.mesh = ball
	dome.position = CENTRE
	dome.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_globe.add_child(dome)
	if Models.exists("globe_base"):
		var base := Models.make("globe_base")
		base.position = Vector3(0, 0, CENTRE.z)
		Models.set_look(base, &"studio", 0.8)
		_globe.add_child(base)
	add_child(_globe)
	_globe.hide()


func _process(delta: float) -> void:
	if not _on_title:
		return
	_clock += delta
	var a := sin(_clock * 0.10) * 0.30
	var out := Vector3(sin(a) * cos(TILT), sin(TILT), cos(a) * cos(TILT))
	# the globe sits to the right of the title
	var aim := Vector3(-28, -4.2, 0).rotated(Vector3.UP, a) + CENTRE
	rig.fly(aim + out * 119.0, aim, 0.0)


func _outside(yes: bool) -> void:
	_on_title = yes
	_globe.visible = yes
	stage.island.sky.set_shader_parameter("room", 1.0 if yes else 0.0)
	stage.island.environment.fog_density = 0.0004 if yes else FOG
	# from outside the glass the flakes are far away, so make them bigger
	(stage.island.get_node("Snowfall") as GPUParticles3D).draw_pass_1.set("size", Vector2.ONE * (0.34 if yes else 0.13))


func title() -> void:
	stage.end_scene()
	stage.place_all()
	stage.life.crowd_rests()
	stage.island.light_up(Vector3.ZERO, 0.01)
	_outside(true)
	Sfx.music("title")


## Through the glass, then three, two, one, and the lights come on all over the island.
func intro() -> void:
	stage.end_scene()
	_on_title = false
	var tree := stage.life.great_tree()
	var c := stage.cue()
	Sfx.music("")
	c.do(func() -> void:
		for t in stage.tokens:
			t.hide()
		rig.fly(tree + Vector3(3.5, 3.0, 24.0), tree + Vector3(0.5, 1.0, 0), 2.8, CameraRig.HOME_FOV, Tween.TRANS_CUBIC)
		Sfx.play("wind_light"))
	c.wait(1.32).do(func() -> void:
		_outside(false)
		stage.island.lamps_off()
		Fx.burst(stage, rig.global_position - rig.global_basis.z * 6.0, Color(0.95, 0.98, 1.0, 0.95), 160, 9.0, 1.1, 1.1, -2.0))
	c.wait(1.7)
	for word: String in ["3", "2", "1"]:
		c.do(GameManager.shout.emit.bind(word)).say("count_tick").wait(0.85)
	c.do(func() -> void:
		GameManager.shout.emit("Lights on!")
		Sfx.play("lights_on")
		Sfx.play("cheer_big")
		Sfx.music("board")
		stage.island.light_up(tree, 5.0)
		stage.life.everyone_cheers()
		Fx.sparkle(stage, tree + Vector3.UP * 4.5, Color("#ffe9a0"), 90))
	c.wait(1.0).do(func() -> void:
		GameManager.shout.emit("")
		rig.home(3.6)
		fireworks(6, 0.5, AABB(Vector3(-20, 12.5, -24), Vector3(40, 3.5, 2)))).wait(3.5)
	c.do(rig.close_up.bind(stage.top_of(stage.graph.start_id), 15.0, 1.3)).wait(1.0)
	for i in stage.tokens.size():
		c.do(func() -> void:
			var token := stage.tokens[i]
			var at := token.position
			token.pop_in(token.scale.x)
			token.position = at + Vector3.UP * 5.0
			var fall := stage.tween()
			fall.tween_property(token, "position", at, 0.32).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
			fall.tween_callback(func() -> void:
				Fx.snow_puff(stage, at, 12)
				Sfx.play("land", 0.9 + i * 0.07)
				token.act("cheer")))
		c.wait(0.42)
	c.wait(1.3).do(GameManager.intro_finished)


## If the host skips the opening, everything it would have set up must still be true.
func skip_intro() -> void:
	_outside(false)
	GameManager.shout.emit("")
	stage.island.light_up(Vector3.ZERO, 0.01)
	stage.place_all()
	Sfx.music("board")


## Rockets over the mountains, one after another. They burst inside `where`, which has to be in the picture.
func fireworks(count: int, gap: float, where: AABB) -> void:
	var t := stage.tween()
	for i in count:
		t.tween_callback(_rocket.bind(i, where))
		t.tween_interval(gap * randf_range(0.6, 1.4))


func _rocket(i: int, where: AABB) -> void:
	var colour: Color = Fx.FESTIVE[(i * 5 + 1) % Fx.FESTIVE.size()]
	var to := where.position + where.size * Vector3(randf(), randf(), randf())
	var from := Vector3(to.x * 1.05, where.position.y - 8.0, to.z)
	var spark := Fx.plume(0.5, 26, 0.5)
	spark.color = colour
	spark.local_coords = false
	stage.add_child(spark)
	stage.keep(spark)
	spark.global_position = from
	Sfx.play("firework_launch", randf_range(0.95, 1.05), -6.0)
	var t := stage.tween()
	t.tween_property(spark, "global_position", to, 0.7).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	t.tween_callback(func() -> void:
		spark.emitting = false
		Fx.firework(stage, to, colour)
		Fx.firework(stage, to, Color.WHITE, 40, 6.0)
		Sfx.play("firework_burst", randf_range(0.9, 1.1), -3.0)
		_flash(to, colour))


## Each burst lights up the snow for a moment.
func _flash(at: Vector3, colour: Color) -> void:
	var lamp := OmniLight3D.new()
	lamp.light_color = colour
	lamp.omni_range = 46.0
	lamp.omni_attenuation = 0.8
	stage.add_child(lamp)
	stage.keep(lamp)
	lamp.global_position = at + Vector3(0, 0, 10)
	var t := stage.tween()
	t.tween_property(lamp, "light_energy", 0.0, 0.9).from(3.2)
	t.tween_callback(lamp.queue_free)


## The winners dance in front of the workshop. Even the Baron joins in.
## The table of results covers the right of the screen, so everybody stands to the left of the shot.
func finale() -> void:
	stage.end_scene()
	var won := MatchRules.winners(stage.graph, GameManager.teams)
	var middle := stage.top_of(stage.graph.finish_id)
	var c := stage.cue()
	Sfx.music("victory")
	Sfx.play("fanfare")
	Sfx.play("cheer_big")
	stage.life.everyone_dances()
	rig.fly(middle + Vector3(4.7, 4.6, 16.2), middle + Vector3(4.7, 2.5, 0), 2.2)
	for k in won.size():
		_line_up(won[k], middle + Vector3((k - (won.size() - 1) / 2.0) * 2.4, 0.0, 0.5), 1.4 if won.size() == 1 else 1.0, "cheer")
	var others := range(stage.tokens.size()).filter(func(i: int) -> bool: return i not in won)
	for k in others.size():
		var spot := middle + PARTY[k] * Vector3(1.0 if won.size() < 3 else 1.3, 1, 1)
		spot.y = stage.island.height(spot.x, spot.z)
		_line_up(others[k], spot, 0.8, "idle")
	var cup := stage.bring("trophy", middle + Vector3(1.75 if won.size() == 1 else 0.0, 0.05, 1.3))
	cup.pop_in(1.0)
	Models.set_look(cup, &"studio", 0.6)
	stage.tween().set_loops().tween_property(cup, "rotation:y", TAU, 6.0).from(0.0)
	_guest("santa", middle + Vector3(-3.0, 0, -2.0), 0.2)
	_guest("humbug", middle + Vector3(3.7, 0, -1.4), -0.1)
	fireworks(40, 0.8, AABB(Vector3(-11, 15.5, -25), Vector3(18, 3.5, 2)))
	for i in 8:
		c.do(func() -> void:
			for side: float in [-3.0, 3.0]:
				Fx.confetti(stage, middle + Vector3(side, 4.0, 2.0), 90, 10.0)).wait(3.6)


func _line_up(team: int, at: Vector3, size: float, loop: String) -> void:
	var token := stage.tokens[team]
	token.moving = true
	token.position = at
	token.pop_in(size)
	token.face_front()
	token.loop(loop)
	token.act("cheer")


func _guest(name: String, at: Vector3, turn: float) -> void:
	at.y = stage.island.height(at.x, at.z)
	var guest := stage.bring(name, at)
	guest.turn_to(turn, 0.01)
	guest.loop("dance")
