class_name Glyph
extends Control
## A small drawn sign: tick, cross, present, or an empty space for one. No font needs to have the symbol.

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
		"present":
			var ribbon := Color("#fff7e8")
			draw_rect(Rect2(s * Vector2(0.12, 0.42), s * Vector2(0.76, 0.52)), color)
			draw_rect(Rect2(s * Vector2(0.06, 0.28), s * Vector2(0.88, 0.18)), color.lightened(0.15))
			draw_rect(Rect2(s * Vector2(0.42, 0.28), s * Vector2(0.16, 0.66)), ribbon)
			draw_arc(s * Vector2(0.34, 0.17), s.x * 0.12, 0, TAU, 14, ribbon, s.x * 0.08, true)
			draw_arc(s * Vector2(0.66, 0.17), s.x * 0.12, 0, TAU, 14, ribbon, s.x * 0.08, true)
		"space":
			draw_rect(Rect2(s * Vector2(0.10, 0.30), s * Vector2(0.80, 0.62)), Color(color, 0.35), false, s.x * 0.07)
