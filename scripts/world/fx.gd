class_name Fx
extends RefCounted
## Short bursts: snow, sparkles, smoke, confetti and fireworks.

const FESTIVE: Array[Color] = [Color("#ff4757"), Color("#ffc83d"), Color("#3ddc84"), Color("#4aa8ff"), Color("#ff8ad8"), Color("#ffffff")]

static var _dot: Texture2D
static var _quads: Dictionary[String, QuadMesh] = {}


## `glow` above 1 makes the bits bright enough to bloom.
static func burst(on: Node3D, at: Vector3, colour: Color, count := 24, speed := 4.0, size := 0.45,
		life := 0.9, gravity := -5.0, spread := 180.0, glow := 1.0) -> CPUParticles3D:
	var p := _new_burst(on, at, count, speed, size, life, gravity, spread)
	p.mesh = _quad("soft", glow)
	p.color = colour
	return p


static func snow_puff(on: Node3D, at: Vector3, count := 16, size := 0.6) -> void:
	burst(on, at, Color(0.80, 0.88, 1.0, 0.85), count, 2.6, size, 0.7, -3.0, 80.0)


static func sparkle(on: Node3D, at: Vector3, colour := Color("#ffdf8a"), count := 36) -> void:
	burst(on, at, colour, count, 5.0, 0.24, 1.1, -4.0, 180.0, 3.0)


static func smoke(on: Node3D, at: Vector3, colour := Color(0.30, 0.12, 0.42, 0.9), count := 30, size := 1.6) -> void:
	burst(on, at, colour, count, 3.2, size, 0.9, 1.2)


static func confetti(on: Node3D, at: Vector3, count := 90, speed := 9.0) -> void:
	var p := _new_burst(on, at, count, speed, 0.26, 2.4, -6.5, 55.0)
	p.mesh = _quad("paper", 1.0)
	p.damping_min = 1.5
	p.damping_max = 3.0
	p.angular_velocity_min = -400.0
	p.angular_velocity_max = 400.0
	p.color_initial_ramp = _festive()


static func firework(on: Node3D, at: Vector3, colour: Color, count := 110, speed := 11.0) -> void:
	var p := burst(on, at, colour, count, speed, 0.55, 1.9, -3.5, 180.0, 4.0)
	p.initial_velocity_min = speed * 0.82
	p.damping_min = 5.0
	p.damping_max = 7.0


static func _new_burst(on: Node3D, at: Vector3, count: int, speed: float, size: float, life: float, gravity: float, spread: float) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.95
	p.amount = count
	p.lifetime = life
	p.direction = Vector3.UP
	p.spread = spread
	p.gravity = Vector3(0, gravity, 0)
	p.initial_velocity_min = speed * 0.35
	p.initial_velocity_max = speed
	p.scale_amount_min = size * 0.5
	p.scale_amount_max = size
	var fade := Curve.new()
	fade.add_point(Vector2(0, 0.7))
	fade.add_point(Vector2(0.15, 1.0))
	fade.add_point(Vector2(1, 0))
	p.scale_amount_curve = fade
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	on.add_child(p)
	p.global_position = at
	p.emitting = true
	p.finished.connect(p.queue_free)
	return p


static func _festive() -> Gradient:
	var g := Gradient.new()
	g.interpolation_mode = Gradient.GRADIENT_INTERPOLATE_CONSTANT
	g.offsets = PackedFloat32Array([0.0, 0.17, 0.33, 0.5, 0.67, 0.83])
	g.colors = PackedColorArray(FESTIVE)
	return g


## Rising smoke for a chimney or an engine. Move or stop it like any node.
static func plume(size := 0.8, rate := 9, life := 2.6) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = rate
	p.lifetime = life
	p.direction = Vector3(0.25, 1, 0)
	p.spread = 9.0
	p.gravity = Vector3(0.25, 0.35, 0)
	p.initial_velocity_min = 0.6
	p.initial_velocity_max = 1.0
	p.scale_amount_min = size * 0.6
	p.scale_amount_max = size
	var grow := Curve.new()
	grow.add_point(Vector2(0, 0.35))
	grow.add_point(Vector2(1, 1.0))
	p.scale_amount_curve = grow
	var fade := Gradient.new()
	fade.colors = PackedColorArray([Color(0.62, 0.68, 0.82, 0.0), Color(0.62, 0.68, 0.82, 0.42), Color(0.45, 0.52, 0.72, 0.0)])
	fade.offsets = PackedFloat32Array([0.0, 0.15, 1.0])
	p.color_ramp = fade
	p.mesh = _quad("soft", 1.0)
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.preprocess = life
	return p


static func _quad(kind: String, glow: float) -> QuadMesh:
	var key := "%s%.1f" % [kind, glow]
	if not _quads.has(key):
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		m.billboard_keep_scale = true
		m.vertex_color_use_as_albedo = true
		m.disable_receive_shadows = true
		m.albedo_color = Color(glow, glow, glow)
		if kind == "soft":
			if _dot == null:
				_dot = Island.soft_dot()
			m.albedo_texture = _dot
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		else:
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
		var q := QuadMesh.new()
		q.size = Vector2.ONE if kind == "soft" else Vector2(1.0, 0.6)
		q.material = m
		_quads[key] = q
	return _quads[key]
