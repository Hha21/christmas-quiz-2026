extends Node
## The match state machine. The stage and the HUD listen to its signals; the host's
## keys and buttons call its methods.

enum State { TITLE, SETUP_PLAYERS, INTRO, NEWS_FLASH, ROUND_QUIZ, HOST_INPUT_LOCK, REVEAL_ANSWER, CHOOSE_PATH,
	ROLL_AND_MOVE, OBSTACLE_EFFECT, NEXT_TURN, GAME_OVER }

signal state_changed(state: State)
signal match_started
signal teams_changed
signal question_changed
signal timer_changed
signal move_started(plans: Array[MatchRules.MovePlan])
## An event begins. If beat.ask is set, it waits for the host to choose.
signal beat_started(beat: Beat)
## The result is decided. The stage acts it out and then calls beat_finished.
signal beat_resolved(beat: Beat)
## Something was taken back: put every token where its team now stands.
signal board_reset
## The stage tells the event card what to say, and spins a row of words that stops on one of them.
signal caption(text: String)
signal reel(words: PackedStringArray, stop: int, secs: float)
## One big word in the middle of the screen, or "" to clear it.
signal shout(word: String)
signal quick_test_changed(on: bool)
signal toast(text: String)

## Your own teams, if you make this file. Git ignores it, so they stay on your computer.
const TEAMS_PATH := "res://data/teams.json"
const PUBLIC_TEAMS_PATH := "res://data/teams_public.json"
const TOKENS_PATH := "res://data/tokens.json"
const WORDS_PATH := "res://data/challenges.json"
## If a scene on the board ever takes longer than this, carry on without it.
const STUCK_AFTER := 25.0
const FEWEST_TEAMS := 2
const UNDOABLE: Array[State] = [State.REVEAL_ANSWER, State.CHOOSE_PATH, State.ROLL_AND_MOVE, State.OBSTACLE_EFFECT, State.NEXT_TURN]

var state := State.TITLE
## Tests point this somewhere else, so they never touch a real match.
var save_path := "user://autosave.dat"
var graph := BoardGraph.new()
var bank := QuestionBank.new()
var tokens: Array = []
var teams: Array[TeamState] = []

var total_rounds := 12
var timer_seconds := 30.0
var round_no := 0
var order: Array[QuestionData] = []
var question: QuestionData
var plans: Array[MatchRules.MovePlan] = []
## This round's news, or "".
var news := ""
## The event being played, or null.
var beat: Beat
## Which team the next typed answer or route belongs to.
var cursor := 0
var pending_routes: Array[int] = []
var time_left := 0.0
var timer_running := false
var quick_test := false

var _match_seed := 0
var _rng := RandomNumberGenerator.new()
var _undo: Array[Dictionary] = []
var _auto_wait := 0.0
var _busy_for := 0.0
var _news_plan: Array[String] = []
var _landings: Array[int] = []
## Routes picked on the current screen. They can be changed until the dice roll.
var _route_picks: Dictionary = {}
var _words: Dictionary = {}
## Dares and jokes already used, with the round and team they were used for.
var _told: Dictionary = {}


func _ready() -> void:
	_rng.randomize()
	graph.load_file()
	bank.load_all()
	for e in bank.errors:
		push_warning(e)
	_words = JSON.parse_string(FileAccess.get_file_as_string(WORDS_PATH))
	tokens = JSON.parse_string(FileAccess.get_file_as_string(TOKENS_PATH))["tokens"]
	if not _use_teams(Settings.teams):
		use_first_teams()
	total_rounds = Settings.rounds
	timer_seconds = Settings.timer


func _process(delta: float) -> void:
	if state == State.ROUND_QUIZ and timer_running:
		time_left = maxf(0.0, time_left - delta)
		timer_changed.emit()
		if time_left == 0.0:
			call_answers()
	_watch_for_trouble(delta)
	if quick_test:
		_auto_wait -= delta
		if _auto_wait <= 0.0:
			_auto_wait = 1.2
			_auto_step()


# ---------------------------------------------------------------- who is playing
## The teams a new copy of the game starts with.
func use_first_teams() -> void:
	var path := TEAMS_PATH if FileAccess.file_exists(TEAMS_PATH) else PUBLIC_TEAMS_PATH
	_use_teams(JSON.parse_string(FileAccess.get_file_as_string(path))["teams"])


## Returns false, and changes nothing, if the list could not make a match.
func _use_teams(list: Array) -> bool:
	var fresh: Array[TeamState] = []
	var taken := {}
	for d: Variant in list:
		if d is not Dictionary:
			return false
		var token := int(d.get("token", -1))
		if token < 0 or token >= tokens.size() or taken.has(token):
			return false
		taken[token] = true
		var t := TeamState.new()
		t.name = str(d.get("name", ""))
		t.place = str(d.get("place", ""))
		t.token = token
		t.is_ai = bool(d.get("is_ai", false))
		t.reset(graph.start_id)
		fresh.append(t)
	if fresh.size() < FEWEST_TEAMS:
		return false
	teams = fresh
	return true


func can_add_team() -> bool:
	return state == State.SETUP_PLAYERS and teams.size() < tokens.size()


## A new team gets the first token nobody has, and is called after it until someone types a name.
func add_team() -> void:
	if not can_add_team():
		return
	var t := TeamState.new()
	while teams.any(func(other: TeamState) -> bool: return other.token == t.token):
		t.token += 1
	t.name = tokens[t.token]["label"]
	t.reset(graph.start_id)
	teams.append(t)


func can_remove_team() -> bool:
	return state == State.SETUP_PLAYERS and teams.size() > FEWEST_TEAMS


func remove_team(team: int) -> void:
	if can_remove_team():
		teams.remove_at(team)


func _remember_teams() -> void:
	for t in teams:
		t.name = t.name.strip_edges()
		if t.name.is_empty():
			t.name = tokens[t.token]["label"]
	Settings.put("teams", teams.map(func(t: TeamState) -> Dictionary:
		return {"name": t.name, "place": t.place, "token": t.token, "is_ai": t.is_ai}))


func color_of(team: int) -> Color:
	return Color(tokens[teams[team].token]["color"])


func is_final_round() -> bool:
	return round_no == total_rounds


## True while the board is acting something out.
func is_busy() -> bool:
	return state in [State.INTRO, State.ROLL_AND_MOVE] or (beat != null and not is_waiting())


## True while an event needs the host to choose a team or judge a dare.
func is_waiting() -> bool:
	return beat != null and beat.ask != Beat.Ask.NOTHING and not beat.decided


# ---------------------------------------------------------------- match flow
func go(to: State) -> void:
	state = to
	_auto_wait = 1.2
	_busy_for = 0.0
	Engine.time_scale = _pace()
	state_changed.emit(to)


func open_setup() -> void:
	go(State.SETUP_PLAYERS)


func start_match() -> void:
	_remember_teams()
	_match_seed = _rng.randi()
	total_rounds = Settings.rounds
	timer_seconds = Settings.timer
	order = bank.build_order(total_rounds, _rng)
	total_rounds = order.size()
	round_no = 0
	for t in teams:
		t.reset(graph.start_id)
	_open_match()
	go(State.INTRO)


func _open_match() -> void:
	_news_plan = Events.news_plan(total_rounds, Settings.mayhem, Settings.cameras, MatchRules.luck(_match_seed, 0, "news"))
	_told.clear()
	_undo.clear()
	beat = null
	match_started.emit()
	teams_changed.emit()


## Called by the stage when the opening scene ends, or by the host to skip it.
func intro_finished() -> void:
	if state == State.INTRO:
		_begin_round()


func _begin_round() -> void:
	round_no += 1
	news = _news_plan[round_no]
	for t in teams:
		t.pick = TeamState.NO_PICK
	_undo.clear()
	_autosave()
	teams_changed.emit()
	if news.is_empty():
		_ask_question()
		return
	go(State.NEWS_FLASH)
	if Events.is_instant(news):
		_start_beat(news, -1)


func _ask_question() -> void:
	_show_question()
	go(State.ROUND_QUIZ)
	teams_changed.emit()


func _show_question() -> void:
	question = order[round_no - 1]
	if not quick_test:
		bank.mark_used(question)
	time_left = timer_seconds
	timer_running = timer_seconds > 0.0
	question_changed.emit()
	timer_changed.emit()


## Run the current scene at four times the speed.
func hurry() -> void:
	Engine.time_scale = _pace() * 4.0


func _pace() -> float:
	return 5.0 if quick_test else 1.0


## The host's main key: do the obvious next thing.
func advance() -> void:
	if is_busy() and state != State.INTRO:
		hurry()
		return
	match state:
		State.INTRO:
			intro_finished()
		State.NEWS_FLASH:
			if beat == null:
				_ask_question()
		State.ROUND_QUIZ:
			call_answers()
		State.HOST_INPUT_LOCK:
			lock_in()
		State.REVEAL_ANSWER:
			_leave_reveal()
		State.CHOOSE_PATH:
			if pending_routes.any(func(i: int) -> bool: return not _route_picks.has(i)):
				toast.emit("%s still needs to pick a route" % teams[cursor].name)
			else:
				_roll()
		State.NEXT_TURN:
			if round_no >= total_rounds or Turn.someone_finished(graph, teams):
				_forget_autosave()
				go(State.GAME_OVER)
			else:
				_begin_round()


func call_answers() -> void:
	if state != State.ROUND_QUIZ:
		return
	timer_running = false
	cursor = 0
	go(State.HOST_INPUT_LOCK)
	for i in teams.size():
		if teams[i].is_ai:
			_ai_answer(i)


# ---------------------------------------------------------------- answers
func set_pick(team: int, choice: int) -> void:
	if state != State.HOST_INPUT_LOCK:
		return
	teams[team].pick = choice
	_move_cursor(team)
	teams_changed.emit()


func type_answer(choice: int) -> void:
	if cursor >= 0:
		set_pick(cursor, choice)


## Clear one answer: the selected team's if it has one, otherwise the one before it.
func erase_answer() -> void:
	if state != State.HOST_INPUT_LOCK:
		return
	var i := cursor if cursor >= 0 else teams.size()
	if i == teams.size() or teams[i].pick == TeamState.NO_PICK:
		i -= 1
	if i < 0:
		return
	teams[i].pick = TeamState.NO_PICK
	cursor = i
	teams_changed.emit()


## Clicking a team's card selects it, or picks it when an event asks for a team.
func select_team(team: int) -> void:
	if is_waiting() and beat.ask == Beat.Ask.TEAM:
		choose(team)
	elif state == State.HOST_INPUT_LOCK or (state == State.CHOOSE_PATH and team in pending_routes):
		cursor = team
		teams_changed.emit()


func all_answered() -> bool:
	return teams.all(func(t: TeamState) -> bool: return t.pick != TeamState.NO_PICK)


func _move_cursor(from: int) -> void:
	cursor = -1
	for k in range(1, teams.size() + 1):
		var i := (from + k) % teams.size()
		if teams[i].pick == TeamState.NO_PICK:
			cursor = i
			return


func lock_in() -> void:
	if not all_answered():
		toast.emit("Still waiting for %s" % teams[cursor].name)
		return
	_undo.clear()
	for t in teams:
		_undo.append(t.to_dict())
	for t in teams:
		if _was_correct(t):
			t.streak += 1
			t.correct += 1
			t.best_streak = maxi(t.best_streak, t.streak)
		else:
			t.streak = 0
	go(State.REVEAL_ANSWER)
	teams_changed.emit()


## Take back this round's result, even while tokens are moving, and fix the answers. Dice stay the same.
func undo() -> void:
	if state == State.HOST_INPUT_LOCK:
		erase_answer()
		return
	if _undo.is_empty() or state not in UNDOABLE:
		return
	for i in teams.size():
		teams[i] = TeamState.from_dict(_undo[i])
	_undo.clear()
	_route_picks.clear()
	_landings.clear()
	beat = null
	cursor = 0
	board_reset.emit()
	go(State.HOST_INPUT_LOCK)
	teams_changed.emit()
	toast.emit("Round undone. Click a team to change its answer")


func _was_correct(t: TeamState) -> bool:
	return t.pick == question.correct_index


## How many teams got this round's question right.
func right_answers() -> int:
	return teams.filter(_was_correct).size()


# ---------------------------------------------------------------- routes and movement
func _leave_reveal() -> void:
	pending_routes.clear()
	for i in teams.size():
		if junction_for(i) >= 0:
			pending_routes.append(i)
	if pending_routes.is_empty():
		_roll()
		return
	cursor = pending_routes[0]
	go(State.CHOOSE_PATH)
	for i in pending_routes:
		if teams[i].is_ai:
			choose_route(i, _rng.randi_range(0, 1))


func junction_for(team: int) -> int:
	var t := teams[team]
	var windy := MatchRules.tailwinds(graph, teams)[team]
	return graph.junction_ahead(t.tile, MatchRules.most_steps(t, _was_correct(t), is_final_round(), news, windy), t.routes)


func route_pick(team: int) -> int:
	return _route_picks.get(team, -1)


func choose_route(team: int, branch: int) -> void:
	if state != State.CHOOSE_PATH or team not in pending_routes:
		return
	_route_picks[team] = branch
	for i in pending_routes:
		if not _route_picks.has(i):
			cursor = i
			break
	teams_changed.emit()


func _roll() -> void:
	for i: int in _route_picks:
		teams[i].routes[junction_for(i)] = _route_picks[i]
	_route_picks.clear()
	plans.clear()
	var windy := MatchRules.tailwinds(graph, teams)
	var lights_saved := right_answers() >= Events.lights_needed(teams.size())
	for i in teams.size():
		plans.append(MatchRules.roll(graph, teams[i], i, _was_correct(teams[i]),
			_match_seed, round_no, is_final_round(), news, lights_saved, windy[i]))
	_landings = Turn.landings(graph, teams, plans)
	go(State.ROLL_AND_MOVE)
	move_started.emit(plans)


## Called by the stage once every token has finished hopping.
func movement_finished() -> void:
	if state == State.ROLL_AND_MOVE:
		teams_changed.emit()
		_next_beat()


# ---------------------------------------------------------------- events
func _next_beat() -> void:
	beat = null
	var rider := Turn.sleigh_rider(graph, teams)
	if rider >= 0:
		_start_beat("sleigh", rider)
		return
	while _landings:
		var team: int = _landings.pop_front()
		# an earlier event may have moved this team off its tile
		if teams[team].tile == plans[team].path[-1]:
			_start_beat(graph.tiles[teams[team].tile].type, team)
			return
	if state == State.NEWS_FLASH:
		_ask_question()
	else:
		go(State.NEXT_TURN)
		teams_changed.emit()


func _start_beat(kind: String, team: int) -> void:
	beat = Events.draw(kind, team, graph, teams, MatchRules.luck(_match_seed, round_no, [kind, team]), _fresh_words(team))
	if beat.words.has("text") or beat.words.has("ask"):
		_told[beat.words.get("text", beat.words.get("ask"))] = [round_no, team]
	if state != State.NEWS_FLASH:
		go(State.OBSTACLE_EFFECT)
	_auto_wait = 1.2
	_busy_for = 0.0
	beat_started.emit(beat)
	if beat.ask == Beat.Ask.NOTHING:
		_resolve()


## Leaves out dares and jokes this match has already used, unless that would leave none.
func _fresh_words(team: int) -> Dictionary:
	var fresh := {}
	for list: String in _words:
		var unused: Array = _words[list].filter(func(w: Dictionary) -> bool:
			return _told.get(w.get("text", w.get("ask")), [round_no, team]) == [round_no, team])
		fresh[list] = unused if unused else _words[list]
	return fresh


## The host picks a team, or answers yes (1) or no (0). -1 means nobody, for treasure hunts.
func choose(value: int) -> void:
	if not is_waiting():
		return
	if beat.ask == Beat.Ask.TEAM and value not in beat.options and not (value < 0 and beat.kind == "scavenger"):
		return
	beat.choice = value
	_resolve()


func _resolve() -> void:
	beat.decided = true
	Engine.time_scale = _pace()
	_auto_wait = 1.2
	_busy_for = 0.0
	Events.resolve(beat, graph, teams)
	beat_resolved.emit(beat)


## Called by the stage when an event has been acted out.
func beat_finished() -> void:
	if beat and beat.decided:
		teams_changed.emit()
		_next_beat()


## A scene that never ends must not end the party: put the tokens in place and carry on.
func _watch_for_trouble(delta: float) -> void:
	if not is_busy():
		return
	_busy_for += delta
	if _busy_for < STUCK_AFTER:
		return
	push_warning("A scene got stuck in state %s, event %s" % [State.keys()[state], beat.kind if beat else "none"])
	_busy_for = 0.0
	board_reset.emit()
	match state:
		State.INTRO:
			intro_finished()
		State.ROLL_AND_MOVE:
			movement_finished()
		_:
			beat_finished()


# ---------------------------------------------------------------- host tools
func toggle_timer() -> void:
	if state == State.ROUND_QUIZ:
		timer_running = not timer_running
		timer_changed.emit()


## Swap the current question for a fresh one from the same category.
func swap_question() -> void:
	if state not in [State.ROUND_QUIZ, State.HOST_INPUT_LOCK]:
		return
	var fresh := bank.pick(question.category, order, _rng)
	if fresh == null:
		return
	order[round_no - 1] = fresh
	for t in teams:
		t.pick = TeamState.NO_PICK
	_autosave()
	_ask_question()


func set_quick_test(on: bool) -> void:
	quick_test = on
	Engine.time_scale = _pace()
	quick_test_changed.emit(on)


func _auto_step() -> void:
	if is_waiting():
		choose(beat.options[_rng.randi_range(0, beat.options.size() - 1)] if beat.options else _rng.randi_range(0, 1))
		return
	match state:
		State.TITLE:
			open_setup()
		State.SETUP_PLAYERS:
			start_match()
		State.INTRO, State.ROLL_AND_MOVE, State.OBSTACLE_EFFECT:
			pass
		State.HOST_INPUT_LOCK:
			for i in teams.size():
				if teams[i].pick == TeamState.NO_PICK:
					_ai_answer(i)
			lock_in()
		State.CHOOSE_PATH:
			for i in pending_routes:
				if not _route_picks.has(i):
					choose_route(i, _rng.randi_range(0, 1))
			advance()
		State.GAME_OVER:
			set_quick_test(false)
		_:
			advance()


func _ai_answer(team: int) -> void:
	set_pick(team, question.correct_index if _rng.randf() < 0.65 else _rng.randi_range(0, 3))


# ---------------------------------------------------------------- autosave
## Saved at the start of each round, before any news, so a resumed round plays out the same way.
func _autosave() -> void:
	if quick_test:
		return
	var data := {"seed": _match_seed, "round": round_no, "rounds": total_rounds, "timer": timer_seconds,
		"news": _news_plan, "order": order.map(func(q: QuestionData) -> String: return q.id),
		"teams": teams.map(func(t: TeamState) -> Dictionary: return t.to_dict())}
	if not MatchSave.write(save_path, data):
		push_warning("Could not save the match")


func has_autosave() -> bool:
	return not MatchSave.read(save_path).is_empty()


func resume_match() -> void:
	var data := MatchSave.read(save_path)
	if data.is_empty():
		return
	order.clear()
	for id: String in data["order"]:
		var q := bank.by_id(id)
		order.append(q if q else bank.pick("trivia", order, _rng))
	_match_seed = data["seed"]
	total_rounds = data["rounds"]
	timer_seconds = data["timer"]
	teams.clear()
	for d: Dictionary in data["teams"]:
		teams.append(TeamState.from_dict(d))
	round_no = data["round"] - 1
	_open_match()
	_news_plan.assign(data["news"])
	board_reset.emit()
	_begin_round()


func _forget_autosave() -> void:
	if not quick_test:
		MatchSave.forget(save_path)
