extends SceneTree
## Renders the small pictures of the tokens for the score cards, from the same models the board uses.
## Run: godot-4 --path . --resolution 320x180 --script tools/world/render_icons.gd

const SIZE := 384


func _init() -> void:
	_run()


func _run() -> void:
	var view := SubViewport.new()
	view.size = Vector2i(SIZE, SIZE)
	view.transparent_bg = true
	view.own_world_3d = true
	view.msaa_3d = Viewport.MSAA_8X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var world := WorldEnvironment.new()
	world.environment = Environment.new()
	world.environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	world.environment.tonemap_exposure = 2.1
	world.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	world.environment.ambient_light_energy = 0.0
	world.environment.adjustment_enabled = true
	world.environment.adjustment_saturation = 1.2
	view.add_child(world)
	var camera := Camera3D.new()
	view.add_child(camera)
	camera.fov = 17.0
	camera.current = true
	await process_frame
	for t: Dictionary in JSON.parse_string(FileAccess.get_file_as_string("res://data/tokens.json"))["tokens"]:
		var model := Models.make(t["model"], Color(t["color"]))
		view.add_child(model)
		model.rotation.y = 0.32
		Models.set_look(model, &"studio", 1.0)
		var player: AnimationPlayer = model.find_children("*", "AnimationPlayer", true, false)[0]
		player.play("idle")
		player.seek(0.0, true)
		player.pause()
		var box := AABB()
		for m in Models.meshes(model):
			if m.visible:
				box = box.merge(m.global_transform * m.get_aabb()) if box.size else m.global_transform * m.get_aabb()
		var middle := box.get_center()
		var reach := maxf(box.size.y, maxf(box.size.x, box.size.z)) * 0.53 / tan(deg_to_rad(camera.fov / 2))
		camera.look_at_from_position(middle + Vector3(0, 0.20, 0.98).normalized() * (reach + box.size.z / 2), middle)
		for i in 4:
			await process_frame
		await RenderingServer.frame_post_draw
		var file: String = "res://assets/icons/%s.png" % t["model"]
		view.get_texture().get_image().save_png(file)
		print("ICON %s, model size %s" % [file, box.size])
		model.free()
	quit()
