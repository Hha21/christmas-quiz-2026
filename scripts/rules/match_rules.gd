class_name MatchRules
extends RefCounted
## Dice, movement and scoring, kept apart from the graphics so they can be tested quickly.

const WRONG_STEP := 1
## A team this far behind the leader gets the wind at its back.
const TAILWIND_GAP := 9
const TAILWIND := 2


## What happens to one team when the dice are rolled.
class MovePlan:
	extends RefCounted
	var team := 0
	var correct := false
	var dice: Array[int] = []
	var extras: Array[Dictionary] = []   # {"text": "Hot streak", "steps": 1}, for the scoreboard
	var steps := 0
	var path: Array[int] = []
	var backwards := false


static func streak_bonus(streak: int) -> int:
	return clampi(streak - 1, 0, 2)


## Luck depends only on the match, the round and what it is for, so Undo never changes it.
static func luck(match_seed: int, round_no: int, what: Variant) -> RandomNumberGenerator:
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([match_seed, round_no, what])
	return rng


static func dice_count(final_round: bool, news: String) -> int:
	return 2 if final_round or news == "aurora" else 1


## The furthest a team could get this round, so the host is only asked about forks that matter.
static func most_steps(t: TeamState, was_correct: bool, final_round: bool, news: String, tailwind: bool) -> int:
	if not was_correct:
		return 0 if news == "hijack" else WRONG_STEP + int(news == "power_cut") + int(tailwind)
	var extra: int = {"hijack": 2, "power_cut": 1, "blizzard": -2}.get(news, 0)
	return 6 * dice_count(final_round, news) + streak_bonus(t.streak) + t.boost + extra + (TAILWIND if tailwind else 0)


## Which teams are far enough behind for a tailwind. Work this out before anybody moves.
static func tailwinds(graph: BoardGraph, teams: Array[TeamState]) -> Array[bool]:
	var left := teams.map(func(t: TeamState) -> int: return graph.steps_to_finish(t.tile))
	var windy: Array[bool] = []
	for steps: int in left:
		windy.append(steps - int(left.min()) >= TAILWIND_GAP)
	return windy


## Moves the team and returns the plan for the board to animate.
## `lights_saved` only matters in a power cut: did enough teams answer correctly?
static func roll(graph: BoardGraph, t: TeamState, index: int, was_correct: bool, match_seed: int,
		round_no: int, final_round: bool, news := "", lights_saved := false, tailwind := false) -> MovePlan:
	var p := MovePlan.new()
	p.team = index
	p.correct = was_correct
	if not was_correct:
		if news == "hijack":
			p.backwards = true
			p.steps = 2
			p.extras.append({"text": "The Baron's penalty", "steps": -2})
			p.path = t.go_back(2)
			return p
		p.steps = WRONG_STEP
		if news == "power_cut" and lights_saved:
			p.steps += 1
			p.extras.append({"text": "Lights are back", "steps": 1})
		if tailwind:
			_extra(p, "Tailwind", 1)
	else:
		var rng := luck(match_seed, round_no, index)
		for i in dice_count(final_round, news):
			p.dice.append(rng.randi_range(1, 6))
			p.steps += p.dice[-1]
		_extra(p, "Hot streak", streak_bonus(t.streak))
		_extra(p, "Hot cocoa" if t.boost > 0 else "Sticky toffee", t.boost)
		t.boost = 0
		if tailwind:
			_extra(p, "Tailwind", TAILWIND)
		match news:
			"blizzard":
				_extra(p, "Blizzard", -2)
			"hijack":
				_extra(p, "Beat the Baron", 2)
			"power_cut":
				_extra(p, "Lights are back" if lights_saved else "In the dark", 1 if lights_saved else -1)
		p.steps = maxi(p.steps, 1)
	p.path = graph.walk(t.tile, p.steps, t.routes)
	t.go_forward(p.path)
	return p


static func _extra(p: MovePlan, text: String, steps: int) -> void:
	if steps != 0:
		p.extras.append({"text": text, "steps": steps})
		p.steps += steps


## Team numbers from first to last: furthest along, then most correct, then longest streak.
static func ranking(graph: BoardGraph, teams: Array[TeamState]) -> Array[int]:
	var order: Array[int] = []
	order.assign(range(teams.size()))
	order.sort_custom(func(a: int, b: int) -> bool:
		var ka := _score(graph, teams[a])
		var kb := _score(graph, teams[b])
		return ka > kb if ka != kb else a < b)
	return order


static func _score(graph: BoardGraph, t: TeamState) -> Array:
	return [-graph.steps_to_finish(t.tile), t.correct, t.best_streak]


## Usually one team. More than one means a shared win.
static func winners(graph: BoardGraph, teams: Array[TeamState]) -> Array[int]:
	var order := ranking(graph, teams)
	var top := _score(graph, teams[order[0]])
	return order.filter(func(i: int) -> bool: return _score(graph, teams[i]) == top)
