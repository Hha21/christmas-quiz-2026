class_name UiKit
extends RefCounted
## Colours, fonts and small building blocks shared by every screen.

const INK := Color("#14213d")
const NIGHT := Color("#0e1a33")
const CREAM := Color("#fff7e8")
const PAPER := Color("#ffffff")
const LINE := Color("#cfc4ae")
const GOLD := Color("#ffc83d")
const BERRY := Color("#d7263d")
const RIGHT := Color("#137a43")
const MUTED := Color("#5b6478")
const PLUM := Color("#4b2470")

const DISPLAY := preload("res://assets/fonts/LilitaOne-Regular.ttf")
const BODY_FILE := preload("res://assets/fonts/Nunito.ttf")

static var _body: Dictionary[int, FontVariation] = {}


static func body(weight := 800) -> Font:
	if not _body.has(weight):
		var f := FontVariation.new()
		f.base_font = BODY_FILE
		f.variation_opentype = {TextServerManager.get_primary_interface().name_to_tag("wght"): weight}
		_body[weight] = f
	return _body[weight]


static func box(color: Color, radius := 20, border := 0, border_color := INK, pad := Vector4.ZERO) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(radius)
	s.corner_detail = 8
	s.set_border_width_all(border)
	s.border_color = border_color
	s.content_margin_left = pad.x
	s.content_margin_top = pad.y
	s.content_margin_right = pad.z
	s.content_margin_bottom = pad.w
	return s


static func panel(parent: Node, rect: Rect2, style: StyleBox) -> Panel:
	var p := Panel.new()
	p.position = rect.position
	p.size = rect.size
	p.add_theme_stylebox_override("panel", style)
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(p)
	return p


static func label(parent: Node, text: String, rect: Rect2, size: int, color := INK, font: Font = null,
		align := HORIZONTAL_ALIGNMENT_LEFT, valign := VERTICAL_ALIGNMENT_CENTER) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font if font else body())
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_constant_override("line_spacing", -2)
	l.horizontal_alignment = align
	l.vertical_alignment = valign
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	# Without this, a wrapped label demands a huge height before it has been given its width.
	l.clip_text = true
	parent.add_child(l)
	l.position = rect.position
	l.size = rect.size
	return l


## Set text at the largest size that fits the label's box.
static func fit(l: Label, text: String, biggest: int, smallest := 26) -> void:
	l.text = text
	var font := l.get_theme_font("font")
	var size := biggest
	while size > smallest:
		var need := font.get_multiline_string_size(text, l.horizontal_alignment, l.size.x, size,
			-1, TextServer.BREAK_WORD_BOUND | TextServer.BREAK_MANDATORY)
		if need.y <= l.size.y and need.x <= l.size.x + 1.0:
			break
		size -= 2
	l.add_theme_font_size_override("font_size", size)


static func button(parent: Node, text: String, rect: Rect2, bg: Color, fg: Color, size := 34) -> Button:
	var b := Button.new()
	b.text = text
	b.position = rect.position
	b.size = rect.size
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_font_override("font", DISPLAY)
	b.add_theme_font_size_override("font_size", size)
	for c: String in ["font_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color"]:
		b.add_theme_color_override(c, fg)
	var pad := Vector4(20, 8, 20, 8)
	b.add_theme_stylebox_override("normal", box(bg, 16, 0, INK, pad))
	b.add_theme_stylebox_override("hover", box(bg.lightened(0.12), 16, 0, INK, pad))
	b.add_theme_stylebox_override("pressed", box(bg.darkened(0.12), 16, 0, INK, pad))
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	parent.add_child(b)
	return b


## For the small buttons along the bottom edge, which have no room for padding above and below.
static func slim(b: Button) -> void:
	for look: String in ["normal", "hover", "pressed"]:
		var flat: StyleBoxFlat = b.get_theme_stylebox(look)
		flat.content_margin_top = 2
		flat.content_margin_bottom = 2
	b.size.y = b.custom_minimum_size.y


static func icon(parent: Node, token: int, rect: Rect2) -> TextureRect:
	var t := TextureRect.new()
	t.texture = token_icon(token)
	t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	t.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	t.position = rect.position
	t.size = rect.size
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(t)
	return t


static func token_icon(token: int) -> Texture2D:
	return load("res://assets/icons/%s.png" % GameManager.tokens[token]["model"])


static func ink_on(token: int) -> Color:
	return INK if GameManager.tokens[token]["dark_text"] else Color.WHITE


static func ordinal(n: int) -> String:
	return "%d%s" % [n, {1: "st", 2: "nd", 3: "rd"}.get(n, "th")]
