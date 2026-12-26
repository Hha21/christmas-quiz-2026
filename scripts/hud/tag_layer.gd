class_name TagLayer
extends Control
## A name tag floating over every token, nudged apart when tokens stand close together.

const SIZE := Vector2(92, 36)

var stage: Stage
var _tags: Array[Panel] = []
var _names: Array[Label] = []


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	_make()
	GameManager.match_started.connect(_make)


func _make() -> void:
	for old in _tags:
		old.free()
	_tags.clear()
	_names.clear()
	for i in GameManager.teams.size():
		var tag := UiKit.panel(self, Rect2(Vector2.ZERO, SIZE), StyleBoxEmpty.new())
		var l := UiKit.label(tag, "", Rect2(Vector2.ZERO, SIZE), 25, Color.WHITE, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_CENTER)
		l.autowrap_mode = TextServer.AUTOWRAP_OFF
		_tags.append(tag)
		_names.append(l)
	_paint()


func _paint() -> void:
	for i in _tags.size():
		_tags[i].add_theme_stylebox_override("panel", UiKit.box(GameManager.color_of(i), 12, 3, UiKit.CREAM))
		_names[i].add_theme_color_override("font_color", UiKit.ink_on(GameManager.teams[i].token))
		UiKit.fit(_names[i], GameManager.teams[i].name, 25, 14)


func _process(_delta: float) -> void:
	if not is_visible_in_tree() or stage == null or stage.tokens.size() < _tags.size():
		return
	var placed: Array[Rect2] = []
	for die: Node3D in stage.dice.get_children():
		var at := stage.rig.unproject_position(die.global_position)
		if at.y > 780.0 and at.y < HudLayout.CARD_TOP:
			placed.append(Rect2(at - Vector2(70, 70), Vector2(140, 140)))
	var order := range(_tags.size())
	order.sort_custom(func(a: int, b: int) -> bool: return stage.tokens[a].position.z > stage.tokens[b].position.z)
	for i: int in order:
		var token := stage.tokens[i]
		var head := token.global_position + Vector3(0, 2.75 * token.scale.y, 0)
		_tags[i].visible = token.visible and token.scale.x > 0.2 and not stage.rig.is_position_behind(head)
		if not _tags[i].visible:
			continue
		var at := stage.rig.unproject_position(head) - Vector2(SIZE.x / 2, SIZE.y)
		var box := Rect2(at, SIZE)
		for other in placed:
			if box.intersects(other):
				box.position.y = other.position.y - SIZE.y - 3
		placed.append(box)
		_tags[i].position = box.position
		_tags[i].visible = box.end.y < HudLayout.CARD_TOP + 6 # a token down there is hidden by the cards
