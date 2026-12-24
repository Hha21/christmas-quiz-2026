extends Node
## Entry point. Test options (after a "--" on the command line):
##   --quick        play a whole match by itself, then quit
##   --shots=DIR    save a screenshot of each screen to DIR, then quit

func _ready() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg == "--quick":
			_quick()
		elif arg.begins_with("--shots="):
			var tour: Node = load("res://tests/screenshots.gd").new()
			tour.set("folder", arg.trim_prefix("--shots="))
			add_child(tour)


func _quick() -> void:
	var started := Time.get_ticks_msec()
	GameManager.state_changed.connect(func(s: GameManager.State) -> void:
		if s == GameManager.State.GAME_OVER:
			var won := MatchRules.winners(GameManager.graph, GameManager.teams)
			print("QUICK MATCH OK: %d rounds in %.0f s, won by %s" % [GameManager.round_no,
				(Time.get_ticks_msec() - started) / 1000.0, GameManager.teams[won[0]].name])
			await get_tree().create_timer(1.0).timeout
			get_tree().quit())
	GameManager.set_quick_test(true)
