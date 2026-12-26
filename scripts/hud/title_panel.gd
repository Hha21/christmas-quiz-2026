class_name TitlePanel
extends Control
## The name of the game and the first two buttons, beside the snow globe.


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	_word("Festive", Rect2(104, 150, 900, 230), UiKit.CREAM)
	_word("Trail", Rect2(104, 344, 900, 230), UiKit.GOLD)
	var l := UiKit.label(self, "Answer questions, roll the dice, dodge the Baron, and be first up the mountain to Santa's workshop.",
		Rect2(116, 590, 720, 160), 36, Color.WHITE, UiKit.body(900))
	l.add_theme_constant_override("outline_size", 10)
	l.add_theme_color_override("font_outline_color", UiKit.NIGHT)
	UiKit.button(self, "New game", Rect2(116, 790, 340, 104), UiKit.BERRY, Color.WHITE, 50).pressed.connect(GameManager.open_setup)
	if GameManager.has_autosave():
		UiKit.button(self, "Carry on last game", Rect2(476, 790, 380, 104), UiKit.CREAM, UiKit.INK, 36).pressed.connect(GameManager.resume_match)
	UiKit.button(self, "How to play", Rect2(116, 916, 220, 56), UiKit.NIGHT, Color.WHITE, 28).pressed.connect(func() -> void:
		get_parent().add_child(ReadingPanel.how_to_play()))
	UiKit.button(self, "Credits", Rect2(352, 916, 160, 56), UiKit.NIGHT, Color.WHITE, 28).pressed.connect(func() -> void:
		get_parent().add_child(ReadingPanel.credits()))


func _word(text: String, rect: Rect2, color: Color) -> void:
	var l := UiKit.label(self, text, rect, 214, color, UiKit.DISPLAY)
	l.clip_text = false
	l.autowrap_mode = TextServer.AUTOWRAP_OFF
	l.add_theme_constant_override("outline_size", 40)
	l.add_theme_color_override("font_outline_color", UiKit.BERRY)
	l.add_theme_constant_override("shadow_offset_x", 0)
	l.add_theme_constant_override("shadow_offset_y", 12)
	l.add_theme_constant_override("shadow_outline_size", 40)
	l.add_theme_color_override("font_shadow_color", Color(0.10, 0.02, 0.05, 0.85))
