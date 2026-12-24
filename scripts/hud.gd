class_name Hud
extends CanvasLayer
## Puts the screens together, reads the host's keys, and shows banners and hints.

const HINTS := {
	GameManager.State.ROUND_QUIZ: "Space: call for answers     T: pause timer     N: swap question     M: mute",
	GameManager.State.HOST_INPUT_LOCK: "Type A to D for each team, X for no answer     Backspace: undo     Enter: reveal",
	GameManager.State.REVEAL_ANSWER: "Space: roll the dice     U: fix an answer",
	GameManager.State.CHOOSE_PATH: "Type A or B for each team     Space: roll the dice     U: fix an answer",
	GameManager.State.NEXT_TURN: "Space: carry on     U: undo this round",
}

var _root: Control
var _title: Control
var _setup: SetupPanel
var _cards: Control
var _results: Control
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


func _ready() -> void:
	_root = Control.new()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	_cards = _layer()
	for i in GameManager.teams.size():
		_cards.add_child(TeamCard.new(i))
	_hint = UiKit.label(_cards, "", Rect2(HudLayout.SIDE, 1030, 1784, 40), 25, Color.WHITE, UiKit.body(800))
	_hint.add_theme_constant_override("outline_size", 8)
	_hint.add_theme_color_override("font_outline_color", UiKit.NIGHT)
	_banner = UiKit.panel(_root, Rect2(68, 44, 900, 96), UiKit.box(UiKit.CREAM, 26))
	_banner_text = UiKit.label(_banner, "", Rect2(34, 0, 840, 96), 50, UiKit.INK, UiKit.DISPLAY)
	_banner_text.autowrap_mode = TextServer.AUTOWRAP_OFF
	_root.add_child(QuizPanel.new())
	_root.add_child(RoutePanel.new())
	_build_title()
	_results = _layer()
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
	_toast = UiKit.label(_root, "", Rect2(460, 742, 1000, 70), 36, UiKit.INK, UiKit.body(900), HORIZONTAL_ALIGNMENT_CENTER)
	_toast.add_theme_stylebox_override("normal", UiKit.box(UiKit.GOLD, 20))
	_toast.visible = false
	_build_tools()
	GameManager.state_changed.connect(_on_state)
	GameManager.toast.connect(_show_toast)
	GameManager.quick_test_changed.connect(func(_on: bool) -> void: _label_tools())
	Sfx.muted_changed.connect(func(_m: bool) -> void: _label_tools())
	_on_state(GameManager.state)


func _layer() -> Control:
	var c := Control.new()
	c.set_anchors_preset(Control.PRESET_FULL_RECT)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(c)
	return c


## Mute and Quick test sit on the hint line, right of the hints.
func _build_tools() -> void:
	_quick = UiKit.button(_root, "", Rect2(1430, 1030, 230, 40), UiKit.NIGHT, Color.WHITE, 22)
	_quick.pressed.connect(func() -> void: GameManager.set_quick_test(not GameManager.quick_test))
	_mute = UiKit.button(_root, "", Rect2(1672, 1030, 180, 40), UiKit.NIGHT, Color.WHITE, 22)
	_mute.pressed.connect(Sfx.toggle_mute)
	_label_tools()


func _label_tools() -> void:
	_mute.text = "Sound: off" if Sfx.muted else "Sound: on"
	_quick.text = "Stop test" if GameManager.quick_test else "Quick test"


func _build_title() -> void:
	_title = _layer()
	UiKit.panel(_title, Rect2(68, 130, 800, 730), UiKit.box(UiKit.CREAM, 34))
	UiKit.label(_title, "Festive\nTrail", Rect2(130, 142, 700, 390), 160, UiKit.BERRY, UiKit.DISPLAY)
	UiKit.label(_title, "Answer questions, roll the dice, and be first up the mountain to Santa's workshop.",
		Rect2(130, 512, 680, 156), 34, UiKit.INK)
	UiKit.button(_title, "New game", Rect2(130, 684, 330, 96), UiKit.BERRY, Color.WHITE, 46).pressed.connect(GameManager.open_setup)
	if GameManager.has_autosave():
		UiKit.button(_title, "Carry on last game", Rect2(480, 684, 340, 96), UiKit.INK, Color.WHITE, 32).pressed.connect(GameManager.resume_match)
	UiKit.label(_title, "F11: full screen", Rect2(130, 794, 600, 44), 26, UiKit.MUTED)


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
	_cards.visible = state not in [S.TITLE, S.SETUP_PLAYERS, S.GAME_OVER]
	_hint.text = HINTS.get(state, "")
	_banner.visible = state in [S.ROLL_AND_MOVE, S.OBSTACLE_EFFECT, S.NEXT_TURN]
	_quick.visible = state != S.SETUP_PLAYERS
	_mute.visible = state != S.SETUP_PLAYERS
	match state:
		S.ROUND_QUIZ:
			_stop_shout()
			if GameManager.is_final_round():
				_show_toast("Final round! Two dice for every right answer")
		S.HOST_INPUT_LOCK:
			if not GameManager.all_answered():
				_countdown()
		S.REVEAL_ANSWER:
			_stop_shout()
			Sfx.play("reveal")
		S.ROLL_AND_MOVE:
			_say("Double dice!" if GameManager.is_final_round() else "Here we go!")
		S.OBSTACLE_EFFECT:
			_say("Watch your step...")
		S.NEXT_TURN:
			_say(_leader_line())
		S.GAME_OVER:
			_show_results()
	if state != S.GAME_OVER:
		_results.visible = false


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
	_stop_shout()
	_shout.visible = true
	_shout_back.visible = true
	_shout_tween = create_tween()
	for word: String in ["3", "2", "1"]:
		_shout_tween.tween_callback(_shout_word.bind(word, 380))
		_shout_tween.tween_interval(0.8)
	_shout_tween.tween_callback(_shout_word.bind("SHOW!", 300))
	_shout_tween.tween_interval(1.3)
	_shout_tween.tween_callback(_stop_shout)


func _shout_word(word: String, size: int) -> void:
	_shout.text = word
	_shout.add_theme_font_size_override("font_size", size)
	Sfx.play("lock" if word == "SHOW!" else "tick")


func _stop_shout() -> void:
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


func _show_results() -> void:
	for c in _results.get_children():
		c.queue_free()
	_results.visible = true
	Sfx.play("win")
	var teams := GameManager.teams
	var order := MatchRules.ranking(GameManager.graph, teams)
	var won := MatchRules.winners(GameManager.graph, teams)
	UiKit.panel(_results, Rect2(68, 60, 1784, 940), UiKit.box(UiKit.CREAM, 34))
	var title := "It's a tie!" if won.size() > 1 else "%s wins!" % teams[won[0]].name
	UiKit.fit(UiKit.label(_results, "", Rect2(130, 84, 760, 150), 110, UiKit.BERRY, UiKit.DISPLAY), title, 110, 60)
	var w := minf(480.0, 740.0 / won.size())
	for k in won.size():
		UiKit.icon(_results, teams[won[k]].token, Rect2(130 + (740 - w * won.size()) / 2 + k * w, 250 + (480 - w) / 2, w, w))
	var names := " and ".join(won.map(func(i: int) -> String: return "%s (%s)" % [teams[i].name, teams[i].place]))
	UiKit.fit(UiKit.label(_results, "", Rect2(130, 736, 740, 90), 42, UiKit.INK, null, HORIZONTAL_ALIGNMENT_CENTER), names, 42, 26)
	UiKit.button(_results, "Play again", Rect2(130, 856, 360, 96), UiKit.BERRY, Color.WHITE, 46).pressed.connect(GameManager.open_setup)
	UiKit.button(_results, "Quit", Rect2(510, 856, 200, 96), UiKit.INK, Color.WHITE, 46).pressed.connect(get_tree().quit)
	for r in order.size():
		var t := teams[order[r]]
		var y := 110.0 + r * 168
		var ink := UiKit.ink_on(t.token)
		UiKit.panel(_results, Rect2(940, y, 860, 150), UiKit.box(GameManager.color_of(order[r]), 24))
		var place := 1 if order[r] in won else r + 1
		UiKit.label(_results, UiKit.ordinal(place), Rect2(966, y, 130, 150), 58, ink, UiKit.DISPLAY)
		UiKit.panel(_results, Rect2(1096, y + 20, 110, 110), UiKit.box(UiKit.CREAM, 55))
		UiKit.icon(_results, t.token, Rect2(1100, y + 20, 102, 102))
		UiKit.label(_results, t.name, Rect2(1230, y + 10, 300, 74), 54, ink, UiKit.DISPLAY)
		UiKit.label(_results, t.place, Rect2(1230, y + 82, 300, 48), 32, ink)
		UiKit.label(_results, "%d correct" % t.correct, Rect2(1530, y + 14, 246, 66), 42, ink, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_RIGHT)
		UiKit.label(_results, TeamCard.to_go(t), Rect2(1530, y + 82, 246, 48), 32, ink, null, HORIZONTAL_ALIGNMENT_RIGHT)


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
	elif state in [S.TITLE, S.SETUP_PLAYERS, S.GAME_OVER]:
		return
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
	elif e.keycode == KEY_M:
		Sfx.toggle_mute()
	else:
		return
	get_viewport().set_input_as_handled()


## A to D, 1 to 4 or the number pad, as 0 to 3. Returns -1 for any other key.
func _choice_of(e: InputEventKey, count: int) -> int:
	for first: int in [KEY_A, KEY_1, KEY_KP_1]:
		if e.keycode >= first and e.keycode < first + count:
			return e.keycode - first
	return -1
