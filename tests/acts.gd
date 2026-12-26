extends Node
## Films events as contact sheets, to check how each scene looks.
## Run: godot-4 --path . --resolution 960x540 -- --acts=humbug:steal,present --out=res://.shots/acts
## A name is an event, then ":" and a card or a wedge if it has one. Also: title, intro, roll, home and finale.
## Add "@3.5" for one full-size picture after 3.5 seconds instead of a contact sheet.

signal filmed

const Staging := preload("res://tests/staging.gd")
const COLUMNS := 4
const FRAMES := 12
const SMALL := Vector2i(640, 360)

var names: PackedStringArray = []
var folder := "res://.shots/acts"


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(folder))
	Settings.remember = false
	Staging.five_teams()
	GameManager.bank.remember_used = false
	GameManager.save_path = "user://test_acts_%d.dat" % OS.get_process_id()
	await get_tree().create_timer(0.6).timeout
	if names[0].begins_with("title"):
		_shoot(names[0])
		await filmed
		names.remove_at(0)
	GameManager.start_match()
	if names and names[0].begins_with("intro"):
		_shoot(names[0], 1.15)
		await filmed
		names.remove_at(0)
	GameManager.intro_finished()
	for name in names:
		await _film(name)
		# start each scene afresh, whatever the last one left running
		GameManager.beat = null
	MatchSave.forget(GameManager.save_path)
	get_tree().quit()


func _film(full_name: String) -> void:
	var name := full_name.get_slice("@", 0)
	var kind := name.get_slice(":", 0)
	var card := name.get_slice(":", 1) if ":" in name else ""
	Staging.place_teams(kind, card)
	if kind in ["home", "roll", "finale"]:
		_film_moment(kind, full_name)
		await filmed
		return
	Staging.start(kind, card)
	_shoot(full_name)
	if GameManager.is_waiting():
		await get_tree().create_timer(2.0).timeout
		GameManager.choose(Staging.answer(card))
	await filmed


func _film_moment(kind: String, full_name: String) -> void:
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
	_shoot(full_name)


## Twelve pictures spread over the scene, side by side.
func _shoot(name: String, gap := 0.8) -> void:
	if "@" in name:
		await get_tree().create_timer(float(name.get_slice("@", 1))).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [folder, name.replace(":", "_")])
		print("PICTURE %s" % name)
		filmed.emit()
		return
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
