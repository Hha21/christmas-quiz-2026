class_name SetupPanel
extends Control
## Team names, tokens and match settings.

const LEVELS: Array[float] = [0.0, 0.25, 0.5, 0.8, 1.0]
const LEVEL_NAMES: PackedStringArray = ["Off", "Quiet", "Medium", "Loud", "Loudest"]

var _icons: Array[TextureRect] = []
var _rows: Array[Panel] = []


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	UiKit.panel(self, Rect2(230, 36, 1460, 1008), UiKit.box(UiKit.CREAM, 30))
	UiKit.label(self, "Who's playing?", Rect2(290, 52, 700, 76), 62, UiKit.BERRY, UiKit.DISPLAY)
	UiKit.label(self, "Click a token to swap it.", Rect2(1010, 62, 620, 60), 30, UiKit.MUTED, null, HORIZONTAL_ALIGNMENT_RIGHT)
	for i in 5:
		_add_team(i, 138.0 + i * 100)
	var x := [290.0, 630.0, 970.0, 1310.0]
	var on_off := func(v: bool) -> String: return "On" if v else "Off"
	var volume := func(v: float) -> String: return LEVEL_NAMES[maxi(LEVELS.find(v), 0)]
	_choice("Rounds", Vector2(x[0], 652), "rounds", [6, 8, 10, 12, 15], func(v: int) -> String: return "%d rounds" % v)
	_choice("Time to answer", Vector2(x[1], 652), "timer", [0, 20, 30, 45, 60], func(v: int) -> String: return "%d seconds" % v if v else "No timer")
	_choice("Surprises", Vector2(x[2], 652), "mayhem", [0, 1, 2], func(v: int) -> String: return Settings.MAYHEM_NAMES[v])
	_choice("Camera dares", Vector2(x[3], 652), "cameras", [true, false], on_off)
	_choice("Music", Vector2(x[0], 772), "music", LEVELS, volume)
	_choice("Sounds", Vector2(x[1], 772), "sound", LEVELS, volume)
	_choice("Picture", Vector2(x[2], 772), "graphics", [0, 1], func(v: int) -> String: return Settings.GRAPHICS_NAMES[v])
	UiKit.button(self, "Start the game", Rect2(290, 908, 660, 104), UiKit.BERRY, Color.WHITE, 52).pressed.connect(GameManager.start_match)
	_paint()


func _add_team(i: int, y: float) -> void:
	var t := GameManager.teams[i]
	_rows.append(UiKit.panel(self, Rect2(290, y, 1340, 90), StyleBoxEmpty.new()))
	UiKit.panel(self, Rect2(302, y + 3, 84, 84), UiKit.box(UiKit.CREAM, 42))
	_icons.append(UiKit.icon(self, i, Rect2(304, y + 5, 80, 80)))
	var swap := UiKit.button(self, "", Rect2(300, y, 92, 90), Color(1, 1, 1, 0), UiKit.INK)
	swap.tooltip_text = "Swap token"
	swap.pressed.connect(_swap_token.bind(i))
	_field(t.name, "Team name", Rect2(410, y + 12, 380, 66), 12, func(v: String) -> void: t.name = v)
	_field(t.place, "Where from", Rect2(810, y + 12, 420, 66), 14, func(v: String) -> void: t.place = v)
	var ai := UiKit.button(self, "", Rect2(1250, y + 12, 360, 66), UiKit.CREAM, UiKit.INK, 28)
	var show_ai := func() -> void: ai.text = "Computer plays" if t.is_ai else "Real people"
	show_ai.call()
	ai.pressed.connect(func() -> void:
		t.is_ai = not t.is_ai
		show_ai.call())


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


## A button that steps through the values of one setting.
func _choice(title: String, at: Vector2, key: String, values: Array, show: Callable) -> void:
	UiKit.label(self, title, Rect2(at - Vector2(0, 6), Vector2(320, 42)), 26, UiKit.MUTED, UiKit.body(900))
	var b := UiKit.button(self, show.call(Settings.get(key)), Rect2(at + Vector2(0, 36), Vector2(320, 66)), UiKit.INK, Color.WHITE, 32)
	b.pressed.connect(func() -> void:
		var v: Variant = values[(values.find(Settings.get(key)) + 1) % values.size()]
		Settings.put(key, v)
		b.text = show.call(v)
		Sfx.play("ui_click"))


func _swap_token(i: int) -> void:
	var mine := GameManager.teams[i].token
	var want := (mine + 1) % GameManager.tokens.size()
	for t in GameManager.teams:
		if t.token == want:
			t.token = mine
			break
	GameManager.teams[i].token = want
	Sfx.play("ui_click")
	_paint()


func _paint() -> void:
	for i in 5:
		_icons[i].texture = UiKit.token_icon(GameManager.teams[i].token)
		_rows[i].add_theme_stylebox_override("panel", UiKit.box(GameManager.color_of(i), 20))
