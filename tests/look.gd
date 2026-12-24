extends Node
## Renders views of the island to pictures without taking over the screen, and measures the cost.
##   godot-4 --path . res://tests/look.tscn -- --out=DIR --view=main --view=x,y,z,tx,ty,tz,fov [--dark]

const SIZE := Vector2i(1920, 1080)

func _ready() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	var out := "res://.shots"
	var views: PackedStringArray = []
	var dark := false
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			out = arg.trim_prefix("--out=")
		elif arg.begins_with("--view="):
			views.append(arg.trim_prefix("--view="))
		elif arg == "--dark":
			dark = true
	var stage := SubViewport.new()
	stage.size = SIZE
	stage.msaa_3d = Viewport.MSAA_2X
	stage.use_debanding = true
	stage.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(stage)
	var island := Island.new()
	stage.add_child(island)
	if dark:
		island.lamps_off()
	var camera := Camera3D.new()
	camera.far = 300.0
	stage.add_child(camera)
	RenderingServer.viewport_set_measure_render_time(stage.get_viewport_rid(), true)
	print("RENDERER ", RenderingServer.get_current_rendering_method(), " on ", RenderingServer.get_video_adapter_name())
	for i in views.size():
		if views[i] == "main":
			camera.position = Vector3(0, 27, 41)
			camera.rotation_degrees = Vector3(-28.3, 0, 0)
			camera.fov = 38.7
		else:
			var v := views[i].split_floats(",")
			camera.fov = v[6]
			camera.look_at_from_position(Vector3(v[0], v[1], v[2]), Vector3(v[3], v[4], v[5]))
		for f in 40:
			await get_tree().process_frame
		var gpu := 0.0
		for f in 40:
			await get_tree().process_frame
			gpu += RenderingServer.viewport_get_measured_render_time_gpu(stage.get_viewport_rid())
		await RenderingServer.frame_post_draw
		stage.get_texture().get_image().save_png("%s/view%d.png" % [out, i])
		print("VIEW %d gpu %.1f ms, %d thousand triangles, %d draw calls" % [i, gpu / 40.0,
			RenderingServer.viewport_get_render_info(stage.get_viewport_rid(), RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME) / 1000,
			RenderingServer.viewport_get_render_info(stage.get_viewport_rid(), RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME)])
	get_tree().quit()
