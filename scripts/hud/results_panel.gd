class_name ResultsPanel
extends Control
## The final table, on the right so the winners can dance on the left.


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	hide()


func open() -> void:
	for c in get_children():
		c.queue_free()
	show()
	var teams := GameManager.teams
	var order := MatchRules.ranking(GameManager.graph, teams)
	var won := MatchRules.winners(GameManager.graph, teams)
	var names := " and ".join(won.map(func(i: int) -> String: return teams[i].name))
	var title := UiKit.label(self, "", Rect2(60, 40, 1010, 180), 130, UiKit.GOLD, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_CENTER)
	title.add_theme_constant_override("outline_size", 36)
	title.add_theme_color_override("font_outline_color", UiKit.NIGHT)
	UiKit.fit(title, "%s %s!" % [names, "win" if won.size() > 1 else "wins"], 130, 60)
	var table := UiKit.panel(self, Rect2(1090, 60 + (5 - teams.size()) * 79, 770, 40 + teams.size() * 158), UiKit.box(UiKit.CREAM, 34))
	for r in order.size():
		var t := teams[order[r]]
		var y := 24.0 + r * 158
		var ink := UiKit.ink_on(t.token)
		UiKit.panel(table, Rect2(24, y, 722, 146), UiKit.box(GameManager.color_of(order[r]), 24))
		UiKit.label(table, UiKit.ordinal(1 if order[r] in won else r + 1), Rect2(44, y, 116, 146), 52, ink, UiKit.DISPLAY)
		UiKit.panel(table, Rect2(158, y + 20, 106, 106), UiKit.box(UiKit.CREAM, 53))
		UiKit.icon(table, t.token, Rect2(162, y + 22, 98, 98))
		UiKit.fit(UiKit.label(table, "", Rect2(286, y + 12, 230, 70), 50, ink, UiKit.DISPLAY), t.name, 50, 26)
		UiKit.label(table, t.place, Rect2(286, y + 82, 230, 44), 30, ink)
		UiKit.label(table, "%d right" % t.correct, Rect2(516, y + 14, 210, 66), 42, ink, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_RIGHT)
		UiKit.label(table, TeamCard.to_go(t.tile), Rect2(516, y + 82, 210, 44), 30, ink, null, HORIZONTAL_ALIGNMENT_RIGHT)
	var web := OS.has_feature("web") # a browser tab has nothing to quit to
	UiKit.button(self, "Play again", Rect2(1090, 912, 770 if web else 470, 100), UiKit.BERRY, Color.WHITE, 48).pressed.connect(GameManager.open_setup)
	if not web:
		UiKit.button(self, "Quit", Rect2(1580, 912, 280, 100), UiKit.CREAM, UiKit.INK, 48).pressed.connect(get_tree().quit)
	table.position.x = 1960
	create_tween().tween_property(table, "position:x", 1090.0, 0.7).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
