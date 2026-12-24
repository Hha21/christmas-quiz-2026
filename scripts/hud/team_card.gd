class_name TeamCard
extends Control
## One team's card on the scoreboard. It never shows a team's answer before the reveal.

var team := 0
var stage: Stage
var _bg: Panel
var _icon: TextureRect
var _name: Label
var _place: Label
var _status: Label
var _glyph: Glyph
var _side: Label
var _gifts: Array[Glyph] = []
var _shown_gifts := 0


func _init(index: int, on_stage: Stage) -> void:
	team = index
	stage = on_stage


func _ready() -> void:
	position = HudLayout.card_pos(team)
	size = HudLayout.CARD_SIZE
	_bg = UiKit.panel(self, Rect2(Vector2.ZERO, size), StyleBoxEmpty.new())
	UiKit.panel(self, Rect2(8, 13, 92, 92), UiKit.box(UiKit.CREAM, 46))
	_icon = UiKit.icon(self, 0, Rect2(10, 14, 88, 88))
	_name = _line(Rect2(110, 3, 122, 46), 38, UiKit.DISPLAY)
	_place = _line(Rect2(110, 45, 140, 28), 23, UiKit.body(900))
	_side = _line(Rect2(204, 45, 130, 28), 22, UiKit.body(900), HORIZONTAL_ALIGNMENT_RIGHT)
	UiKit.panel(self, Rect2(104, 75, 232, 36), UiKit.box(UiKit.NIGHT, 11))
	_glyph = Glyph.new()
	_glyph.position = Vector2(112, 81)
	_glyph.size = Vector2(24, 24)
	add_child(_glyph)
	_status = _line(Rect2(114, 75, 214, 36), 25, UiKit.body(900))
	for i in TeamState.SACK_FULL:
		var g := Glyph.new()
		g.position = Vector2(236 + i * 34, 10)
		g.size = Vector2(30, 32)
		g.pivot_offset = g.size / 2
		add_child(g)
		_gifts.append(g)
	GameManager.teams_changed.connect(refresh)
	GameManager.state_changed.connect(func(_s: GameManager.State) -> void: refresh())
	stage.landed.connect(func(who: int) -> void:
		if who == team and GameManager.state != GameManager.State.ROLL_AND_MOVE:
			_status.text = _place_text())
	refresh()


func _line(rect: Rect2, font_size: int, font: Font, align := HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := UiKit.label(self, "", rect, font_size, Color.WHITE, font, align)
	l.autowrap_mode = TextServer.AUTOWRAP_OFF
	return l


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
	_bg.add_theme_stylebox_override("panel", UiKit.box(GameManager.color_of(team), 20, 7 if active else 0, UiKit.CREAM))
	_icon.texture = UiKit.token_icon(t.token)
	UiKit.fit(_name, t.name, 38, 18)
	_place.text = t.place
	_side.text = "" if t.boost == 0 else "%+d next" % t.boost
	for l: Label in [_name, _place, _side]:
		l.add_theme_color_override("font_color", ink)
	_show_gifts(t.presents)
	_glyph.kind = ""
	var text := _place_text()
	match st:
		S.HOST_INPUT_LOCK:
			if t.pick != TeamState.NO_PICK:
				text = "Locked in"
				_mark("tick", UiKit.GOLD)
			else:
				text = "Your answer?"
		S.REVEAL_ANSWER:
			var ok := t.pick == GameManager.question.correct_index
			_mark("tick" if ok else "cross", Color("#5ee39a") if ok else Color("#ff8a94"))
			text = "No answer" if t.pick == TeamState.NO_ANSWER else "Said %s" % "ABCD"[t.pick]
			if t.streak > 1:
				text += ", %d in a row" % t.streak
		S.CHOOSE_PATH:
			if team in GameManager.pending_routes:
				text = "Which way?" if GameManager.route_pick(team) < 0 else "Route picked"
		S.ROLL_AND_MOVE:
			text = _roll_text(GameManager.plans[team])
	_status.position.x = 142.0 if _glyph.kind else 114.0
	_status.size.x = 330.0 - _status.position.x
	UiKit.fit(_status, text, 25, 17)


func _mark(kind: String, color: Color) -> void:
	_glyph.kind = kind
	_glyph.color = color


func _show_gifts(count: int) -> void:
	var paper := Color("#e5383b") if GameManager.teams[team].token != 0 else Color("#1e9e54")
	for i in _gifts.size():
		_gifts[i].kind = "present" if i < count else "space"
		_gifts[i].color = paper if i < count else UiKit.ink_on(GameManager.teams[team].token)
		if i >= _shown_gifts and i < count:
			_gifts[i].scale = Vector2.ONE * 2.4
			create_tween().tween_property(_gifts[i], "scale", Vector2.ONE, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_shown_gifts = count


## During an event this follows the token, which gets there later than the score, so the card gives nothing away.
func _place_text() -> String:
	var acting: bool = GameManager.state in [GameManager.State.OBSTACLE_EFFECT, GameManager.State.NEWS_FLASH]
	return to_go(stage.tokens[team].tile if acting else GameManager.teams[team].tile)


static func to_go(tile: int) -> String:
	var left := GameManager.graph.steps_to_finish(tile)
	return "Finished!" if left == 0 else "%d to go" % left


func _roll_text(p: MatchRules.MovePlan) -> String:
	if p.dice.is_empty():
		return "Back %d" % p.steps if p.backwards else "Small hop: %d" % p.steps
	var rolled := 0
	for d in p.dice:
		rolled += d
	var extra := p.steps - rolled
	var parts := " + ".join(p.dice.map(func(d: int) -> String: return str(d)))
	if extra == 0 and p.dice.size() == 1:
		return "Rolled %s" % parts
	return "%s%s = %d" % [parts, "" if extra == 0 else " %s %d" % ["+" if extra > 0 else "-", absi(extra)], p.steps]
