class_name TeamCard
extends Control
## One team's card on the scoreboard. It never shows a team's answer before the reveal.

var team := 0
var _bg: Panel
var _icon: TextureRect
var _name: Label
var _place: Label
var _band: Panel
var _status: Label
var _glyph: Glyph
var _streak: Label


func _init(index: int) -> void:
	team = index


func _ready() -> void:
	position = HudLayout.card_pos(team)
	size = HudLayout.CARD_SIZE
	_bg = UiKit.panel(self, Rect2(Vector2.ZERO, size), StyleBoxEmpty.new())
	UiKit.panel(self, Rect2(12, 10, 92, 92), UiKit.box(UiKit.CREAM, 46))
	_icon = UiKit.icon(self, 0, Rect2(14, 10, 88, 88))
	_name = UiKit.label(self, "", Rect2(116, 6, 220, 56), 46, Color.WHITE, UiKit.DISPLAY)
	_name.autowrap_mode = TextServer.AUTOWRAP_OFF
	_name.clip_text = true
	_place = UiKit.label(self, "", Rect2(116, 60, 222, 38), 27, Color.WHITE, UiKit.body(900))
	_place.autowrap_mode = TextServer.AUTOWRAP_OFF
	_band = UiKit.panel(self, Rect2(8, 110, size.x - 16, 50), UiKit.box(UiKit.NIGHT, 14))
	_glyph = Glyph.new()
	_glyph.position = Vector2(20, 119)
	_glyph.size = Vector2(32, 32)
	add_child(_glyph)
	_status = UiKit.label(self, "", Rect2(20, 110, 304, 50), 29, Color.WHITE, UiKit.body(900))
	_status.autowrap_mode = TextServer.AUTOWRAP_OFF
	_streak = UiKit.label(self, "", Rect2(20, 110, 304, 50), 25, UiKit.GOLD, UiKit.body(900), HORIZONTAL_ALIGNMENT_RIGHT)
	_streak.autowrap_mode = TextServer.AUTOWRAP_OFF
	GameManager.teams_changed.connect(refresh)
	GameManager.state_changed.connect(func(_s: GameManager.State) -> void: refresh())
	refresh()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		GameManager.select_team(team)


func refresh() -> void:
	var t := GameManager.teams[team]
	var ink := UiKit.ink_on(t.token)
	var st := GameManager.state
	var S := GameManager.State
	var picking: bool = st == S.HOST_INPUT_LOCK or (st == S.CHOOSE_PATH and team in GameManager.pending_routes)
	var active: bool = picking and GameManager.cursor == team
	_bg.add_theme_stylebox_override("panel", UiKit.box(GameManager.color_of(team), 22, 7 if active else 0, UiKit.CREAM))
	_icon.texture = UiKit.token_icon(t.token)
	_name.text = t.name
	_name.add_theme_color_override("font_color", ink)
	_place.text = t.place
	_place.add_theme_color_override("font_color", ink)
	_glyph.kind = ""
	_streak.text = "%d in a row" % t.streak if t.streak > 1 and st not in [S.HOST_INPUT_LOCK, S.CHOOSE_PATH] else ""
	var text := ""
	match st:
		S.ROUND_QUIZ:
			text = to_go(t)
		S.HOST_INPUT_LOCK:
			if t.pick != TeamState.NO_PICK:
				text = "Locked in"
				_glyph.kind = "tick"
				_glyph.color = UiKit.GOLD
			else:
				text = "Your answer?"
		S.REVEAL_ANSWER:
			var ok := t.pick == GameManager.question.correct_index
			_glyph.kind = "tick" if ok else "cross"
			_glyph.color = Color("#5ee39a") if ok else Color("#ff8a94")
			text = "No answer" if t.pick == TeamState.NO_ANSWER else "Said %s" % "ABCD"[t.pick]
		S.CHOOSE_PATH:
			if team in GameManager.pending_routes:
				text = "Which way?" if GameManager.route_pick(team) < 0 else "Route picked"
			else:
				text = to_go(t)
		S.ROLL_AND_MOVE, S.OBSTACLE_EFFECT:
			text = _move_text(GameManager.plans[team], st == S.OBSTACLE_EFFECT)
			_streak.text = ""
		_:
			text = to_go(t)
	_status.text = text
	_status.position.x = 62.0 if _glyph.kind else 20.0


static func to_go(t: TeamState) -> String:
	var left := GameManager.graph.steps_to_finish(t.tile)
	return "Finished!" if left == 0 else "%d to go" % left


func _move_text(p: MatchRules.MovePlan, effects: bool) -> String:
	if effects and p.effect:
		return {"ice": "Ice! Slide on 1", "gift": "Gift! Hop on 2", "gust": "Gust! Back 1",
			"drift": "Snowdrift! Next roll -2"}[p.effect]
	if not p.correct:
		return "Small hop: 1"
	var parts := " + ".join(p.dice.map(func(d: int) -> String: return str(d)))
	if p.bonus:
		parts += " + %d streak" % p.bonus
	if p.drift:
		parts += " - %d snow" % p.drift
	return "Rolled " + parts if parts.length() < 3 else "%s = %d" % [parts, p.steps]
