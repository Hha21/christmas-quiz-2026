extends Node
## Films events as contact sheets, to check how each scene looks.
## Run: godot-4 --path . --resolution 960x540 -- --acts=humbug:steal,present --out=res://.shots/acts
## A name is an event, then ":" and a card or a wedge if it has one. Also: title, intro, roll, home and finale.

signal filmed

const COLUMNS := 4
const FRAMES := 12
const SMALL := Vector2i(640, 360)

var names: PackedStringArray = []
var folder := "res://.shots/acts"
var _failures := 0


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(folder))
	Settings.remember = false
	GameManager.bank.remember_used = false
	GameManager.save_path = "user://test_acts_%d.dat" % OS.get_process_id()
	await get_tree().create_timer(0.6).timeout
	if names[0] == "title":
		_shoot("title")
		await filmed
		names.remove_at(0)
	GameManager.start_match()
	if names and names[0] == "intro":
		_shoot("intro", 1.15)
		await filmed
		names.remove_at(0)
	GameManager.intro_finished()
	for name in names:
		await _film(name)
		# start each scene afresh, whatever the last one left running
		GameManager.beat = null
	MatchSave.forget(GameManager.save_path)
	get_tree().quit()


func _film(name: String) -> void:
	var kind := name.get_slice(":", 0)
	var card := name.get_slice(":", 1) if ":" in name else ""
	var graph := GameManager.graph
	var spots: Array[int] = []
	for id in graph.tiles:
		if graph.tiles[id].type == kind:
			spots.append(id)
	var here: int = spots[spots.size() / 2] if spots else 20
	var stands := [here, maxi(here - 7, 0), here + 5 if here < 45 else here - 4, maxi(here - 12, 0), maxi(here - 3, 0)]
	for i in 5:
		var t := GameManager.teams[i]
		t.reset(graph.start_id)
		t.routes = {}
		for id in graph.tiles:
			if graph.tiles[id].next.size() > 1:
				t.routes[id] = 1 if here in _branch(graph, id, 1) else 0
		var path := graph.walk(graph.start_id, 70, t.routes)
		var at := path.find(stands[i])
		t.go_forward(path.slice(0, at + 1) if at >= 0 else path.slice(0, 10 + i))
	if card in ["steal", "bribe", "blocked"]:
		GameManager.teams[1 if card == "blocked" else 0].presents = 1
	GameManager.board_reset.emit()
	if kind in ["home", "roll", "finale"]:
		_film_moment(kind)
		await filmed
		return
	var news := kind in Events.NEWS
	GameManager.news = kind if news else ""
	GameManager.beat = null
	GameManager.go(GameManager.State.NEWS_FLASH if news else GameManager.State.OBSTACLE_EFFECT)
	_shoot(name)
	if not news or Events.is_instant(kind):
		var b := Events.draw(kind, -1 if news else 0, graph, GameManager.teams, MatchRules.luck(7, 3, name), GameManager._fresh_words(0))
		if card and card != "blocked":
			b.card = card
			b.wedge = maxi(Events.WEDGES.find(card), 0)
			b.shielded = card == "steal"
			if card in ["swap", "overtake"]:
				b.other = 2
		GameManager.beat = b
		GameManager.beat_started.emit(b)
		if b.ask != Beat.Ask.NOTHING:
			await get_tree().create_timer(2.0).timeout
			b.choice = 1
		GameManager._resolve()
	await filmed


func _film_moment(kind: String) -> void:
	GameManager.news = ""
	GameManager.beat = null
	match kind:
		"home":
			GameManager.go(GameManager.State.ROUND_QUIZ)
		"roll":
			GameManager.question = GameManager.bank.questions[0]
			for i in 5:
				GameManager.teams[i].pick = GameManager.question.correct_index if i != 2 else 9
			GameManager._roll()
		"finale":
			GameManager.teams[1].go_forward(GameManager.graph.walk(GameManager.teams[1].tile, 70, GameManager.teams[1].routes))
			GameManager.go(GameManager.State.GAME_OVER)
	_shoot(kind)


func _branch(graph: BoardGraph, fork: int, which: int) -> Array[int]:
	var routes := {fork: which}
	return graph.walk(fork, 8, routes)


## Twelve pictures spread over the scene, side by side.
func _shoot(name: String, gap := 0.8) -> void:
	var sheet := Image.create_empty(SMALL.x * COLUMNS, SMALL.y * FRAMES / COLUMNS, false, Image.FORMAT_RGB8)
	var started := Time.get_ticks_msec()
	for i in FRAMES:
		await get_tree().create_timer(gap).timeout
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		img.convert(Image.FORMAT_RGB8)
		img.resize(SMALL.x, SMALL.y, Image.INTERPOLATE_BILINEAR)
		sheet.blit_rect(img, Rect2i(Vector2i.ZERO, SMALL), Vector2i(i % COLUMNS, i / COLUMNS) * SMALL)
	var file := folder + "/" + name.replace(":", "_") + ".png"
	sheet.save_png(file)
	print("FILMED %s in %.1f s, ended in %s" % [name, (Time.get_ticks_msec() - started) / 1000.0, GameManager.State.keys()[GameManager.state]])
	filmed.emit()
