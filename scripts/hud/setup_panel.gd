class_name SetupPanel
extends Control
## Team names, tokens and match settings.

const LEVELS: Array[float] = [0.0, 0.25, 0.5, 0.8, 1.0]
const LEVEL_NAMES: PackedStringArray = ["Off", "Quiet", "Medium", "Loud", "Loudest"]

var _teams: Control


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	UiKit.panel(self, Rect2(230, 36, 1460, 1008), UiKit.box(UiKit.CREAM, 30))
	UiKit.label(self, "Who's playing?", Rect2(290, 52, 700, 76), 62, UiKit.BERRY, UiKit.DISPLAY)
	UiKit.label(self, "Click a token to swap it.", Rect2(1010, 62, 620, 60), 30, UiKit.MUTED, null, HORIZONTAL_ALIGNMENT_RIGHT)
	_teams = Control.new()
	_teams.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_teams)
	_list_teams()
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


## A row for each team, then a button for one more if there is a token left.
func _list_teams() -> void:
	for old in _teams.get_children():
		old.queue_free()
	var count := GameManager.teams.size()
	for i in count:
		_add_row(i, 138.0 + i * 100)
	if GameManager.can_add_team():
		var add := UiKit.button(_teams, "+  Add a team", Rect2(290, 138 + count * 100, 1340, 90), Color("#efe4cd"), UiKit.INK, 38)
		add.pressed.connect(func() -> void:
			GameManager.add_team()
			_changed())


func _changed() -> void:
	Sfx.play("ui_click")
	_list_teams()


func _add_row(i: int, y: float) -> void:
	var t := GameManager.teams[i]
	UiKit.panel(_teams, Rect2(290, y, 1340, 90), UiKit.box(GameManager.color_of(i), 20))
	UiKit.panel(_teams, Rect2(302, y + 3, 84, 84), UiKit.box(UiKit.CREAM, 42))
	UiKit.icon(_teams, t.token, Rect2(304, y + 5, 80, 80))
	var swap := UiKit.button(_teams, "", Rect2(300, y, 92, 90), Color(1, 1, 1, 0), UiKit.INK)
	swap.tooltip_text = "Swap token"
	swap.pressed.connect(_swap_token.bind(i))
	_field(t.name, "Team name", Rect2(410, y + 12, 380, 66), 12, func(v: String) -> void: t.name = v)
	_field(t.place, "Where from", Rect2(810, y + 12, 420, 66), 14, func(v: String) -> void: t.place = v)
	var ai := UiKit.button(_teams, "", Rect2(1250, y + 12, 284, 66), UiKit.CREAM, UiKit.INK, 28)
	var show_ai := func() -> void: ai.text = "Computer plays" if t.is_ai else "Real people"
	show_ai.call()
	ai.pressed.connect(func() -> void:
		t.is_ai = not t.is_ai
		show_ai.call())
	if GameManager.can_remove_team():
		var remove := UiKit.button(_teams, "", Rect2(1550, y + 12, 66, 66), UiKit.CREAM, UiKit.INK)
		remove.tooltip_text = "Remove this team"
		var cross := Glyph.new()
		cross.kind = "cross"
		cross.color = UiKit.BERRY
		cross.position = Vector2(18, 18)
		cross.size = Vector2(30, 30)
		cross.mouse_filter = MOUSE_FILTER_IGNORE
		remove.add_child(cross)
		remove.pressed.connect(func() -> void:
			GameManager.remove_team(i)
			_changed())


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
	_teams.add_child(e)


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
	var t := GameManager.teams[i]
	var old := t.token
	var want := (old + 1) % GameManager.tokens.size()
	for other in GameManager.teams:
		if other.token == want:
			_give_token(other, old)
	_give_token(t, want)
	_changed()


## A team still called after its token changes its name with it.
func _give_token(t: TeamState, token: int) -> void:
	if t.name == GameManager.tokens[t.token]["label"]:
		t.name = GameManager.tokens[token]["label"]
	t.token = token
