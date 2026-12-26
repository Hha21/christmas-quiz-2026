class_name Hud
extends CanvasLayer
## Puts the screens together, reads the host's keys, and shows banners and hints.

## The main button, which does the same as Space.
const NEXT := {
	GameManager.State.INTRO: "Skip",
	GameManager.State.NEWS_FLASH: "On to the question",
	GameManager.State.ROUND_QUIZ: "Call for answers",
	GameManager.State.HOST_INPUT_LOCK: "Reveal",
	GameManager.State.REVEAL_ANSWER: "Roll the dice",
	GameManager.State.CHOOSE_PATH: "Roll the dice",
	GameManager.State.NEXT_TURN: "Carry on",
}
## Smaller buttons along the bottom edge, and the key that does the same.
const EXTRAS := {
	GameManager.State.ROUND_QUIZ: {KEY_T: "T: pause timer", KEY_N: "N: swap question"},
	GameManager.State.HOST_INPUT_LOCK: {KEY_X: "X: no answer", KEY_BACKSPACE: "Backspace: undo"},
	GameManager.State.REVEAL_ANSWER: {KEY_U: "U: fix an answer"},
	GameManager.State.CHOOSE_PATH: {KEY_U: "U: fix an answer"},
	GameManager.State.ROLL_AND_MOVE: {KEY_SPACE: "Space: speed up", KEY_U: "U: undo this round"},
	GameManager.State.OBSTACLE_EFFECT: {KEY_SPACE: "Space: speed up", KEY_U: "U: undo this round"},
	GameManager.State.NEXT_TURN: {KEY_U: "U: undo this round"},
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
var _next: Button
var _extras: Control
var _shout: Label
var _shout_back: ColorRect
var _toast: Label
var _shout_tween: Tween
var _toast_tween: Tween
var _mute: Button
var _quick: Button
var _full: Button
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
	_deal_cards()
	_hint = UiKit.label(_root, "", Rect2(HudLayout.SIDE, 1042, 1200, 36), 24, Color.WHITE, UiKit.body(800))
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
	GameManager.match_started.connect(_deal_cards)
	GameManager.state_changed.connect(_on_state)
	GameManager.beat_started.connect(func(_b: Beat) -> void: _show_hint())
	GameManager.beat_resolved.connect(func(_b: Beat) -> void: _show_hint())
	GameManager.teams_changed.connect(_hear_answers)
	GameManager.teams_changed.connect(_show_hint)
	GameManager.toast.connect(_show_toast)
	GameManager.quick_test_changed.connect(func(_on: bool) -> void: _label_tools())
	GameManager.shout.connect(_shout_word)
	Sfx.muted_changed.connect(func(_m: bool) -> void: _label_tools())
	_on_state(GameManager.state)


## One card for each team. Teams can come and go between matches.
func _deal_cards() -> void:
	for c in _cards.get_children():
		if c is TeamCard:
			c.free()
	for i in GameManager.teams.size():
		_cards.add_child(TeamCard.new(i, stage))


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


## The main button sits above the cards. Everything else shares the line below them.
func _build_tools() -> void:
	_next = UiKit.button(_root, "", Rect2(1512, 846, 340, 66), UiKit.BERRY, Color.WHITE, 34)
	_next.pressed.connect(_do_key.bind(KEY_SPACE))
	_extras = Control.new()
	_extras.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_extras)
	_full = UiKit.button(_root, "Full screen", Rect2(1512, 1044, 164, 32), UiKit.NIGHT, Color.WHITE, 19)
	_full.pressed.connect(_do_key.bind(KEY_F11))
	_quick = UiKit.button(_root, "", Rect2(1300, 1044, 200, 32), UiKit.NIGHT, Color.WHITE, 19)
	_quick.pressed.connect(func() -> void: GameManager.set_quick_test(not GameManager.quick_test))
	_mute = UiKit.button(_root, "", Rect2(1688, 1044, 164, 32), UiKit.NIGHT, Color.WHITE, 19)
	_mute.pressed.connect(Sfx.toggle_mute)
	for b: Button in [_quick, _mute, _full]:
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
	_quick.visible = (state == S.TITLE and not OS.has_feature("web")) or GameManager.quick_test # not during a real match, where a stray click would matter
	_mute.visible = state != S.SETUP_PLAYERS
	_full.visible = state != S.SETUP_PLAYERS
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
			Sfx.play("cheer_big" if right >= ceili(GameManager.teams.size() * 0.8) else ("cheer_small" if right > 0 else "aww"), 1.0, -4.0)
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
	var state := GameManager.state
	var S := GameManager.State
	var asking := GameManager.is_waiting()
	_next.visible = NEXT.has(state) and GameManager.beat == null and (state != S.HOST_INPUT_LOCK or GameManager.all_answered())
	_next.text = NEXT.get(state, "")
	_next.size.x = 340.0
	var extras: Dictionary = EXTRAS.get(state, {}).duplicate()
	_hint.text = ""
	if asking:
		extras.erase(KEY_SPACE)
		if GameManager.beat.ask == Beat.Ask.TEAM:
			_hint.text = "Click a team, or press its number"
	elif state == S.NEWS_FLASH and GameManager.beat:
		extras[KEY_SPACE] = "Space: speed up"
	elif state == S.HOST_INPUT_LOCK and GameManager.cursor >= 0:
		_hint.text = "Click an answer for %s, or type A to D" % GameManager.teams[GameManager.cursor].name
	elif state == S.ROUND_QUIZ and GameManager.timer_seconds <= 0.0:
		extras.erase(KEY_T)
	_lay_out_extras(extras)


func _lay_out_extras(extras: Dictionary) -> void:
	for old in _extras.get_children():
		old.queue_free()
	var x := HudLayout.SIDE
	if _hint.text:
		x += UiKit.body(800).get_string_size(_hint.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 24).x + 28
	for key: Key in extras:
		var wide := UiKit.DISPLAY.get_string_size(extras[key], HORIZONTAL_ALIGNMENT_LEFT, -1, 19).x + 44
		var b := UiKit.button(_extras, extras[key], Rect2(x, 1044, wide, 32), UiKit.NIGHT, Color.WHITE, 19)
		UiKit.slim(b)
		b.pressed.connect(_do_key.bind(key))
		x += wide + 12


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
	if e.pressed and not e.echo and not e.ctrl_pressed and not e.alt_pressed and _do_key(e.keycode):
		get_viewport().set_input_as_handled()


## What a key does, whether it was typed or its button was clicked. Returns false if it does nothing now.
func _do_key(key: Key) -> bool:
	var state := GameManager.state
	var S := GameManager.State
	if key == KEY_F11:
		var full := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if full else DisplayServer.WINDOW_MODE_FULLSCREEN)
	elif key == KEY_F9:
		GameManager.set_quick_test(not GameManager.quick_test)
	elif key == KEY_M:
		Sfx.toggle_mute()
	elif state in [S.TITLE, S.SETUP_PLAYERS, S.GAME_OVER]:
		return false
	elif GameManager.is_waiting() and _choose_for_event(key):
		pass
	elif key in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]:
		GameManager.advance()
	elif state == S.HOST_INPUT_LOCK and _choice_of(key, 4) >= 0:
		GameManager.type_answer(_choice_of(key, 4))
	elif state == S.HOST_INPUT_LOCK and key in [KEY_X, KEY_0, KEY_KP_0]:
		GameManager.type_answer(TeamState.NO_ANSWER)
	elif state == S.CHOOSE_PATH and _choice_of(key, 2) >= 0:
		GameManager.choose_route(GameManager.cursor, _choice_of(key, 2))
	elif key in [KEY_BACKSPACE, KEY_U]:
		GameManager.undo()
	elif key in [KEY_LEFT, KEY_RIGHT]:
		var step := 1 if key == KEY_RIGHT else -1
		GameManager.select_team(posmod(maxi(GameManager.cursor, 0) + step, GameManager.teams.size()))
	elif key == KEY_T:
		GameManager.toggle_timer()
	elif key == KEY_N:
		GameManager.swap_question()
	else:
		return false
	return true


## Y or N judges a dare. A number picks a team. Returns false for any other key.
func _choose_for_event(key: Key) -> bool:
	if GameManager.beat.ask == Beat.Ask.JUDGE:
		if key not in [KEY_Y, KEY_N]:
			return false
		GameManager.choose(1 if key == KEY_Y else 0)
		return true
	if key == KEY_N and GameManager.beat.kind == "scavenger":
		GameManager.choose(-1)
		return true
	for first: int in [KEY_1, KEY_KP_1]:
		if key >= first and key < first + GameManager.teams.size():
			GameManager.choose(key - first)
			return true
	return false


## A to D, 1 to 4 or the number pad, as 0 to 3. Returns -1 for any other key.
func _choice_of(key: Key, count: int) -> int:
	for first: int in [KEY_A, KEY_1, KEY_KP_1]:
		if key >= first and key < first + count:
			return key - first
	return -1
