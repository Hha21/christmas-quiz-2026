class_name QuizPanel
extends Control
## The big question card: prompt, photo if there is one, four answers, timer and the fact.

## A reminder of this round's special rule.
const NEWS_NOTES := {"aurora": "Right answers roll two dice", "blizzard": "Blizzard: rolls are 2 less",
	"hijack": "The Baron's rules: +2 or -2", "power_cut": "%d right to fix the lights"}

var _card: Panel
var _round: Label
var _category: Label
var _clock: Label
var _last_second := 0
var _bar_back: Panel
var _bar: Panel
var _photo: PhotoView
var _credit: Label
var _prompt: Label
var _fact_box: Panel
var _fact: Label
var _tiles: Array[Panel] = []
var _discs: Array[Panel] = []
var _letters: Array[Label] = []
var _texts: Array[Label] = []
var _ticks: Array[Glyph] = []
var _taps: Array[Button] = []


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	_card = UiKit.panel(self, Rect2(), UiKit.box(UiKit.CREAM, 30))
	_round = UiKit.label(self, "", Rect2(40, 22, 330, 56), 40, UiKit.BERRY, UiKit.DISPLAY)
	_category = UiKit.label(self, "", Rect2(330, 22, 590, 56), 34, UiKit.MUTED, UiKit.body(900))
	_bar_back = UiKit.panel(self, Rect2(0, 40, 420, 22), UiKit.box(Color("#e6dcc6"), 11))
	_bar = UiKit.panel(self, Rect2(0, 40, 420, 22), UiKit.box(UiKit.INK, 11))
	_clock = UiKit.label(self, "", Rect2(0, 22, 200, 56), 42, UiKit.INK, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_RIGHT)
	_photo = PhotoView.new()
	_photo.position = Vector2(40, 96)
	_photo.size = Vector2(1000, 648)
	add_child(_photo)
	_credit = UiKit.label(self, "", Rect2(40, 748, 1000, 28), 19, UiKit.MUTED, UiKit.body(700))
	_prompt = UiKit.label(self, "", Rect2(), 60, UiKit.INK, UiKit.body(900))
	_fact_box = UiKit.panel(self, Rect2(), UiKit.box(Color("#ffe3a3"), 18))
	_fact = UiKit.label(self, "", Rect2(), 34, UiKit.INK, UiKit.body(800))
	for i in 4:
		_tiles.append(UiKit.panel(self, Rect2(), UiKit.box(UiKit.PAPER, 20)))
		_discs.append(UiKit.panel(self, Rect2(), UiKit.box(UiKit.INK, 40)))
		_letters.append(UiKit.label(self, "ABCD"[i], Rect2(), 42, Color.WHITE, UiKit.DISPLAY, HORIZONTAL_ALIGNMENT_CENTER))
		_texts.append(UiKit.label(self, "", Rect2(), 42, UiKit.INK, UiKit.body(900)))
		var g := Glyph.new()
		g.size = Vector2(48, 48)
		add_child(g)
		_ticks.append(g)
		var tap := UiKit.button(self, "", Rect2(), Color(UiKit.INK, 0.0), UiKit.INK)
		tap.add_theme_stylebox_override("hover", UiKit.box(Color(UiKit.GOLD, 0.0), 20, 6, UiKit.GOLD))
		tap.pressed.connect(GameManager.type_answer.bind(i))
		_taps.append(tap)
	hide()
	GameManager.question_changed.connect(_on_question)
	GameManager.timer_changed.connect(_on_timer)
	GameManager.state_changed.connect(_on_state)


func _place(c: Control, r: Rect2) -> void:
	c.position = r.position
	c.size = r.size


func _on_question() -> void:
	var q := GameManager.question
	var with_photo := not q.image.is_empty()
	_round.text = "Final round" if GameManager.is_final_round() else "Round %d of %d" % [GameManager.round_no, GameManager.total_rounds]
	var note: String = NEWS_NOTES.get(GameManager.news, "")
	if GameManager.news == "power_cut":
		note = note % Events.lights_needed(GameManager.teams.size())
	_category.text = note if note else QuestionData.CATEGORY_LABELS[q.category]
	var frame := HudLayout.PHOTO_PANEL if with_photo else HudLayout.TEXT_PANEL
	var w := frame.size.x
	_place(self, frame)
	_place(_card, Rect2(Vector2.ZERO, frame.size))
	_card.add_theme_stylebox_override("panel", UiKit.box(UiKit.CREAM, 30, 12 if GameManager.news == "hijack" else 0, UiKit.PLUM))
	_bar_back.position.x = w - 640
	_bar.position.x = w - 640
	_clock.position.x = w - 244
	_photo.visible = with_photo
	_credit.visible = with_photo
	_credit.text = "Photo: " + q.credit
	if with_photo:
		_photo.show_photo(q)
	_place(_prompt, Rect2(1072, 96, 672, 176) if with_photo else Rect2(56, 92, w - 112, 200))
	_place(_fact_box, Rect2(1072, 92, 672, 184) if with_photo else Rect2(40, 592, w - 80, 112))
	_place(_fact, Rect2(1092, 96, 632, 176) if with_photo else Rect2(68, 596, w - 136, 104))
	for i in 4:
		var r := Rect2(1072, 292 + i * 116, 672, 104) if with_photo \
			else Rect2(40 + (i % 2) * 760, 308 + (i / 2) * 140, 740, 124)
		_place(_tiles[i], r)
		_place(_taps[i], r)
		var d := 72.0
		_place(_discs[i], Rect2(r.position + Vector2(20, (r.size.y - d) / 2), Vector2(d, d)))
		_place(_letters[i], Rect2(_discs[i].position, Vector2(d, d)))
		_place(_texts[i], Rect2(r.position + Vector2(112, 6), r.size - Vector2(190, 12)))
		_ticks[i].position = r.position + Vector2(r.size.x - 68, (r.size.y - 48) / 2)
		UiKit.fit(_texts[i], q.choices[i], 44)
	UiKit.fit(_prompt, q.prompt, 52 if with_photo else 68)
	UiKit.fit(_fact, q.explanation, 36, 24)
	_on_state(GameManager.state)


func _on_state(state: GameManager.State) -> void:
	if GameManager.question == null:
		return
	var S := GameManager.State
	visible = state in [S.ROUND_QUIZ, S.HOST_INPUT_LOCK, S.REVEAL_ANSWER]
	var show: bool = state == S.REVEAL_ANSWER
	var with_photo := not GameManager.question.image.is_empty()
	_fact.visible = show
	_fact_box.visible = show
	_prompt.visible = not (show and with_photo)
	if state != S.ROUND_QUIZ:
		_photo.reveal = 1.0
	for i in 4:
		_taps[i].visible = state == S.HOST_INPUT_LOCK
		var right: bool = show and i == GameManager.question.correct_index
		var faded: bool = show and not right
		_tiles[i].add_theme_stylebox_override("panel", UiKit.box(UiKit.RIGHT if right else UiKit.PAPER, 20, 0 if right else 3, UiKit.LINE))
		_discs[i].add_theme_stylebox_override("panel", UiKit.box(UiKit.CREAM if right else UiKit.INK, 40))
		_letters[i].add_theme_color_override("font_color", UiKit.RIGHT if right else Color.WHITE)
		_texts[i].add_theme_color_override("font_color", Color.WHITE if right else UiKit.INK)
		_ticks[i].kind = "tick" if right else ""
		for c: Control in [_tiles[i], _discs[i], _letters[i], _texts[i]]:
			c.modulate.a = 0.38 if faded else 1.0
	_on_timer()


func _on_timer() -> void:
	var on: bool = GameManager.state == GameManager.State.ROUND_QUIZ and GameManager.timer_seconds > 0.0
	_bar.visible = on
	_bar_back.visible = on
	_clock.visible = on
	if GameManager.state != GameManager.State.ROUND_QUIZ:
		return
	if not on:
		_photo.reveal = 1.0
		return
	var secs := ceili(GameManager.time_left)
	if secs != _last_second and secs > 0 and secs <= 5:
		Sfx.play("timer_low")
	_last_second = secs
	var left := GameManager.time_left / GameManager.timer_seconds
	_bar.size.x = maxf(22.0, _bar_back.size.x * left)
	_bar.add_theme_stylebox_override("panel", UiKit.box(UiKit.BERRY if GameManager.time_left <= 10.0 else UiKit.INK, 11))
	_clock.text = "%d" % secs if GameManager.timer_running else "Paused"
	# The photo finishes pulling back with a third of the time left.
	_photo.reveal = (1.0 - left) / 0.66
