extends Node
## Walks through a match with fixed inputs, checks key behaviour, and saves a picture of each screen.

var folder := ""
## 0 runs everything. 1, 2 or 3 runs just that part.
var part := 0
var _n := 0
var _failures := 0


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(folder)
	_run()


func _check(ok: bool, what: String) -> void:
	if not ok:
		_failures += 1
	print("%s %s" % ["pass" if ok else "FAIL", what])


func _key(code: Key) -> void:
	var e := InputEventKey.new()
	e.keycode = code
	e.pressed = true
	Input.parse_input_event(e)
	await get_tree().process_frame
	await get_tree().process_frame


func _type(text: String) -> void:
	for c in text:
		await _key(OS.find_keycode_from_string(c))


func _wait(secs: float) -> void:
	await get_tree().create_timer(secs).timeout


func _shot(label: String) -> void:
	for l: Label in get_tree().root.find_children("*", "Label", true, false):
		if l.is_visible_in_tree() and l.get_visible_line_count() < l.get_line_count():
			_check(false, "Text is cut off on '%s': %s" % [label, l.text])
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	img.save_png("%s/%02d_%s.png" % [folder, _n, label])
	_n += 1


func _until(state: GameManager.State) -> void:
	Engine.time_scale = 3.0
	while GameManager.state != state:
		await get_tree().process_frame
	Engine.time_scale = 1.0


func _use(id: String) -> void:
	GameManager.order[GameManager.round_no - 1] = GameManager.bank.by_id(id)
	GameManager._show_question()
	await get_tree().process_frame


func _run() -> void:
	GameManager.bank.remember_used = false
	GameManager.save_path = "user://test_tour_%d.dat" % part
	await _wait(0.5)
	if part in [0, 1]:
		await _part_one()
	if part in [0, 2]:
		await _part_two()
	if part in [0, 3]:
		await _part_three()
	print("TOUR PART %d DONE, %d failures" % [part, _failures])
	get_tree().quit(1 if _failures else 0)


## Title, setup, a full first round and Undo.
func _part_one() -> void:
	var S := GameManager.State
	await _shot("title")
	GameManager.open_setup()
	await _wait(0.2)
	await _shot("setup")
	GameManager.start_match()
	await _use("odd_cleopatra")
	await _wait(0.3)
	await _shot("question")
	await _key(KEY_T)
	_check(not GameManager.timer_running, "T pauses the timer")
	await _key(KEY_SPACE)
	_check(GameManager.state == S.HOST_INPUT_LOCK, "Space calls for answers")
	await _wait(0.3)
	await _shot("countdown")
	await _key(KEY_ENTER)
	_check(GameManager.state == S.HOST_INPUT_LOCK, "Enter waits for all five answers")
	var right := GameManager.question.correct_index
	var good := "ABCD"[right]
	var bad := "ABCD"[(right + 1) % 4]
	await _type(good + bad + good)
	await _wait(3.8)
	await _shot("three_locked")
	await _key(KEY_BACKSPACE)
	_check(GameManager.teams[2].pick == -1 and GameManager.cursor == 2, "Backspace clears the last answer")
	await _type(good + good + "X")
	_check(GameManager.all_answered() and GameManager.teams[4].pick == TeamState.NO_ANSWER, "X means no answer")
	await _key(KEY_ENTER)
	_check(GameManager.state == S.REVEAL_ANSWER and GameManager.teams[0].correct == 1, "Enter reveals")
	await _wait(0.2)
	await _shot("reveal")
	await _key(KEY_U)
	_check(GameManager.state == S.HOST_INPUT_LOCK and GameManager.teams[0].correct == 0, "U takes the round back")
	GameManager.select_team(1)
	await _type(good)
	_check(GameManager.teams[1].pick == right and GameManager.teams[0].pick == right, "One answer can be fixed alone")
	await _key(KEY_ENTER)
	await _key(KEY_SPACE)
	_check(GameManager.state == S.ROLL_AND_MOVE, "Space rolls the dice")
	await _wait(1.35)
	await _shot("dice")
	var dice := GameManager.plans.map(func(p: MatchRules.MovePlan) -> Array: return p.dice)
	await _until(S.NEXT_TURN)
	await _wait(0.4)
	await _shot("after_move")
	await _key(KEY_U)
	_check(GameManager.teams.all(func(t: TeamState) -> bool: return t.tile == 0), "U undoes a finished move")
	await _key(KEY_ENTER)
	await _key(KEY_SPACE)
	_check(dice == GameManager.plans.map(func(p: MatchRules.MovePlan) -> Array: return p.dice), "Dice are the same after undo")
	await _until(S.NEXT_TURN)

## A photo question, the route screen, autosave and the results.
func _part_two() -> void:
	var S := GameManager.State
	if part == 2:
		_n = 8
		GameManager.start_match()
		GameManager.go(S.NEXT_TURN)
	await _key(KEY_SPACE)
	await _use("photo_bryggen")
	await _shot("photo_start")
	GameManager.time_left = 18.0
	await _wait(0.1)
	await _shot("photo_middle")
	await _key(KEY_SPACE)
	await _type("CCACB")
	await _key(KEY_ENTER)
	await _wait(0.2)
	await _shot("photo_reveal")
	# Put teams beside the two junctions to test the route screen.
	var graph := GameManager.graph
	var forks := graph.tiles.keys().filter(func(id: int) -> bool: return graph.tiles[id].next.size() > 1)
	for i in 5:
		GameManager.teams[i].tile = [forks[0] - 1, forks[0], forks[0] - 2, forks[1], forks[1] - 1][i]
		GameManager.teams[i].trail = [GameManager.teams[i].tile] as Array[int]
		GameManager.teams[i].streak = 2
		GameManager.teams[i].pick = GameManager.question.correct_index
	await _key(KEY_SPACE)
	_check(GameManager.state == S.CHOOSE_PATH and GameManager.pending_routes.size() == 5, "Teams near a fork choose a route")
	await _type("AB")
	await _wait(0.2)
	await _shot("routes")
	await _type("BAB")
	await _key(KEY_SPACE)
	_check(GameManager.teams[1].trail.any(func(id: int) -> bool: return id == graph.tiles[forks[0]].next[1]), "Route B takes the shortcut")
	await _wait(2.6)
	await _shot("moving")
	await _until(S.NEXT_TURN)
	var saved := GameManager.teams.map(func(t: TeamState) -> int: return t.tile)
	await _key(KEY_SPACE)
	GameManager.resume_match()
	_check(GameManager.round_no == 3 and saved == GameManager.teams.map(func(t: TeamState) -> int: return t.tile), "Autosave brings the match back")
	var old := GameManager.question.id
	await _key(KEY_N)
	_check(GameManager.question.id != old, "N swaps the question")
	GameManager.teams[2].tile = GameManager.graph.finish_id
	GameManager.go(S.NEXT_TURN)
	await _wait(0.2)
	await _key(KEY_SPACE)
	_check(GameManager.state == S.GAME_OVER, "Reaching the workshop ends the game")
	await _wait(0.4)
	await _shot("results")

## Every question must fit its boxes, and the final round must handle two dice each.
func _part_three() -> void:
	var S := GameManager.State
	_n = 14
	GameManager.start_match()
	var panel: QuizPanel = get_tree().root.find_children("*", "QuizPanel", true, false)[0]
	var too_long: PackedStringArray = []
	for q in GameManager.bank.questions:
		GameManager.order[0] = q
		GameManager._show_question()
		for l: Label in [panel._prompt, panel._fact] + panel._texts:
			var need := l.get_theme_font("font").get_multiline_string_size(l.text, l.horizontal_alignment,
				l.size.x, l.get_theme_font_size("font_size"), -1, TextServer.BREAK_WORD_BOUND | TextServer.BREAK_MANDATORY)
			if need.y > l.size.y or need.x > l.size.x + 1.0:
				too_long.append("%s: %s" % [q.id, l.text])
	_check(too_long.is_empty(), "All %d questions fit on screen %s" % [GameManager.bank.questions.size(), too_long])
	GameManager.round_no = GameManager.total_rounds
	await _use("trad_mari")
	GameManager.go(S.ROUND_QUIZ)
	await _wait(0.3)
	await _shot("final_round")
	await _key(KEY_SPACE)
	var right := GameManager.question.correct_index
	for i in 5:
		GameManager.set_pick(i, right if i != 2 else (right + 1) % 4)
	await _key(KEY_ENTER)
	await _wait(0.3)
	await _shot("long_fact")
	await _key(KEY_SPACE)
	for i in GameManager.pending_routes:
		GameManager.choose_route(i, 0)
	if GameManager.state == S.CHOOSE_PATH:
		await _key(KEY_SPACE)
	_check(GameManager.plans[0].dice.size() == 2, "The final round uses two dice")
	await _wait(1.5)
	await _shot("double_dice")
	await _wait(2.0)
	print("frames per second: %d on %s" % [Engine.get_frames_per_second(), RenderingServer.get_video_adapter_name()])
	await _until(S.NEXT_TURN)
	await _key(KEY_SPACE)
	_check(GameManager.state == S.GAME_OVER, "The match ends after the last round")
