class_name RoutePanel
extends Control
## Asks each team near a junction which way it wants to go.

const ROW_H := 122.0

var _rows: Control


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	GameManager.state_changed.connect(func(_s: GameManager.State) -> void: _build())
	GameManager.teams_changed.connect(_build)


func _build() -> void:
	visible = GameManager.state == GameManager.State.CHOOSE_PATH
	if _rows:
		_rows.queue_free()
		_rows = null
	if not visible:
		return
	_rows = Control.new()
	_rows.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_rows)
	var teams := GameManager.pending_routes
	var h := 176.0 + teams.size() * ROW_H
	var top := 60.0 + maxf(0.0, (760.0 - h) / 2)
	UiKit.panel(_rows, Rect2(230, top, 1460, h), UiKit.box(UiKit.CREAM, 30))
	UiKit.label(_rows, "A fork in the trail", Rect2(280, top + 22, 1360, 64), 54, UiKit.BERRY, UiKit.DISPLAY)
	UiKit.label(_rows, "Pick a route now, in case you roll far enough to reach it.", Rect2(280, top + 88, 1360, 44), 31, UiKit.INK)
	for r in teams.size():
		var team := teams[r]
		var tile := GameManager.graph.tiles[GameManager.junction_for(team)]
		var y := top + 148 + r * ROW_H
		var token := GameManager.teams[team].token
		UiKit.panel(_rows, Rect2(270, y, 210, 106), UiKit.box(GameManager.color_of(team), 18, 6 if GameManager.cursor == team else 0, UiKit.INK))
		UiKit.icon(_rows, token, Rect2(276, y + 14, 78, 78))
		var name_label := UiKit.label(_rows, "", Rect2(356, y + 4, 118, 98), 38, UiKit.ink_on(token), UiKit.DISPLAY)
		UiKit.fit(name_label, GameManager.teams[team].name, 38, 22)
		for b in 2:
			var picked := GameManager.route_pick(team) == b
			var rect := Rect2(500 + b * 580, y, 562, 106)
			var btn := UiKit.button(_rows, "", rect, UiKit.INK if picked else UiKit.PAPER, UiKit.INK)
			btn.pressed.connect(GameManager.choose_route.bind(team, b))
			var ink := Color.WHITE if picked else UiKit.INK
			UiKit.panel(btn, Rect2(16, 23, 60, 60), UiKit.box(UiKit.GOLD if picked else UiKit.INK, 30))
			UiKit.label(btn, "AB"[b], Rect2(16, 23, 60, 60), 36, UiKit.INK if picked else Color.WHITE, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_CENTER)
			UiKit.label(btn, tile.labels[b], Rect2(92, 10, 460, 46), 36, ink, UiKit.DISPLAY)
			UiKit.fit(UiKit.label(btn, "", Rect2(92, 56, 460, 40), 26, ink, UiKit.body(800)), tile.hints[b], 27, 20)
