class_name Hud
extends CanvasLayer
## Puts the screens together, reads the host's keys, and shows banners and hints.

const HINTS := {
	GameManager.State.INTRO: "Space: skip",
	GameManager.State.NEWS_FLASH: "Space: on to the question",
	GameManager.State.ROUND_QUIZ: "Space: call for answers     T: pause timer     N: swap question     M: mute",
	GameManager.State.HOST_INPUT_LOCK: "Type A to D for each team, X for no answer     Backspace: undo     Enter: reveal",
	GameManager.State.REVEAL_ANSWER: "Space: roll the dice     U: fix an answer",
	GameManager.State.CHOOSE_PATH: "Type A or B for each team     Space: roll the dice     U: fix an answer",
	GameManager.State.ROLL_AND_MOVE: "Space: speed up     U: undo this round",
	GameManager.State.OBSTACLE_EFFECT: "Space: speed up     U: undo this round",
	GameManager.State.NEXT_TURN: "Space: carry on     U: undo this round",
}

var stage: Stage
var _root: Control
var _title: TitlePanel
var _setup: SetupPanel
var _cards: Control
var _results: ResultsPanel
var _banner: Panel
var _banner_text: Label
var _hint: Label
var _shout: Label
var _shout_back: ColorRect
var _toast: Label
var _shout_tween: Tween
var _toast_tween: Tween
var _mute: Button
var _quick: Button
var _answers := 0


func _ready() -> void:
	_root = Control.new()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	var tags := TagLayer.new()
	tags.stage = stage
	_cards = _layer()
	_cards.add_child(tags)
	for i in GameManager.teams.size():
		_cards.add_child(TeamCard.new(i, stage))
	_hint = UiKit.label(_root, "", Rect2(HudLayout.SIDE, 1042, 1360, 36), 24, Color.WHITE, UiKit.body(800))
	_hint.add_theme_constant_override("outline_size", 8)
	_hint.add_theme_color_override("font_outline_color", UiKit.NIGHT)
	_banner = UiKit.panel(_root, Rect2(68, 44, 900, 96), UiKit.box(UiKit.CREAM, 26))
	_banner_text = UiKit.label(_banner, "", Rect2(34, 0, 1700, 96), 50, UiKit.INK, UiKit.DISPLAY)
	_banner_text.autowrap_mode = TextServer.AUTOWRAP_OFF
	_root.add_child(QuizPanel.new())
	_root.add_child(RoutePanel.new())
	_root.add_child(EventPanel.new())
	_title = TitlePanel.new()
	_root.add_child(_title)
	_results = ResultsPanel.new()
	_root.add_child(_results)
	_build_shouts()
	_build_tools()
	GameManager.state_changed.connect(_on_state)
	GameManager.beat_started.connect(func(_b: Beat) -> void: _show_hint())
	GameManager.beat_resolved.connect(func(_b: Beat) -> void: _show_hint())
	GameManager.teams_changed.connect(_hear_answers)
	GameManager.toast.connect(_show_toast)
	GameManager.quick_test_changed.connect(func(_on: bool) -> void: _label_tools())
	GameManager.shout.connect(_shout_word)
	Sfx.muted_changed.connect(func(_m: bool) -> void: _label_tools())
	_on_state(GameManager.state)


func _layer() -> Control:
	var c := Control.new()
	c.set_anchors_preset(Control.PRESET_FULL_RECT)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(c)
	return c


func _build_shouts() -> void:
	_shout_back = ColorRect.new()
	_shout_back.color = Color(UiKit.NIGHT, 0.55)
	_shout_back.set_anchors_preset(Control.PRESET_FULL_RECT)
	_shout_back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_shout_back.visible = false
	_root.add_child(_shout_back)
	_shout = UiKit.label(_root, "", Rect2(0, 190, 1920, 500), 380, UiKit.GOLD, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_CENTER)
	_shout.add_theme_constant_override("outline_size", 50)
	_shout.add_theme_color_override("font_outline_color", UiKit.NIGHT)
	_shout.visible = false
	_toast = UiKit.label(_root, "", Rect2(460, 832, 1000, 70), 36, UiKit.INK, UiKit.body(900), HORIZONTAL_ALIGNMENT_CENTER)
	_toast.add_theme_stylebox_override("normal", UiKit.box(UiKit.GOLD, 20))
	_toast.visible = false


## Mute and Quick test sit on the hint line, right of the hints.
func _build_tools() -> void:
	_quick = UiKit.button(_root, "", Rect2(1476, 1044, 200, 32), UiKit.NIGHT, Color.WHITE, 19)
	_quick.pressed.connect(func() -> void: GameManager.set_quick_test(not GameManager.quick_test))
	_mute = UiKit.button(_root, "", Rect2(1688, 1044, 164, 32), UiKit.NIGHT, Color.WHITE, 19)
	_mute.pressed.connect(Sfx.toggle_mute)
	for b: Button in [_quick, _mute]:
		UiKit.slim(b)
	_label_tools()


func _label_tools() -> void:
	_mute.text = "Sound: off" if Sfx.muted else "Sound: on"
	_quick.text = "Stop test" if GameManager.quick_test else "Quick test"


# ---------------------------------------------------------------- state
func _on_state(state: GameManager.State) -> void:
	var S := GameManager.State
	_title.visible = state == S.TITLE
	_toast.hide()
	if state == S.SETUP_PLAYERS and _setup == null:
		_setup = SetupPanel.new()
		_root.add_child(_setup)
		_root.move_child(_setup, _title.get_index() + 1)
	elif state != S.SETUP_PLAYERS and _setup:
		_setup.queue_free()
		_setup = null
	_cards.visible = state not in [S.TITLE, S.SETUP_PLAYERS, S.INTRO, S.GAME_OVER]
	_banner.visible = state in [S.ROLL_AND_MOVE, S.NEXT_TURN]
	_quick.visible = state == S.TITLE or GameManager.quick_test # not during a real match, where a stray click would matter
	_mute.visible = state != S.SETUP_PLAYERS
	_results.visible = false
	_show_hint()
	match state:
		S.ROUND_QUIZ:
			stop_shout()
			if GameManager.is_final_round():
				_show_toast("Final round! Two dice for every right answer")
				Sfx.play("church_bell")
		S.HOST_INPUT_LOCK:
			if not GameManager.all_answered():
				_countdown()
		S.REVEAL_ANSWER:
			stop_shout()
			Sfx.play("reveal")
			var right := GameManager.right_answers()
			Sfx.play("cheer_big" if right >= 4 else ("cheer_small" if right > 0 else "aww"), 1.0, -4.0)
		S.ROLL_AND_MOVE:
			_say("Double dice!" if MatchRules.dice_count(GameManager.is_final_round(), GameManager.news) == 2 else "Here we go!")
		S.NEXT_TURN:
			_say(_leader_line())
		S.GAME_OVER:
			_results.open()


## A click for each answer as it goes in. Undo brings back all five at once, and stays quiet.
func _hear_answers() -> void:
	var now := GameManager.teams.filter(func(t: TeamState) -> bool: return t.pick != TeamState.NO_PICK).size()
	if now == _answers + 1 and GameManager.state == GameManager.State.HOST_INPUT_LOCK:
		Sfx.play("ui_lock", 0.94 + now * 0.05)
	_answers = now


func _show_hint() -> void:
	_hint.text = HINTS.get(GameManager.state, "")
	if GameManager.is_waiting():
		match GameManager.beat.kind:
			"camera":
				_hint.text = "Y: they did it     N: not quite     U: undo this round"
			"scavenger":
				_hint.text = "Press the winning team's number, 1 to 5     N: nobody found it"
			_:
				_hint.text = "Press a team's number, 1 to 5, or click its card     U: undo this round"
	elif GameManager.state == GameManager.State.NEWS_FLASH and GameManager.beat:
		_hint.text = "Space: speed up"


func _say(text: String) -> void:
	_banner_text.text = text
	_banner.size.x = 68 + UiKit.DISPLAY.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 50).x


func _leader_line() -> String:
	var best := MatchRules.ranking(GameManager.graph, GameManager.teams)
	var lead := GameManager.teams[best[0]]
	if lead.tile == GameManager.graph.finish_id:
		return "%s made it to the workshop!" % lead.name
	var left := GameManager.graph.steps_to_finish(lead.tile)
	var level := best.filter(func(i: int) -> bool:
		return GameManager.graph.steps_to_finish(GameManager.teams[i].tile) == left)
	if level.size() > 1:
		return "%s are neck and neck" % " and ".join(level.map(func(i: int) -> String: return GameManager.teams[i].name))
	return "%s in the lead, %d to go" % [lead.name, left]


func _countdown() -> void:
	stop_shout()
	_shout_back.visible = true
	_shout_tween = create_tween()
	for word: String in ["3", "2", "1"]:
		_shout_tween.tween_callback(_shout_word.bind(word, 380))
		_shout_tween.tween_callback(Sfx.play.bind("count_tick"))
		_shout_tween.tween_interval(0.8)
	_shout_tween.tween_callback(_shout_word.bind("SHOW!", 300))
	_shout_tween.tween_callback(Sfx.play.bind("count_go"))
	_shout_tween.tween_interval(1.3)
	_shout_tween.tween_callback(stop_shout)


## One big word in the middle of the screen. An empty word clears it.
func _shout_word(word: String, font_size := 300) -> void:
	_shout.visible = not word.is_empty()
	_shout.text = word
	_shout.position.y = 0.0 if GameManager.state == GameManager.State.INTRO else 190.0 # keep off the great tree
	_shout.add_theme_font_size_override("font_size", font_size)
	_shout.pivot_offset = _shout.size / 2
	_shout.scale = Vector2.ONE * 1.35
	create_tween().tween_property(_shout, "scale", Vector2.ONE, 0.18)


func stop_shout() -> void:
	if _shout_tween:
		_shout_tween.kill()
	_shout.visible = false
	_shout_back.visible = false


func _show_toast(text: String) -> void:
	_toast.text = text
	_toast.visible = true
	if _toast_tween:
		_toast_tween.kill()
	_toast_tween = create_tween()
	_toast_tween.tween_interval(2.6)
	_toast_tween.tween_callback(_toast.hide)


# ---------------------------------------------------------------- host keys
func _unhandled_key_input(event: InputEvent) -> void:
	var e := event as InputEventKey
	if not e.pressed or e.echo or e.ctrl_pressed or e.alt_pressed:
		return
	var state := GameManager.state
	var S := GameManager.State
	if e.keycode == KEY_F11:
		var full := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if full else DisplayServer.WINDOW_MODE_FULLSCREEN)
	elif e.keycode == KEY_F9:
		GameManager.set_quick_test(not GameManager.quick_test)
	elif e.keycode == KEY_M:
		Sfx.toggle_mute()
	elif state in [S.TITLE, S.SETUP_PLAYERS, S.GAME_OVER]:
		return
	elif GameManager.is_waiting() and _choose_for_event(e):
		pass
	elif e.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]:
		GameManager.advance()
	elif state == S.HOST_INPUT_LOCK and _choice_of(e, 4) >= 0:
		GameManager.type_answer(_choice_of(e, 4))
	elif state == S.HOST_INPUT_LOCK and e.keycode in [KEY_X, KEY_0, KEY_KP_0]:
		GameManager.type_answer(TeamState.NO_ANSWER)
	elif state == S.CHOOSE_PATH and _choice_of(e, 2) >= 0:
		GameManager.choose_route(GameManager.cursor, _choice_of(e, 2))
	elif e.keycode in [KEY_BACKSPACE, KEY_U]:
		GameManager.undo()
	elif e.keycode in [KEY_LEFT, KEY_RIGHT]:
		var step := 1 if e.keycode == KEY_RIGHT else -1
		GameManager.select_team(posmod(maxi(GameManager.cursor, 0) + step, GameManager.teams.size()))
	elif e.keycode == KEY_T:
		GameManager.toggle_timer()
	elif e.keycode == KEY_N:
		GameManager.swap_question()
	else:
		return
	get_viewport().set_input_as_handled()


## Y or N judges a dare. 1 to 5 picks a team. Returns false for any other key.
func _choose_for_event(e: InputEventKey) -> bool:
	if GameManager.beat.ask == Beat.Ask.JUDGE:
		if e.keycode not in [KEY_Y, KEY_N]:
			return false
		GameManager.choose(1 if e.keycode == KEY_Y else 0)
		return true
	if e.keycode == KEY_N and GameManager.beat.kind == "scavenger":
		GameManager.choose(-1)
		return true
	for first: int in [KEY_1, KEY_KP_1]:
		if e.keycode >= first and e.keycode < first + GameManager.teams.size():
			GameManager.choose(e.keycode - first)
			return true
	return false


## A to D, 1 to 4 or the number pad, as 0 to 3. Returns -1 for any other key.
func _choice_of(e: InputEventKey, count: int) -> int:
	for first: int in [KEY_A, KEY_1, KEY_KP_1]:
		if e.keycode >= first and e.keycode < first + count:
			return e.keycode - first
	return -1
