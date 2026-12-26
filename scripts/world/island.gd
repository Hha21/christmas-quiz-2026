class_name Island
extends Node3D
## The world inside the snow globe: ground, buildings, forest, sky and its two layers of light.
## tools/world builds and lights all of it in Blender. This script only puts it on stage.

const FOLDER := "res://assets/world/"
const SHADERS := "res://assets/shaders/%s.gdshader"
const NIGHT := Vector3(0.085, 0.150, 0.360)

## True in web browsers, which have a simpler renderer.
static var in_browser_style := RenderingServer.get_current_rendering_method() == "gl_compatibility"

var environment := Environment.new()
var moon := DirectionalLight3D.new()
var sky := ShaderMaterial.new()
var paths: Dictionary = {}
var _heights: PackedFloat32Array
var _grid: Dictionary = {}
var _wave: Tween


func _ready() -> void:
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "world.json"))
	paths = data["paths"]
	_grid = data["height"]
	_heights = FileAccess.get_file_as_bytes(FOLDER + "height.bin").to_float32_array()
	var detail: Texture2D = load(FOLDER + "detail.png")
	_add_mesh("ground", _material("ground", {"colour_map": load(FOLDER + "ground_colour.png"),
		"normal_map": load(FOLDER + "ground_normal.png"), "detail": detail}))
	_add_mesh("ice", _material("ice", {"detail": detail}), false)
	var walls := _material("static")
	for name: String in data["statics"]:
		_add_mesh(name, walls)
	var leaves := _material("tree")
	for name: String in data["forest"]:
		_plant(name, data["forest"][name], leaves)
	RenderingServer.global_shader_parameter_set("sky_tint", NIGHT)
	_build_sky(detail)
	_build_snowfall()


func _material(shader: String, values := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(SHADERS % shader)
	for key: String in values:
		m.set_shader_parameter(key, values[key])
	return m


func _add_mesh(name: String, material: Material, shadows := true) -> void:
	var node := MeshInstance3D.new()
	node.name = name
	node.mesh = load(FOLDER + name + ".res")
	node.material_override = material
	if not shadows:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)


## Each entry is x, y, z, turn, size, then the lamp light at its foot as r, g, b.
func _plant(name: String, spots: Array, material: Material) -> void:
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_custom_data = true
	many.use_colors = true # browsers draw the trees black without a colour for each one
	many.mesh = load(FOLDER + name + ".res")
	many.instance_count = spots.size()
	for i in spots.size():
		var s: Array = spots[i]
		many.set_instance_transform(i, Transform3D(Basis(Vector3.UP, s[3]).scaled(Vector3.ONE * float(s[4])), Vector3(s[0], s[1], s[2])))
		many.set_instance_color(i, Color.WHITE)
		many.set_instance_custom_data(i, Color(sqrt(s[5] / 3.0), sqrt(s[6] / 3.0), sqrt(s[7] / 3.0), fmod(i * 0.618, 1.0)))
	var node := MultiMeshInstance3D.new()
	node.name = name
	node.multimesh = many
	node.material_override = material
	add_child(node)


func _build_sky(detail: Texture2D) -> void:
	sky.shader = load(SHADERS % "sky")
	sky.set_shader_parameter("detail", detail)
	var dome := Sky.new()
	dome.sky_material = sky
	dome.radiance_size = Sky.RADIANCE_SIZE_32
	dome.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	environment.background_mode = Environment.BG_SKY
	environment.sky = dome
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_energy = 0.0
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.tonemap_exposure = 1.9
	environment.glow_enabled = true
	environment.glow_intensity = 0.75
	environment.glow_strength = 1.0
	environment.glow_bloom = 0.04
	environment.glow_hdr_threshold = 0.95
	environment.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	environment.fog_enabled = true
	environment.fog_light_color = Color(0.050, 0.085, 0.215)
	environment.fog_density = 0.0036
	environment.fog_sky_affect = 0.0
	environment.adjustment_enabled = true
	environment.adjustment_contrast = 1.06
	environment.adjustment_saturation = 1.18
	if in_browser_style:
		# the shaders do this part themselves (see screen.gdshaderinc)
		environment.tonemap_mode = Environment.TONE_MAPPER_LINEAR
		environment.tonemap_exposure = 1.0
		environment.adjustment_enabled = false
		environment.fog_light_color = Color(0.06, 0.13, 0.34)
	var world := WorldEnvironment.new()
	world.environment = environment
	add_child(world)
	moon.light_color = Color(0.70, 0.82, 1.0)
	moon.light_energy = 0.24
	moon.shadow_enabled = true
	moon.shadow_opacity = 0.85
	moon.shadow_blur = 1.2
	moon.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	moon.directional_shadow_max_distance = 95.0
	moon.visible = not in_browser_style
	add_child(moon)
	moon.look_at_from_position(Vector3(14, 26, 12), Vector3.ZERO)


## Only light snow: a heavy fall turns to mush in a compressed video call.
func _build_snowfall() -> void:
	var fall := ParticleProcessMaterial.new()
	# a round patch of sky, so no flakes fall outside the snow globe's glass
	fall.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING
	fall.emission_ring_axis = Vector3.UP
	fall.emission_ring_radius = 28.0
	fall.emission_ring_inner_radius = 0.0
	fall.emission_ring_height = 2.0
	fall.direction = Vector3(0.12, -1, 0.05)
	fall.spread = 10.0
	fall.gravity = Vector3.ZERO
	fall.initial_velocity_min = 1.0
	fall.initial_velocity_max = 1.9
	fall.turbulence_enabled = true
	fall.turbulence_noise_strength = 0.5
	fall.turbulence_noise_scale = 3.0
	fall.scale_min = 0.5
	fall.scale_max = 1.2
	var flake := QuadMesh.new()
	flake.size = Vector2(0.13, 0.13)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(0.86, 0.92, 1.0, 0.85)
	m.albedo_texture = Island.soft_dot()
	flake.material = m
	var snow := GPUParticles3D.new()
	snow.name = "Snowfall"
	snow.amount = 420
	snow.lifetime = 17.0
	snow.preprocess = 17.0
	snow.process_material = fall
	snow.draw_pass_1 = flake
	snow.position = Vector3(0, 25, 0)
	snow.visibility_aabb = AABB(Vector3(-36, -30, -32), Vector3(72, 34, 64))
	add_child(snow)


static func soft_dot() -> GradientTexture2D:
	var g := Gradient.new()
	g.set_color(0, Color.WHITE)
	g.set_color(1, Color(1, 1, 1, 0))
	var t := GradientTexture2D.new()
	t.gradient = g
	t.width = 32
	t.height = 32
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(0.5, 0.0)
	return t


## Height of the ground (or the ice) under a point.
func height(x: float, z: float) -> float:
	var n := int(_grid["count"])
	var u := clampf((x - _grid["x"]) / _grid["step"], 0.0, n - 1.001)
	var v := clampf((z - _grid["z"]) / _grid["step"], 0.0, n - 1.001)
	var i := int(u)
	var j := int(v)
	var near := lerpf(_heights[i * n + j], _heights[(i + 1) * n + j], u - i)
	var far := lerpf(_heights[i * n + j + 1], _heights[(i + 1) * n + j + 1], u - i)
	return lerpf(near, far, v - j)


# ---------------------------------------------------------------- lights
func lamps_off() -> void:
	RenderingServer.global_shader_parameter_set("lamp_wave", Vector4(0, 0, 0, -5))


## Every lamp on the island lights up in a ring spreading from one spot.
func light_up(from: Vector3, seconds := 4.0) -> void:
	_run_wave(from, -2.0, 75.0, seconds)


## The reverse: darkness closes in on one spot.
func black_out(to: Vector3, seconds := 1.6) -> void:
	_run_wave(to, 69.0, -4.0, seconds)


func _run_wave(centre: Vector3, from: float, to: float, seconds: float) -> void:
	if _wave:
		_wave.kill()
	_wave = create_tween()
	_wave.tween_method(func(r: float) -> void:
		RenderingServer.global_shader_parameter_set("lamp_wave", Vector4(centre.x, centre.y, centre.z, r)),
		from, to, seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
