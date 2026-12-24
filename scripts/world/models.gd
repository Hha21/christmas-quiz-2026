class_name Models
extends RefCounted
## Loads the moving models and gives them the island's light.

const FOLDER := "res://assets/models/%s.glb"
const SURFACES := {
	"Matte": {"shine": 0.0},
	"Satin": {"shine": 0.32},
	"Shiny": {"shine": 1.0},
	"Tint": {"shine": 0.55, "tinted": true},
	"Glow": {"glow": 2.4},
}

static var _materials: Dictionary[String, ShaderMaterial] = {}
static var _scenes: Dictionary[String, PackedScene] = {}


static func exists(name: String) -> bool:
	return ResourceLoader.exists(FOLDER % name)


static func make(name: String, tint := Color.WHITE) -> Node3D:
	if not _scenes.has(name):
		_scenes[name] = load(FOLDER % name)
	var node: Node3D = _scenes[name].instantiate()
	for mesh in meshes(node):
		for s in mesh.mesh.get_surface_count():
			mesh.set_surface_override_material(s, _material(mesh.mesh.surface_get_material(s)))
		mesh.set_instance_shader_parameter("tint", tint)
	return node


static func meshes(node: Node) -> Array[MeshInstance3D]:
	var found: Array[MeshInstance3D] = []
	found.assign(node.find_children("*", "MeshInstance3D", true, false))
	if node is MeshInstance3D:
		found.append(node)
	return found


static func set_look(node: Node, parameter: StringName, value: Variant) -> void:
	for mesh in meshes(node):
		mesh.set_instance_shader_parameter(parameter, value)


## Models use five surface kinds, named in Blender. Anything else counts as satin.
static func _material(from: Material) -> ShaderMaterial:
	var kind := from.resource_name if from and SURFACES.has(from.resource_name) else "Satin"
	if not _materials.has(kind):
		var m := ShaderMaterial.new()
		m.shader = load("res://assets/shaders/piece.gdshader")
		for key: String in SURFACES[kind]:
			m.set_shader_parameter(key, SURFACES[kind][key])
		_materials[kind] = m
	return _materials[kind]


## Called once at the start, so nothing has to be loaded in the middle of a scene.
static func warm_up(names: PackedStringArray) -> void:
	for name in names:
		if exists(name) and not _scenes.has(name):
			_scenes[name] = load(FOLDER % name)
