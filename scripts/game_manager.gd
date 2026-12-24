extends Node
## The match state machine. The board and the HUD listen to its signals; the host's
## keys and buttons call its methods.

enum State { TITLE, SETUP_PLAYERS, ROUND_QUIZ, HOST_INPUT_LOCK, REVEAL_ANSWER, CHOOSE_PATH,
	ROLL_AND_MOVE, OBSTACLE_EFFECT, NEXT_TURN, GAME_OVER }

signal state_changed(state: State)
signal match_started
signal teams_changed
signal question_changed
signal timer_changed
signal move_started(plans: Array[MatchRules.MovePlan])
signal effects_started(plans: Array[MatchRules.MovePlan])
signal quick_test_changed(on: bool)
signal toast(text: String)

const TEAMS_PATH := "res://data/teams.json"
const TOKENS_PATH := "res://data/tokens.json"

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


func _ready() -> void:
	_rng.randomize()
	graph.load_file()
	bank.load_all()
	for e in bank.errors:
		push_warning(e)
	tokens = JSON.parse_string(FileAccess.get_file_as_string(TOKENS_PATH))["tokens"]
	for d: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(TEAMS_PATH))["teams"]:
		var t := TeamState.new()
		t.name = d["name"]
		t.place = d["place"]
		t.token = int(d["token"])
		t.reset(graph.start_id)
		teams.append(t)


func _process(delta: float) -> void:
	if state == State.ROUND_QUIZ and timer_running:
		time_left = maxf(0.0, time_left - delta)
		timer_changed.emit()
		if time_left == 0.0:
			call_answers()
	if quick_test:
		_auto_wait -= delta
		if _auto_wait <= 0.0:
			_auto_wait = 1.2
			_auto_step()


func color_of(team: int) -> Color:
	return Color(tokens[teams[team].token]["color"])


func is_final_round() -> bool:
	return round_no == total_rounds


# ---------------------------------------------------------------- match flow
func go(to: State) -> void:
	state = to
	_auto_wait = 1.2
	state_changed.emit(to)


func open_setup() -> void:
	go(State.SETUP_PLAYERS)


func start_match() -> void:
	_match_seed = _rng.randi()
	order = bank.build_order(total_rounds, _rng)
	total_rounds = order.size()
	round_no = 0
	for t in teams:
		t.reset(graph.start_id)
	match_started.emit()
	_begin_round()


func _begin_round() -> void:
	round_no += 1
	for t in teams:
		t.pick = TeamState.NO_PICK
	_undo.clear()
	_show_question()
	_autosave()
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


## The host's main key: do the obvious next thing.
func advance() -> void:
	match state:
		State.ROUND_QUIZ:
			call_answers()
		State.HOST_INPUT_LOCK:
			lock_in()
		State.REVEAL_ANSWER:
			_find_routes()
			if pending_routes:
				cursor = pending_routes[0]
				go(State.CHOOSE_PATH)
				for i in pending_routes:
					if teams[i].is_ai:
						choose_route(i, _rng.randi_range(0, 1))
			else:
				_roll()
		State.CHOOSE_PATH:
			if pending_routes.any(func(i: int) -> bool: return not _route_chosen(i)):
				toast.emit("%s still needs to pick a route" % teams[cursor].name)
			else:
				_roll()
		State.NEXT_TURN:
			if round_no >= total_rounds or teams.any(func(t: TeamState) -> bool: return t.tile == graph.finish_id):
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


func select_team(team: int) -> void:
	if state == State.HOST_INPUT_LOCK or (state == State.CHOOSE_PATH and team in pending_routes):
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
		if t.pick == question.correct_index:
			t.streak += 1
			t.correct += 1
			t.best_streak = maxi(t.best_streak, t.streak)
		else:
			t.streak = 0
	go(State.REVEAL_ANSWER)
	teams_changed.emit()


## Take back this round's result and fix the answers. Dice stay the same.
func undo() -> void:
	if state == State.HOST_INPUT_LOCK:
		erase_answer()
		return
	if _undo.is_empty() or state not in [State.REVEAL_ANSWER, State.CHOOSE_PATH, State.NEXT_TURN]:
		return
	for i in teams.size():
		teams[i] = TeamState.from_dict(_undo[i])
	_undo.clear()
	_route_picks.clear()
	cursor = 0
	go(State.HOST_INPUT_LOCK)
	teams_changed.emit()
	toast.emit("Round undone. Click a team to change its answer")


# ---------------------------------------------------------------- routes and movement
func _find_routes() -> void:
	pending_routes.clear()
	for i in teams.size():
		if junction_for(i) >= 0:
			pending_routes.append(i)


func junction_for(team: int) -> int:
	var t := teams[team]
	return graph.junction_ahead(t.tile, MatchRules.most_steps(t, _was_correct(t), is_final_round()), t.routes)


func _was_correct(t: TeamState) -> bool:
	return t.pick == question.correct_index


## Routes picked on the current screen can still be changed until the dice roll.
var _route_picks: Dictionary = {}


func route_pick(team: int) -> int:
	return _route_picks.get(team, -1)


func _route_chosen(team: int) -> bool:
	return _route_picks.has(team)


func choose_route(team: int, branch: int) -> void:
	if state != State.CHOOSE_PATH or team not in pending_routes:
		return
	_route_picks[team] = branch
	for i in pending_routes:
		if not _route_chosen(i):
			cursor = i
			break
	teams_changed.emit()


func _roll() -> void:
	for i: int in _route_picks:
		teams[i].routes[junction_for(i)] = _route_picks[i]
	_route_picks.clear()
	plans.clear()
	for i in teams.size():
		plans.append(MatchRules.resolve(graph, teams[i], i, _was_correct(teams[i]),
			_match_seed, round_no, is_final_round()))
	go(State.ROLL_AND_MOVE)
	move_started.emit(plans)


## Called by the board once every token has finished hopping.
func movement_finished() -> void:
	if plans.any(func(p: MatchRules.MovePlan) -> bool: return not p.effect.is_empty()):
		go(State.OBSTACLE_EFFECT)
		effects_started.emit(plans)
	else:
		effects_finished()


func effects_finished() -> void:
	go(State.NEXT_TURN)
	teams_changed.emit()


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
	_show_question()
	_autosave()
	go(State.ROUND_QUIZ)
	teams_changed.emit()


func set_quick_test(on: bool) -> void:
	quick_test = on
	Engine.time_scale = 5.0 if on else 1.0
	quick_test_changed.emit(on)


func _auto_step() -> void:
	match state:
		State.TITLE:
			open_setup()
		State.SETUP_PLAYERS:
			start_match()
		State.HOST_INPUT_LOCK:
			for i in teams.size():
				if teams[i].pick == TeamState.NO_PICK:
					_ai_answer(i)
			lock_in()
		State.CHOOSE_PATH:
			for i in pending_routes:
				if not _route_chosen(i):
					choose_route(i, _rng.randi_range(0, 1))
			advance()
		State.GAME_OVER:
			set_quick_test(false)
		_:
			advance()


func _ai_answer(team: int) -> void:
	set_pick(team, question.correct_index if _rng.randf() < 0.65 else _rng.randi_range(0, 3))


# ---------------------------------------------------------------- autosave
func _autosave() -> void:
	if quick_test:
		return
	var data := {"seed": _match_seed, "round": round_no, "rounds": total_rounds, "timer": timer_seconds,
		"order": order.map(func(q: QuestionData) -> String: return q.id),
		"teams": teams.map(func(t: TeamState) -> Dictionary: return t.to_dict())}
	var f := FileAccess.open(save_path, FileAccess.WRITE)
	if f:
		f.store_var(data)


func has_autosave() -> bool:
	return FileAccess.file_exists(save_path)


func resume_match() -> void:
	var data: Dictionary = FileAccess.open(save_path, FileAccess.READ).get_var()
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
	match_started.emit()
	_begin_round()


func _forget_autosave() -> void:
	if has_autosave() and not quick_test:
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
