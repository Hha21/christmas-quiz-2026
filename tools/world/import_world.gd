extends SceneTree
## Turn the files written by bake_world.py into Godot resources in assets/world.
## Run: godot-4 --headless --path . --script tools/world/import_world.gd

const SOURCE := "res://.shots/world/out/"
const TARGET := "res://assets/world/"


func _init() -> void:
	var index: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(SOURCE + "index.json"))
	var statics: Array[String] = []
	for name: String in index:
		if index[name] is Dictionary and index[name].has("arrays"):
			var mesh := _mesh(name, index[name])
			var path := TARGET + name + ".res"
			var error := ResourceSaver.save(mesh, path, ResourceSaver.FLAG_COMPRESS)
			print("%-12s %7d triangles  %s" % [name, index[name]["triangles"], "ok" if error == OK else error_string(error)])
			if name.begins_with("static_"):
				statics.append(name)
	var out := FileAccess.open(TARGET + "world.json", FileAccess.WRITE)
	out.store_string(JSON.stringify({"statics": statics, "forest": index["forest"], "paths": index["paths"], "height": index["height"]}))
	quit()


func _mesh(name: String, entry: Dictionary) -> ArrayMesh:
	var file := FileAccess.open(SOURCE + name + ".bin", FileAccess.READ)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	var flags := 0
	for key: String in entry["arrays"]:
		file.seek(int(entry["arrays"][key]["at"]))
		var bytes := file.get_buffer(int(entry["arrays"][key]["bytes"]))
		match key:
			"pos":
				arrays[Mesh.ARRAY_VERTEX] = bytes.to_vector3_array()
			"nrm":
				arrays[Mesh.ARRAY_NORMAL] = bytes.to_vector3_array()
			"tris":
				arrays[Mesh.ARRAY_INDEX] = bytes.to_int32_array()
			"col":
				var colours := PackedColorArray()
				var count := bytes.size() / 4
				colours.resize(count)
				for i in count:
					colours[i] = Color8(bytes[i * 4], bytes[i * 4 + 1], bytes[i * 4 + 2], bytes[i * 4 + 3])
				arrays[Mesh.ARRAY_COLOR] = colours
			"sky":
				arrays[Mesh.ARRAY_CUSTOM0] = bytes
				flags |= Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
			"lamp":
				arrays[Mesh.ARRAY_CUSTOM1] = bytes
				flags |= Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, flags)
	return mesh
