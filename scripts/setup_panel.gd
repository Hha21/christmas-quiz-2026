class_name SetupPanel
extends Control
## Team names, tokens and match settings.

const ROUND_CHOICES: Array[int] = [6, 8, 10, 12, 15]
const TIMER_CHOICES: Array[int] = [0, 20, 30, 45, 60]

var _icons: Array[TextureRect] = []
var _rows: Array[Panel] = []


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	UiKit.panel(self, Rect2(230, 60, 1460, 960), UiKit.box(UiKit.CREAM, 30))
	UiKit.label(self, "Who's playing?", Rect2(290, 84, 800, 76), 62, UiKit.BERRY, UiKit.DISPLAY)
	UiKit.label(self, "Click a token to swap it.", Rect2(290, 152, 800, 44), 30, UiKit.MUTED)
	for i in 5:
		var y := 212.0 + i * 108
		_rows.append(UiKit.panel(self, Rect2(290, y, 1340, 94), StyleBoxEmpty.new()))
		_icons.append(UiKit.icon(self, i, Rect2(304, y + 5, 84, 84)))
		var swap := UiKit.button(self, "", Rect2(300, y, 92, 94), Color(1, 1, 1, 0), UiKit.INK)
		swap.tooltip_text = "Swap token"
		swap.pressed.connect(_swap_token.bind(i))
		var t := GameManager.teams[i]
		_field(t.name, "Team name", Rect2(410, y + 13, 380, 68), 12, func(v: String) -> void: t.name = v)
		_field(t.place, "Where from", Rect2(810, y + 13, 420, 68), 14, func(v: String) -> void: t.place = v)
		var ai := UiKit.button(self, "", Rect2(1250, y + 13, 360, 68), UiKit.CREAM, UiKit.INK, 28)
		var show_ai := func() -> void: ai.text = "Computer plays" if t.is_ai else "Real people"
		show_ai.call()
		ai.pressed.connect(func() -> void:
			t.is_ai = not t.is_ai
			show_ai.call())
	_choice("Rounds", Rect2(290, 776, 400, 70), ROUND_CHOICES, GameManager.total_rounds,
		func(v: int) -> String: return "%d rounds" % v, func(v: int) -> void: GameManager.total_rounds = v)
	_choice("Timer", Rect2(710, 776, 400, 70), TIMER_CHOICES, int(GameManager.timer_seconds),
		func(v: int) -> String: return "%d seconds" % v if v else "No timer", func(v: int) -> void: GameManager.timer_seconds = v)
	UiKit.label(self, "Click to change", Rect2(1140, 776, 400, 70), 28, UiKit.MUTED)
	UiKit.button(self, "Start the game", Rect2(290, 880, 520, 96), UiKit.BERRY, Color.WHITE, 48).pressed.connect(GameManager.start_match)
	_paint()


func _field(text: String, hint: String, rect: Rect2, limit: int, changed: Callable) -> void:
	var e := LineEdit.new()
	e.text = text
	e.placeholder_text = hint
	e.max_length = limit
	e.position = rect.position
	e.size = rect.size
	e.add_theme_font_override("font", UiKit.body(900))
	e.add_theme_font_size_override("font_size", 36)
	e.add_theme_color_override("font_color", UiKit.INK)
	e.add_theme_color_override("caret_color", UiKit.INK)
	e.add_theme_stylebox_override("normal", UiKit.box(UiKit.PAPER, 12, 0, UiKit.INK, Vector4(18, 4, 18, 4)))
	e.add_theme_stylebox_override("focus", UiKit.box(UiKit.PAPER, 12, 4, UiKit.INK, Vector4(18, 4, 18, 4)))
	e.text_changed.connect(changed)
	add_child(e)


func _choice(_what: String, rect: Rect2, values: Array[int], now: int, show: Callable, changed: Callable) -> void:
	var b := UiKit.button(self, show.call(now), rect, UiKit.INK, Color.WHITE, 36)
	b.pressed.connect(func() -> void:
		var at := values.find(b.get_meta("value", now))
		var v := values[(at + 1) % values.size()]
		b.set_meta("value", v)
		b.text = show.call(v)
		changed.call(v))


func _swap_token(i: int) -> void:
	var mine := GameManager.teams[i].token
	var want := (mine + 1) % GameManager.tokens.size()
	for t in GameManager.teams:
		if t.token == want:
			t.token = mine
			break
	GameManager.teams[i].token = want
	_paint()


func _paint() -> void:
	for i in 5:
		_icons[i].texture = UiKit.token_icon(GameManager.teams[i].token)
		_rows[i].add_theme_stylebox_override("panel", UiKit.box(GameManager.color_of(i), 20))
