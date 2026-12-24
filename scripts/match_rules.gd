class_name MatchRules
extends RefCounted
## The rules of movement, kept apart from the graphics so they can be tested quickly.

const WRONG_HOP := 1
const DRIFT_PENALTY := 2
const GIFT_HOP := 2


## What happens to one team this round.
class MovePlan:
	extends RefCounted
	var team := 0
	var correct := false
	var dice: Array[int] = []
	var bonus := 0
	var drift := 0
	var steps := 0
	var path: Array[int] = []
	var effect := ""
	var effect_path: Array[int] = []


static func streak_bonus(streak: int) -> int:
	return clampi(streak - 1, 0, 2)


## Dice depend only on the match, round and team, so an Undo never changes anyone's roll.
static func roll(match_seed: int, round_no: int, team: int, count: int) -> Array[int]:
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([match_seed, round_no, team])
	var dice: Array[int] = []
	for i in count:
		dice.append(rng.randi_range(1, 6))
	return dice


static func dice_count(final_round: bool) -> int:
	return 2 if final_round else 1


static func most_steps(t: TeamState, was_correct: bool, final_round: bool) -> int:
	return 6 * dice_count(final_round) + streak_bonus(t.streak) if was_correct else WRONG_HOP


## Moves the team and returns the plan for the board to animate.
static func resolve(graph: BoardGraph, t: TeamState, index: int, was_correct: bool,
		match_seed: int, round_no: int, final_round: bool) -> MovePlan:
	var p := MovePlan.new()
	p.team = index
	p.correct = was_correct
	if was_correct:
		p.dice = roll(match_seed, round_no, index, dice_count(final_round))
		p.bonus = streak_bonus(t.streak)
		for d in p.dice:
			p.steps += d
		p.steps += p.bonus
		if t.drifted:
			p.drift = mini(DRIFT_PENALTY, p.steps - 1)
			p.steps -= p.drift
			t.drifted = false
	else:
		p.steps = WRONG_HOP
	p.path = graph.walk(t.tile, p.steps, t.routes)
	t.trail.append_array(p.path)
	t.tile = t.trail[-1]
	_apply_tile(graph, t, p)
	return p


## Tile effects happen once. Landing on another special tile does not set off a chain.
static func _apply_tile(graph: BoardGraph, t: TeamState, p: MovePlan) -> void:
	match graph.tiles[t.tile].type:
		"ice":
			p.effect = "ice"
			p.effect_path = graph.walk(t.tile, 1, t.routes)
		"gift":
			p.effect = "gift"
			p.effect_path = graph.walk(t.tile, GIFT_HOP, t.routes)
		"gust":
			p.effect = "gust"
			if t.trail.size() > 1:
				t.trail.pop_back()
				p.effect_path = [t.trail[-1]]
				t.tile = t.trail[-1]
			return
		"drift":
			p.effect = "drift"
			t.drifted = true
			return
	t.trail.append_array(p.effect_path)
	t.tile = t.trail[-1]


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
