extends SceneTree
## Stores the island's meshes with smaller numbers, for the browser download only. tools/web/build.sh runs this on a copy.


func _init() -> void:
	for file in DirAccess.get_files_at("res://assets/world"):
		if not file.ends_with(".res"):
			continue
		var path := "res://assets/world/" + file
		var from := load(path) as ArrayMesh
		if from == null:
			continue
		var to := ArrayMesh.new()
		for s in from.get_surface_count():
			var custom := from.surface_get_format(s) & ((Mesh.ARRAY_FORMAT_CUSTOM_MASK << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_FORMAT_CUSTOM_MASK << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT))
			to.add_surface_from_arrays(from.surface_get_primitive_type(s), from.surface_get_arrays(s), [], {}, custom | Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES)
			to.surface_set_material(s, from.surface_get_material(s))
		if ResourceSaver.save(to, path, ResourceSaver.FLAG_COMPRESS) != OK:
			printerr("ERROR: could not save ", path)
	quit()
