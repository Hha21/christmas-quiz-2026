class_name PhotoView
extends Control
## Shows a photo that starts zoomed in on one spot and slowly pulls back.

const START_ZOOM := 5.0

var texture: Texture2D
var focus := Vector2(0.5, 0.5)
## 0 is fully zoomed in, 1 shows the whole photo.
var reveal := 0.0:
	set(v):
		reveal = clampf(v, 0.0, 1.0)
		queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_photo(q: QuestionData) -> void:
	texture = load("res://assets/photos/" + q.image)
	focus = q.focus
	reveal = 0.0


func _draw() -> void:
	if texture == null:
		return
	var tex := texture.get_size()
	var cover := minf(tex.x / size.x, tex.y / size.y)
	var full := size * cover
	var view := full / lerpf(START_ZOOM, 1.0, ease(reveal, 0.55))
	var from := (tex * focus - view / 2).clamp(Vector2.ZERO, tex - view)
	var end := (tex - full) / 2
	var at := from.lerp(end, reveal).clamp(Vector2.ZERO, tex - view)
	draw_texture_rect_region(texture, Rect2(Vector2.ZERO, size), Rect2(at, view))
	draw_rect(Rect2(Vector2.ZERO, size), UiKit.INK, false, 6.0)
