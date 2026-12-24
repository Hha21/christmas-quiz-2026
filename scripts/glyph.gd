class_name Glyph
extends Control
## A drawn tick or cross, so results never rely on colour or on a font having the symbol.

var kind := "":
	set(v):
		kind = v
		queue_redraw()
var color := Color.WHITE:
	set(v):
		color = v
		queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _draw() -> void:
	var s := size
	var w := s.x * 0.17
	match kind:
		"tick":
			draw_polyline([s * Vector2(0.12, 0.55), s * Vector2(0.40, 0.82), s * Vector2(0.90, 0.20)], color, w, true)
		"cross":
			draw_line(s * Vector2(0.18, 0.18), s * Vector2(0.82, 0.82), color, w, true)
			draw_line(s * Vector2(0.82, 0.18), s * Vector2(0.18, 0.82), color, w, true)
