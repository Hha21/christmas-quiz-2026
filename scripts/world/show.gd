class_name Show
extends Node3D
## The snow globe on the title screen, the dive into it, and the party at the end.

const CENTRE := Vector3(0, 11, -1)
const RADIUS := 33.6
const FOG := 0.0036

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
	var out := Vector3(sin(a) * cos(0.21), sin(0.21), cos(a) * cos(0.21))
	var aim := CENTRE + Vector3(-22, -3.0, 0).rotated(Vector3.UP, a)
	rig.fly(CENTRE + out * 104.0 + (aim - CENTRE), aim, 0.0)


func _outside(yes: bool) -> void:
	_on_title = yes
	_globe.visible = yes
	stage.island.sky.set_shader_parameter("room", 1.0 if yes else 0.0)
	stage.island.environment.fog_density = 0.0004 if yes else FOG


func title() -> void:
	stage.end_scene()
	stage.place_all()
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
		fireworks(5, 0.55)).wait(3.5)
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


## Rockets over the mountains, one after another.
func fireworks(count: int, gap: float) -> void:
	var t := stage.tween()
	for i in count:
		t.tween_callback(_rocket.bind(i))
		t.tween_interval(gap * randf_range(0.6, 1.4))


func _rocket(i: int) -> void:
	var colour: Color = Fx.FESTIVE[(i * 5 + 1) % Fx.FESTIVE.size()]
	var from := Vector3(randf_range(-20, 20), 10, -24)
	var to := Vector3(from.x * 0.9, randf_range(19, 27), -22)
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
func finale() -> void:
	stage.end_scene()
	var won := MatchRules.winners(stage.graph, GameManager.teams)
	var middle := stage.top_of(stage.graph.finish_id)
	var c := stage.cue()
	Sfx.music("victory")
	Sfx.play("fanfare")
	Sfx.play("cheer_big")
	stage.life.everyone_cheers()
	rig.fly(middle + Vector3(3.6, 6.4, 19.0), middle + Vector3(3.6, 2.9, 0), 2.2)
	for k in won.size():
		var token := stage.tokens[won[k]]
		token.moving = true
		token.position = middle + Vector3((k - (won.size() - 1) / 2.0) * 2.8, 0.0, 0.6)
		token.pop_in(1.35 if won.size() == 1 else 1.0)
		token.face_front()
		token.loop("cheer")
	var losers := 0
	for t in stage.tokens:
		if t.team in won:
			continue
		var side := -1.0 if losers % 2 == 0 else 1.0
		var spot := middle + Vector3(side * (3.6 + (losers / 2) * 1.9), 0, 0.9 - (losers / 2) * 0.5)
		spot.y = stage.island.height(spot.x, spot.z)
		t.moving = true
		t.position = spot
		t.pop_in(0.85)
		t.face_front()
		t.loop("idle")
		t.act("cheer")
		losers += 1
	var cup := stage.bring("trophy", middle + Vector3(0, 0.1, 2.4))
	cup.pop_in(1.2)
	Models.set_look(cup, &"studio", 0.5)
	stage.tween().set_loops().tween_property(cup, "rotation:y", TAU, 6.0).from(0.0)
	var santa := stage.bring("santa", middle + Vector3(-3.0, 0.1, -1.6))
	santa.loop("dance")
	var baron := stage.bring("humbug", middle + Vector3(8.4, 0, 1.6))
	baron.position.y = stage.island.height(baron.position.x, baron.position.z)
	baron.turn_to(-0.35, 0.01)
	baron.loop("dance")
	Fx.confetti(stage, middle + Vector3(-3, 4, 2), 120, 11.0)
	Fx.confetti(stage, middle + Vector3(3, 4, 2), 120, 11.0)
	fireworks(26, 0.9)
	for i in 6:
		c.wait(3.4).do(func() -> void:
			Fx.confetti(stage, middle + Vector3(randf_range(-4, 4), 5, 1), 80, 9.0))
