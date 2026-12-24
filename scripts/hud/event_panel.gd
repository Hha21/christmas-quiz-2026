class_name EventPanel
extends Control
## The card at the top of the screen that says what is happening, and asks the host to choose.

var _card: Panel
var _strip: Label
var _title: Label
var _text: Label
var _buttons: Control
var _clock: Label
var _spin: Tween
var _left := 0.0


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	_card = UiKit.panel(self, HudLayout.EVENT_CARD, UiKit.box(UiKit.CREAM, 30))
	var w := HudLayout.EVENT_CARD.size.x
	_title = UiKit.label(_card, "", Rect2(44, 14, w - 88, 72), 58, UiKit.BERRY, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_CENTER)
	_text = UiKit.label(_card, "", Rect2(44, 84, w - 88, 96), 40, UiKit.INK, UiKit.body(900), HORIZONTAL_ALIGNMENT_CENTER)
	_strip = UiKit.label(self, "News flash", Rect2(790, 14, 340, 50), 32, UiKit.INK, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_CENTER)
	_strip.add_theme_stylebox_override("normal", UiKit.box(UiKit.GOLD, 14))
	_buttons = Control.new()
	_buttons.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_buttons)
	_clock = UiKit.label(self, "", Rect2(1610, 60, 160, 140), 110, UiKit.GOLD, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_CENTER)
	_clock.add_theme_constant_override("outline_size", 24)
	_clock.add_theme_color_override("font_outline_color", UiKit.NIGHT)
	hide()
	GameManager.state_changed.connect(_on_state)
	GameManager.beat_started.connect(_on_beat)
	GameManager.beat_resolved.connect(func(_b: Beat) -> void: _clear_choice())
	GameManager.caption.connect(_say)
	GameManager.reel.connect(_reel)


func _process(delta: float) -> void:
	if _left > 0.0 and GameManager.is_waiting():
		_left = maxf(0.0, _left - delta)
		_clock.text = "%d" % ceili(_left) if _left > 0.0 else ""
		if _left == 0.0:
			Sfx.play("count_go")


func _on_state(state: GameManager.State) -> void:
	var S := GameManager.State
	visible = state in [S.OBSTACLE_EFFECT, S.NEWS_FLASH]
	if state != S.OBSTACLE_EFFECT:
		_clear_choice()
	if state == S.NEWS_FLASH:
		_open(EventWords.TITLES[GameManager.news], GameManager.news in ["hijack", "raid"], true)
		var b := Beat.new()
		b.kind = GameManager.news
		if not Events.is_instant(GameManager.news):
			_say(EventWords.opening(b))


func _on_beat(b: Beat) -> void:
	_open(EventWords.TITLES[b.kind], b.kind in ["humbug", "raid"], b.team < 0)
	_say(EventWords.opening(b))
	_clear_choice()
	match b.ask:
		Beat.Ask.TEAM:
			_ask_team(b)
		Beat.Ask.JUDGE:
			_left = float(b.words.get("seconds", 20))
			_add_button("They did it! (Y)", Rect2(560, 244, 390, 84), UiKit.RIGHT, Color.WHITE, 1)
			_add_button("Not quite (N)", Rect2(970, 244, 390, 84), UiKit.INK, Color.WHITE, 0)


func _open(title: String, baron: bool, news: bool) -> void:
	_card.add_theme_stylebox_override("panel", UiKit.box(UiKit.PLUM if baron else UiKit.CREAM, 30, 6 if baron else 0, UiKit.CREAM))
	_title.add_theme_color_override("font_color", UiKit.GOLD if baron else UiKit.BERRY)
	_text.add_theme_color_override("font_color", Color.WHITE if baron else UiKit.INK)
	_title.text = title
	_strip.visible = news
	_card.position.y = HudLayout.EVENT_CARD.position.y + (18.0 if news else 0.0)
	_card.pivot_offset = _card.size / 2
	_card.scale = Vector2(0.7, 0.7)
	create_tween().tween_property(_card, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _say(text: String) -> void:
	if _spin:
		_spin.kill()
	UiKit.fit(_text, text, 42, 26)


## Whirls through the words, slowing down until it stops on the chosen one.
func _reel(words: PackedStringArray, stop: int, secs: float) -> void:
	if _spin:
		_spin.kill()
	_spin = create_tween()
	var turns := words.size() * 3 + stop
	_spin.tween_method(func(k: float) -> void:
		var at := int(k)
		var word := words[at % words.size()]
		if _text.text != word:
			_text.text = word
			_text.add_theme_font_size_override("font_size", 54)
			Sfx.play("wheel_tick"), 0.0, float(turns) + 0.4, secs).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func _ask_team(b: Beat) -> void:
	var w := 200.0
	var nobody := b.kind == "scavenger"
	var x := 960.0 - (b.options.size() * (w + 16) - 16 + (246 if nobody else 0)) / 2
	for team in b.options:
		var token := GameManager.teams[team].token
		var btn := _add_button("%d  %s" % [team + 1, GameManager.teams[team].name], Rect2(x, 244, w, 84), GameManager.color_of(team), UiKit.ink_on(token), team)
		var wide := UiKit.DISPLAY.get_string_size(btn.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 36).x
		btn.add_theme_font_size_override("font_size", int(36.0 * minf(1.0, (w - 44.0) / wide))) # long names must not overlap
		btn.size = Vector2(w, 84)
		x += w + 16
	if nobody:
		_add_button("Nobody (N)", Rect2(x, 244, 230, 84), UiKit.INK, Color.WHITE, -1)


func _add_button(text: String, rect: Rect2, bg: Color, fg: Color, value: int) -> Button:
	var b := UiKit.button(_buttons, text, rect, bg, fg, 36)
	b.pressed.connect(GameManager.choose.bind(value))
	return b


func _clear_choice() -> void:
	_left = 0.0
	_clock.text = ""
	for b in _buttons.get_children():
		b.queue_free()
