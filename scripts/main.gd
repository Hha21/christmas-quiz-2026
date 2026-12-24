extends Node
## Entry point. Test options (after a "--" on the command line):
##   --quick        play a whole match by itself, then quit
##   --shots=DIR    check the controls, save a screenshot of each screen to DIR, then quit
##   --part=N       with --shots, run only one part, so the parts can run side by side
##   --acts=A,B     film the named events as contact sheets (see tests/acts.gd), then quit
##   --party=live   let AI players join in, or --party=replay to film their match (see tests/party.gd)


func _ready() -> void:
	var stage := Stage.new()
	stage.name = "Stage"
	add_child(stage)
	var hud := Hud.new()
	hud.name = "Hud"
	hud.stage = stage
	add_child(hud)
	var folder := ""
	var part := 0
	for arg in OS.get_cmdline_user_args():
		if arg == "--quick":
			_quick()
		elif arg.begins_with("--shots="):
			folder = arg.trim_prefix("--shots=")
		elif arg.begins_with("--part="):
			part = int(arg.trim_prefix("--part="))
		elif arg.begins_with("--acts="):
			_add_test("acts", {"names": arg.trim_prefix("--acts=").split(",")})
		elif arg.begins_with("--party="):
			_add_test("party", {"mode": arg.trim_prefix("--party=")})
	if folder:
		_add_test("screenshots", {"folder": folder, "part": part})


func _add_test(name: String, options: Dictionary) -> void:
	var script: GDScript = load("res://tests/%s.gd" % name)
	if script == null or not script.can_instantiate():
		get_tree().quit(1) # a broken test must not hang
		return
	var test: Node = script.new()
	for key: String in options:
		test.set(key, options[key])
	add_child(test)


func _quick() -> void:
	Settings.remember = false
	var started := Time.get_ticks_msec()
	GameManager.state_changed.connect(func(s: GameManager.State) -> void:
		if s == GameManager.State.GAME_OVER:
			var won := MatchRules.winners(GameManager.graph, GameManager.teams)
			print("QUICK MATCH OK: %d rounds in %.0f s, won by %s" % [GameManager.round_no,
				(Time.get_ticks_msec() - started) / 1000.0, GameManager.teams[won[0]].name])
			await get_tree().create_timer(1.0).timeout
			get_tree().quit())
	GameManager.bank.remember_used = false
	GameManager.set_quick_test(true)
