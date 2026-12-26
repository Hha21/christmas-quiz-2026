extends Node
## Plays the game the way a host would, with real key presses, checks what happens and saves pictures.
## tests/run_all.sh runs the parts side by side.

const Staging := preload("res://tests/staging.gd")

var folder := ""
var part := 1
var stage: Stage
var _n := 0
var _failures := 0


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(folder)
	Settings.remember = false
	Settings.mayhem = 0
	GameManager.bank.remember_used = false
	GameManager.save_path = "user://test_tour_%d.dat" % part
	stage = get_node("../Stage")
	GameManager.use_first_teams()
	await _wait(0.5)
	match part:
		1:
			await _opening_and_first_round()
		2:
			await _photos_routes_and_saving()
		3:
			await _words_and_final_round()
		4, 5, 6:
			await _every_event(part - 4, 3)
		7, 8, 9:
			await _mouse_only(part - 5)
	MatchSave.forget(GameManager.save_path)
	print("TOUR PART %d DONE in %d s, %d failures" % [part, Time.get_ticks_msec() / 1000.0, _failures])
	get_tree().quit(1 if _failures else 0)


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
	await get_tree().create_timer(secs, true, false, true).timeout


## Saves a picture, and checks that no words on it are cut off.
func _shot(label: String) -> void:
	for l: Label in get_tree().root.find_children("*", "Label", true, false):
		if l.is_visible_in_tree() and l.get_visible_line_count() < l.get_line_count():
			_check(false, "Text is cut off on '%s': %s" % [label, l.text])
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%d%02d_%s.png" % [folder, part, _n, label])
	_n += 1


## Runs the game at four times the speed until it reaches a state, as the host does with Space.
func _until(states: Array, limit := 40.0) -> bool:
	var started := Time.get_ticks_msec()
	while GameManager.state not in states:
		if GameManager.is_waiting():
			GameManager.choose(GameManager.beat.options[0] if GameManager.beat.options else 1)
		elif GameManager.is_busy():
			GameManager.hurry()
		if Time.get_ticks_msec() - started > limit * 1000.0:
			return false
		await get_tree().process_frame
	return true


func _start_match(skip_opening := true) -> void:
	GameManager.start_match()
	if skip_opening:
		await _key(KEY_SPACE)


func _use(id: String) -> void:
	GameManager.order[GameManager.round_no - 1] = GameManager.bank.by_id(id)
	GameManager._show_question()
	await get_tree().process_frame


## Every token must stand upright on its own team's tile, at full size. Returns what is wrong, or "".
func _misplaced() -> String:
	for t in stage.tokens:
		var team := GameManager.teams[t.team]
		var off := t.global_position.distance_to(stage.top_of(team.tile))
		if t.tile != team.tile or off > 1.7 or not t.visible or t.scale.x < 0.6 or absf(t.rotation.x) + absf(t.rotation.z) > 0.02:
			return "(%s is on %d, should be on %d, %.1f away, size %.2f)" % [team.name, t.tile, team.tile, off, t.scale.x]
	return ""


func _scores() -> Array:
	return GameManager.teams.map(func(t: TeamState) -> Dictionary: return t.to_dict())


# ---------------------------------------------------------------- part 1
func _opening_and_first_round() -> void:
	var S := GameManager.State
	await _wait(0.5)
	await _shot("title")
	GameManager.open_setup()
	await _wait(0.2)
	await _shot("setup")
	await _start_match(false)
	await _wait(4.6)
	await _shot("opening")
	await _key(KEY_SPACE)
	await _wait(0.1)
	_check(GameManager.state == S.ROUND_QUIZ and _misplaced() == "", "Space skips the opening %s" % _misplaced())
	await _use("odd_cleopatra")
	await _wait(2.2)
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
	await _wait(0.4)
	await _shot("reveal")
	await _key(KEY_U)
	_check(GameManager.state == S.HOST_INPUT_LOCK and GameManager.teams[0].correct == 0, "U takes the round back")
	GameManager.select_team(1)
	await _type(good)
	_check(GameManager.teams[1].pick == right and GameManager.teams[0].pick == right, "One answer can be fixed alone")
	await _key(KEY_ENTER)
	await _key(KEY_SPACE)
	_check(GameManager.state == S.ROLL_AND_MOVE, "Space rolls the dice")
	await _wait(1.7)
	await _shot("dice")
	var dice := GameManager.plans.map(func(p: MatchRules.MovePlan) -> Array: return p.dice)
	# take the round back while tokens are still in the air
	await _wait(1.4)
	await _key(KEY_U)
	await _wait(0.1)
	_check(GameManager.teams.all(func(t: TeamState) -> bool: return t.tile == 0) and _misplaced() == "", "U works while tokens are moving %s" % _misplaced())
	await _key(KEY_ENTER)
	await _key(KEY_SPACE)
	_check(dice == GameManager.plans.map(func(p: MatchRules.MovePlan) -> Array: return p.dice), "Dice are the same after undo")
	_check(await _until([S.NEXT_TURN]), "The first round finishes")
	await _wait(1.6)
	await _shot("after_move")
	_check(_misplaced() == "", "Tokens match the score %s" % _misplaced())
	var ended := _scores()
	await _key(KEY_U)
	await _key(KEY_ENTER)
	await _key(KEY_SPACE)
	await _until([S.NEXT_TURN])
	_check(ended == _scores(), "The whole round plays out the same after undo")


# ---------------------------------------------------------------- part 2
func _photos_routes_and_saving() -> void:
	var S := GameManager.State
	await _start_match()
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
	# put the teams beside the two junctions, to test the route screen
	var graph := GameManager.graph
	var forks := graph.tiles.keys().filter(func(id: int) -> bool: return graph.tiles[id].next.size() > 1)
	for i in 5:
		var t := GameManager.teams[i]
		t.reset(graph.start_id)
		t.tile = [forks[0] - 1, forks[0], forks[0] - 2, forks[1], forks[1] - 1][i]
		t.trail = [t.tile] as Array[int]
		t.pick = GameManager.question.correct_index
	GameManager.board_reset.emit()
	await _key(KEY_SPACE)
	_check(GameManager.state == S.CHOOSE_PATH and GameManager.pending_routes.size() == 5, "Teams near a fork choose a route")
	await _type("AB")
	await _wait(0.2)
	await _shot("routes")
	await _type("BAB")
	await _key(KEY_SPACE)
	_check(GameManager.teams[1].trail.any(func(id: int) -> bool: return id == graph.tiles[forks[0]].next[1]), "Route B takes the shortcut")
	await _until([S.NEXT_TURN])
	await _wait(0.1)
	_check(_misplaced() == "", "Tokens match the score after the fork %s" % _misplaced())
	await _key(KEY_SPACE)
	_check(GameManager.has_autosave(), "The match is saved at the start of each round")
	var before := _scores()
	var round_before := GameManager.round_no
	for t in GameManager.teams:
		t.reset(graph.start_id)
	GameManager.go(S.TITLE)
	stage.show_time.title()
	await _wait(0.3)
	GameManager.resume_match()
	await _wait(0.3)
	_check(GameManager.round_no == round_before and before == _scores(), "Carry on brings the match back")
	_check(_misplaced() == "", "Tokens stand where the save says %s" % _misplaced())
	var old := GameManager.question.id
	await _key(KEY_N)
	_check(GameManager.question.id != old, "N swaps the question")
	GameManager.teams[2].tile = graph.finish_id
	GameManager.go(S.NEXT_TURN)
	await _wait(0.2)
	await _key(KEY_SPACE)
	_check(GameManager.state == S.GAME_OVER and not GameManager.has_autosave(), "Reaching the workshop ends the game and clears the save")
	await _wait(3.6)
	await _shot("results")
	GameManager.open_setup()
	await _wait(0.4)
	await _shot("play_again")
	await _start_match()
	await _wait(0.1)
	_check(GameManager.round_no == 1 and _misplaced() == "", "Play again starts afresh %s" % _misplaced())


# ---------------------------------------------------------------- part 3
func _words_and_final_round() -> void:
	var S := GameManager.State
	await _start_match()
	var quiz: QuizPanel = get_tree().root.find_children("*", "QuizPanel", true, false)[0]
	var too_long: PackedStringArray = []
	for q in GameManager.bank.questions:
		GameManager.order[0] = q
		GameManager._show_question()
		for l: Label in [quiz._prompt, quiz._fact] + quiz._texts:
			if not _fits(l):
				too_long.append("%s: %s" % [q.id, l.text])
	_check(too_long.is_empty(), "All %d questions fit on screen %s" % [GameManager.bank.questions.size(), too_long])
	too_long.clear()
	var card: EventPanel = get_tree().root.find_children("*", "EventPanel", true, false)[0]
	var lines := _every_line()
	for line in lines:
		card._say(line)
		if not _fits(card._text):
			too_long.append(line)
	_check(too_long.is_empty(), "All %d event lines fit on their card %s" % [lines.size(), too_long])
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
	await _wait(1.9)
	await _shot("double_dice")
	await _until([S.NEXT_TURN])
	await _key(KEY_SPACE)
	_check(GameManager.state == S.GAME_OVER, "The match ends after the last round")


func _fits(l: Label) -> bool:
	var need := l.get_theme_font("font").get_multiline_string_size(l.text, l.horizontal_alignment,
		l.size.x, l.get_theme_font_size("font_size"), -1, TextServer.BREAK_WORD_BOUND | TextServer.BREAK_MANDATORY)
	return need.y <= l.size.y and need.x <= l.size.x + 1.0


## Every sentence an event card can show, with the longest team names allowed.
func _every_line() -> PackedStringArray:
	var lines: PackedStringArray = []
	var names := GameManager.teams.map(func(t: TeamState) -> String: return t.name)
	for t in GameManager.teams:
		t.name = "The Woolwiches".left(12)
	for list: String in GameManager._words:
		for w: Dictionary in GameManager._words[list]:
			if list == "jokes":
				lines.append_array([w["ask"], w["answer"]])
				continue
			var b := Beat.new()
			b.kind = "camera" if list == "dares" else "scavenger"
			b.team = 0
			b.words = w
			lines.append(EventWords.opening(b))
	for name in Staging.everything():
		var b := Beat.new()
		b.kind = name.get_slice(":", 0)
		b.card = name.get_slice(":", 1) if ":" in name else ""
		b.team = 0
		b.other = 1
		b.choice = 1
		b.words = {"text": ""}
		lines.append_array([EventWords.opening(b), EventWords.result(b)])
	for i in names.size():
		GameManager.teams[i].name = names[i]
	return lines


# ---------------------------------------------------------------- parts 4 to 6
## Acts out every event, answers whatever it asks with a key press, and checks how it ends.
func _every_event(share: int, shares: int) -> void:
	var S := GameManager.State
	await _start_match()
	var names := Staging.everything()
	for i in names.size():
		if i % shares != share:
			continue
		var kind := names[i].get_slice(":", 0)
		var card := names[i].get_slice(":", 1) if ":" in names[i] else ""
		Staging.place_teams(kind, card)
		Staging.start(kind, card)
		if GameManager.is_waiting():
			await _wait(0.7)
			await _shot(names[i].replace(":", "_") + "_ask")
			await _key({"yes": KEY_Y, "no": KEY_N, "nobody": KEY_N}.get(card, KEY_2))
			_check(not GameManager.is_waiting(), "%s takes the host's answer" % names[i])
		var news := kind in Events.NEWS
		if news and not Events.is_instant(kind):
			await _wait(1.2)
			await _shot(kind)
			await _key(KEY_SPACE)
			_check(GameManager.state == S.ROUND_QUIZ, "%s leads to the question" % kind)
			GameManager.go(S.NEXT_TURN)
			await get_tree().process_frame
			continue
		var ended := await _until([S.ROUND_QUIZ if news else S.NEXT_TURN], 20.0)
		await _wait(0.1)
		var wrong := _misplaced()
		_check(ended and wrong.is_empty() and stage._props.is_empty(), "%s ends tidily %s" % [names[i], wrong])


# ---------------------------------------------------------------- part 7
func _click(at: Vector2) -> void:
	for down: bool in [true, false]:
		var e := InputEventMouseButton.new()
		e.button_index = MOUSE_BUTTON_LEFT
		e.pressed = down
		e.position = get_viewport().get_screen_transform() * at
		e.global_position = e.position
		Input.parse_input_event(e)
		await get_tree().process_frame
	await get_tree().process_frame


## Clicks the button that starts with these words. Returns false if there is none to click.
func _press(words: String) -> bool:
	for b: Button in get_tree().root.find_children("*", "Button", true, false):
		if b.is_visible_in_tree() and not b.is_queued_for_deletion() and b.text.begins_with(words):
			await _click(b.get_global_rect().get_center())
			return true
	return false


func _remove_buttons() -> Array:
	return get_tree().root.find_children("*", "Button", true, false).filter(func(b: Button) -> bool:
		return b.tooltip_text == "Remove this team" and not b.is_queued_for_deletion())


## Adds and removes teams, then plays a whole match without touching a key.
func _mouse_only(size: int) -> void:
	await _press("How to play")
	await _wait(0.2)
	await _shot("how_to_play")
	_check(await _press("Back"), "How to play opens and closes")
	await _press("Credits")
	await _wait(0.2)
	await _shot("credits")
	_check(await _press("Back"), "The credits open and close")
	await _press("New game")
	_check(not await _press("+  Add a team") and GameManager.teams.size() == 5, "Five teams is the most")
	for i in 3:
		await _click(_remove_buttons()[0].get_global_rect().get_center())
	_check(GameManager.teams.size() == 2 and _remove_buttons().is_empty(), "Two teams is the fewest")
	while GameManager.teams.size() < size:
		await _press("+  Add a team")
	var tokens := {}
	for t in GameManager.teams:
		tokens[t.token] = true
	_check(tokens.size() == size, "%d teams have %d different tokens" % [size, size])
	await _wait(0.1)
	await _shot("setup")
	Settings.rounds = 6
	Settings.timer = 0
	Settings.mayhem = 2
	await _press("Start the game")
	_check(stage.tokens.size() == size and get_tree().root.find_children("*", "TeamCard", true, false).size() == size, "%d tokens and %d cards" % [size, size])
	_check(await _click_through(), "A match of %d teams can be played with only the mouse" % size)
	_check(Settings.teams.size() == size, "The %d teams are remembered" % size)
	await _wait(1.0)
	await _shot("results")
	_check(await _press("Play again") and GameManager.teams.size() == size, "Play again goes back to the same teams")
	await _press("+  Add a team")
	await _press("Start the game")
	await _press("Skip")
	_check(stage.tokens.size() == size + 1 and _misplaced() == "", "A team can join for the next match %s" % _misplaced())


func _click_through() -> bool:
	var S := GameManager.State
	var started := Time.get_ticks_msec()
	var seen := {}
	while GameManager.state != S.GAME_OVER:
		if Time.get_ticks_msec() - started > 80000:
			print("Too slow: in round %d, %s" % [GameManager.round_no, S.keys()[GameManager.state]])
			return false
		if GameManager.is_busy() and GameManager.state != S.INTRO:
			Engine.time_scale = 14.0
			await get_tree().process_frame
			continue
		if not seen.has(GameManager.state):
			seen[GameManager.state] = true
			await _wait(0.1)
			await _shot(S.keys()[GameManager.state].to_lower())
		if GameManager.is_waiting():
			var other: int = GameManager.beat.options[-1] if GameManager.beat.options else 0
			if not await _press("%d  " % (other + 1)):
				await _press("They did it!")
		elif GameManager.state == S.HOST_INPUT_LOCK and not GameManager.all_answered():
			var quiz: QuizPanel = get_tree().root.find_children("*", "QuizPanel", true, false)[0]
			await _click(quiz._taps[(GameManager.round_no + GameManager.cursor) % 4].get_global_rect().get_center())
		elif GameManager.state == S.CHOOSE_PATH and GameManager.route_pick(GameManager.cursor) < 0:
			var routes := get_tree().root.find_children("*", "RoutePanel", true, false)[0].find_children("*", "Button", true, false)
			await _click(routes[GameManager.pending_routes.find(GameManager.cursor) * 2 + 1].get_global_rect().get_center())
		else:
			await _press(Hud.NEXT.get(GameManager.state, ""))
	return true
