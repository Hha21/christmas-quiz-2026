extends Node
## Lets five AI players play a real match. tools/party/party.py passes messages between them and the game.
##   --party=live     plays with whoever answers, and writes down every reply
##   --party=replay   acts the same match out again from those replies, with speech bubbles, for filming

const FOLDER := "res://.shots/party/"
const SEED := 25122026
const HOST := 5
const PATIENCE := 300.0
const CAST: PackedStringArray = ["Opus, as itself", "Sonnet, as itself", "Sonnet, as Great-Aunt Mabel",
	"Sonnet, as an off-duty elf", "Sonnet, as a dramatic ghost"]

var mode := "live"
var _log: Array = []
var _asked := 0
var _layer := CanvasLayer.new()
var _last_caption := ""


func _ready() -> void:
	Settings.remember = false
	preload("res://tests/staging.gd").five_teams()
	Settings.rounds = 6
	Settings.timer = 0
	Settings.mayhem = 2
	Settings.cameras = true
	Settings.graphics = 0
	GameManager.bank.remember_used = false
	GameManager.bank._used.clear() # or questions from earlier games would change this one
	GameManager.save_path = "user://party.dat"
	GameManager._rng.seed = SEED
	_layer.layer = 50
	add_child(_layer)
	if mode == "replay":
		_log = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "log.json"))
	GameManager.caption.connect(func(text: String) -> void:
		if text != _last_caption:
			_last_caption = text
			_tell("  " + text))
	_play()


func _process(_delta: float) -> void:
	if mode == "live" and GameManager.is_busy():
		GameManager.hurry()


func _name(i: int) -> String:
	return GameManager.teams[i].name


## Adds a line to what every player can read.
func _tell(line: String) -> void:
	if mode != "live":
		return
	var path := FOLDER + "feed.txt"
	var f := FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE)
	f.seek_end()
	f.store_line(line)


## Asks some players at once and waits for them all. Returns player number to {"pick", "say"}.
func _ask(who: Array, text: String, options: Array = [], limit := 85) -> Dictionary:
	if mode == "replay":
		var old: Dictionary = _log.pop_front()
		var said := {}
		for k: String in old:
			said[int(k)] = old[k]
		return said
	_asked += 1
	var f := FileAccess.open(FOLDER + "ask.tmp", FileAccess.WRITE)
	f.store_string(JSON.stringify({"id": _asked, "to": who, "text": text, "options": options, "limit": limit}))
	f.close()
	DirAccess.rename_absolute(FOLDER + "ask.tmp", FOLDER + "ask_%03d.json" % _asked)
	var replies := {}
	var started := Time.get_ticks_msec()
	while replies.size() < who.size():
		for i: int in who:
			var path := FOLDER + "reply_%03d_%d.json" % [_asked, i]
			if not replies.has(i) and FileAccess.file_exists(path):
				replies[i] = JSON.parse_string(FileAccess.get_file_as_string(path))
			elif not replies.has(i) and Time.get_ticks_msec() - started > PATIENCE * 1000.0:
				print("NO REPLY from %d to ask %d" % [i, _asked])
				replies[i] = {"pick": options[0] if options else "", "say": ""}
		await get_tree().create_timer(0.3, true, false, true).timeout
	_log.append(replies)
	var out := FileAccess.open(FOLDER + "log.json", FileAccess.WRITE)
	out.store_string(JSON.stringify(_log, "  "))
	return replies


func _pause(secs: float) -> void:
	await get_tree().create_timer(secs if mode == "replay" else 0.05).timeout


# ---------------------------------------------------------------- the match
func _play() -> void:
	await _pause(4.0)
	var hello := await _ask(range(5), "Welcome! PICK = your team name, 12 characters at most. SAY = introduce yourself to the others.", [], 95)
	for i in 5:
		GameManager.teams[i].name = str(hello[i]["pick"]).left(12) if hello[i]["pick"] else "Team %d" % (i + 1)
		GameManager.teams[i].place = ["Opus", "Sonnet", "Sonnet", "Sonnet", "Sonnet"][i]
		_tell("%s (%s): %s" % [_name(i), CAST[i], hello[i]["say"]])
	await _line_up("Meet the players", hello, 11.0)
	GameManager.start_match()
	var S := GameManager.State
	while true:
		await get_tree().process_frame
		if GameManager.is_waiting():
			await _event()
			continue
		match GameManager.state:
			S.INTRO:
				if mode == "live":
					GameManager.advance()
			S.NEWS_FLASH:
				if GameManager.beat == null:
					_tell("NEWS FLASH: " + EventWords.TITLES[GameManager.news])
					await _pause(4.5)
					GameManager.advance()
			S.ROUND_QUIZ:
				await _question()
			S.CHOOSE_PATH:
				await _routes()
			S.NEXT_TURN:
				await _chat()
				GameManager.advance()
			S.GAME_OVER:
				await _farewell()
				return


func _question() -> void:
	var q := GameManager.question
	var text := "ROUND %d of %d%s\n%s" % [GameManager.round_no, GameManager.total_rounds, " (final round, two dice!)" if GameManager.is_final_round() else "", q.prompt]
	if q.image and mode == "live":
		var photo := FOLDER + "photo_%d.jpg" % GameManager.round_no
		DirAccess.copy_absolute("res://assets/photos/" + q.image, photo)
		text += "\n(Look at the photo with your Read tool: %s)" % ProjectSettings.globalize_path(photo)
	for i in 4:
		text += "\n  %s) %s" % ["ABCD"[i], q.choices[i]]
	text += "\nPICK = your letter. SAY = banter, shown to everyone once all answers are in."
	await _pause(5.0)
	var replies := await _ask(range(5), text, ["A", "B", "C", "D"])
	GameManager.call_answers()
	await _pause(1.0)
	for i in 5:
		GameManager.set_pick(i, "ABCD".find(replies[i]["pick"]))
		await _pause(0.45)
	await _pause(1.2)
	GameManager.lock_in()
	_tell("ANSWER: %s) %s. %s" % ["ABCD"[q.correct_index], q.choices[q.correct_index], q.explanation])
	for i in 5:
		_tell("%s said %s (%s): %s" % [_name(i), replies[i]["pick"], "right" if GameManager.teams[i].pick == q.correct_index else "wrong", replies[i]["say"]])
	await _bubbles(replies, 7.5)
	GameManager.advance()


func _routes() -> void:
	var who := GameManager.pending_routes.duplicate()
	var replies := await _ask(who, "You're coming up to a fork. A = the longer scenic way with presents. B = the shortcut, icy, with a yeti further up.\nPICK = A or B. SAY = why.", ["A", "B"])
	for i: int in who:
		GameManager.choose_route(i, "AB".find(replies[i]["pick"]))
		_tell("%s takes route %s: %s" % [_name(i), replies[i]["pick"], replies[i]["say"]])
	await _bubbles(replies, 5.0)
	GameManager.advance()


## A tile or a news flash needs somebody to choose, perform or judge.
func _event() -> void:
	var b := GameManager.beat
	var what: String = EventWords.TITLES[b.kind] + " " + EventWords.opening(b)
	if b.kind == "scavenger":
		var finds := await _ask(range(5), "TREASURE HUNT! " + what + "\nPICK = -. SAY = what you hold up. Invent something funny; the host picks a winner.", ["-"])
		_tell_all(finds)
		var best: Dictionary = (await _ask([HOST], "Pick the best find, 1 to 5. SAY = why.\n" + _quote(finds), ["1", "2", "3", "4", "5"], 100))[HOST]
		await _bubbles(finds, 7.0)
		await _speech(HOST, best["say"], 3.0)
		_tell("Host: " + best["say"])
		GameManager.choose(int(best["pick"]) - 1)
		return
	if b.ask == Beat.Ask.JUDGE:
		var act := await _ask([b.team], "DARE! " + what + "\nPICK = -. SAY = perform it in writing, and really go for it!", ["-"], 230)
		_tell_all(act)
		var verdict: Dictionary = (await _ask([HOST], "Judge this dare. PICK = Y or N. SAY = your verdict.\n%s\n%s" % [what, _quote(act)], ["Y", "N"], 100))[HOST]
		await _speech(b.team, act[b.team]["say"], 7.5)
		await _speech(HOST, verdict["say"], 3.0)
		_tell("Host: " + verdict["say"])
		GameManager.choose(1 if verdict["pick"] == "Y" else 0)
		return
	var names := ", ".join(b.options.map(func(i: int) -> String: return "%d = %s" % [i + 1, _name(i)]))
	var said := await _ask([b.team], "%s\nPICK = a player's number: %s. SAY = a few words to them." % [what, names], b.options.map(func(i: int) -> String: return str(i + 1)))
	_tell_all(said)
	await _bubbles(said, 3.5)
	GameManager.choose(int(said[b.team]["pick"]) - 1)


## After each round, whoever is first and last gets a word in.
func _chat() -> void:
	var order := MatchRules.ranking(GameManager.graph, GameManager.teams)
	_tell("STANDINGS after round %d: %s" % [GameManager.round_no, ", ".join(order.map(func(i: int) -> String:
		return "%s %d to go, %d presents" % [_name(i), GameManager.graph.steps_to_finish(GameManager.teams[i].tile), GameManager.teams[i].presents]))])
	await _pause(1.6)
	if GameManager.round_no == GameManager.total_rounds:
		return
	var said := await _ask([order[0], order[-1]], "You're either first or last after this round (see the standings). PICK = -. SAY = react!", ["-"])
	_tell_all(said)
	await _bubbles(said, 4.5)


func _farewell() -> void:
	var won := MatchRules.winners(GameManager.graph, GameManager.teams)
	var order := MatchRules.ranking(GameManager.graph, GameManager.teams)
	_tell("GAME OVER. Winner: %s. Order: %s" % [" and ".join(won.map(_name)), ", ".join(order.map(_name))])
	await _pause(9.0)
	var bye := await _ask(range(5), "That's the game! PICK = -. SAY = your last words to everyone.", ["-"], 95)
	_tell_all(bye)
	await _line_up("Last words", bye, 11.0)
	print("PARTY DONE, won by %s, %d replies left over" % [_name(won[0]), _log.size() if mode == "replay" else 0])
	get_tree().quit()


func _tell_all(replies: Dictionary) -> void:
	_tell(_quote(replies))


func _quote(replies: Dictionary) -> String:
	return "\n".join(replies.keys().map(func(i: int) -> String: return "%s (player %d): %s" % [_name(i), i + 1, replies[i]["say"]]))


# ---------------------------------------------------------------- speech bubbles
func _bubbles(replies: Dictionary, secs: float) -> void:
	if mode == "live":
		return
	var shown: Array[Control] = []
	for i: int in replies:
		if replies[i]["say"]:
			shown.append(_bubble(Rect2(HudLayout.card_pos(i).x, 772, HudLayout.CARD_SIZE.x, 134), replies[i]["say"], i, 27))
			await _pause(0.3)
	await _pause(secs)
	for b in shown:
		b.queue_free()


## One long speech: a performance, or the host's verdict.
func _speech(who: int, text: String, secs: float) -> void:
	if mode == "live" or text.is_empty():
		return
	var b := _bubble(Rect2(360, 700, 1200, 200), text, who, 38) if who != HOST else _bubble(Rect2(460, 790, 1000, 110), "Host: " + text, who, 36)
	await _pause(secs)
	b.queue_free()


func _bubble(rect: Rect2, text: String, who: int, font_size: int) -> Control:
	var edge := UiKit.GOLD if who == HOST else GameManager.color_of(who)
	var p := UiKit.panel(_layer, rect, UiKit.box(UiKit.PAPER, 22, 6, edge))
	var l := UiKit.label(p, "", Rect2(16, 8, rect.size.x - 32, rect.size.y - 16), font_size, UiKit.INK, UiKit.body(900), HORIZONTAL_ALIGNMENT_CENTER)
	UiKit.fit(l, text, font_size, 18)
	if who != HOST:
		var tail := Polygon2D.new()
		var x := HudLayout.card_center(who).x - rect.position.x
		tail.polygon = PackedVector2Array([Vector2(clampf(x, 40, rect.size.x - 40) - 16, rect.size.y - 3), Vector2(clampf(x, 40, rect.size.x - 40) + 16, rect.size.y - 3), Vector2(x, 916 - rect.position.y)])
		tail.color = edge
		p.add_child(tail)
	p.pivot_offset = Vector2(rect.size.x / 2, rect.size.y)
	p.scale = Vector2.ONE * 0.3
	p.create_tween().tween_property(p, "scale", Vector2.ONE, 0.28).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	return p


## A card with one line from everybody.
func _line_up(title: String, replies: Dictionary, secs: float) -> void:
	if mode == "live":
		return
	var card := UiKit.panel(_layer, Rect2(190, 90, 1540, 900), UiKit.box(UiKit.CREAM, 30))
	UiKit.label(card, title, Rect2(60, 24, 1400, 84), 66, UiKit.BERRY, UiKit.DISPLAY)
	for i: int in replies:
		var token := GameManager.teams[i].token
		var row := UiKit.panel(card, Rect2(50, 124 + i * 150, 1440, 136), UiKit.box(GameManager.color_of(i), 22))
		UiKit.panel(row, Rect2(16, 14, 108, 108), UiKit.box(UiKit.CREAM, 54))
		UiKit.icon(row, token, Rect2(18, 16, 104, 104))
		UiKit.label(row, _name(i), Rect2(146, 12, 390, 66), 48, UiKit.ink_on(token), UiKit.DISPLAY)
		UiKit.label(row, CAST[i], Rect2(146, 74, 400, 46), 25, UiKit.ink_on(token), UiKit.body(900))
		var words := UiKit.label(row, "", Rect2(560, 12, 860, 112), 36, UiKit.ink_on(token), UiKit.body(900))
		UiKit.fit(words, replies[i]["say"], 36, 22)
		row.modulate.a = 0.0
		row.create_tween().tween_property(row, "modulate:a", 1.0, 0.3)
		await _pause(0.6)
	await _pause(secs)
	card.queue_free()
