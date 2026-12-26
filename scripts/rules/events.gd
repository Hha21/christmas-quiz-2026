class_name Events
extends RefCounted
## What happens on special tiles, and the news that shakes up a whole round.
## `draw` decides the luck, then `resolve` applies the result once the host has made any choice.

const TILE_EVENTS: PackedStringArray = ["present", "humbug", "snowball", "train", "toboggan", "yeti",
	"wheel", "camera", "cracker", "cocoa", "ice", "santa"]
const WEDGES: PackedStringArray = ["forward3", "present", "jackpot", "rivals", "back2", "presents2", "everyone", "overtake"]
const NEWS: PackedStringArray = ["aurora", "shake", "hijack", "flypast", "blizzard", "scavenger", "power_cut", "raid"]


## How many teams must answer correctly to bring the lights back in a power cut: 3 of 5, or both of 2.
static func lights_needed(teams: int) -> int:
	return ceili(teams * 0.6)


# ---------------------------------------------------------------- drawing
static func draw(kind: String, team: int, graph: BoardGraph, teams: Array[TeamState], rng: RandomNumberGenerator,
		words: Dictionary) -> Beat:
	var b := Beat.new()
	b.kind = kind
	b.team = team
	var others: Array[int] = []
	for i in teams.size():
		if i != team:
			others.append(i)
	match kind:
		"humbug":
			b.card = _pick(rng, {"shove": 32, "swap": 22, "toffee": 22, "soft": 24})
			if b.card != "soft" and teams[team].presents > 0:
				b.card = "steal"
				b.shielded = true
			elif b.card == "swap":
				b.other = _swap_partner(graph, teams, team)
		"snowball", "santa":
			b.ask = Beat.Ask.TEAM
			b.options = others.filter(func(i: int) -> bool: return not _home(graph, teams[i]))
			if b.options.is_empty():
				b.options = others
		"yeti":
			b.card = "bribe" if teams[team].presents > 0 else ("fling" if rng.randf() < 0.55 else "grump")
		"wheel":
			b.wedge = rng.randi_range(0, WEDGES.size() - 1)
			b.card = WEDGES[b.wedge]
			if b.card == "overtake":
				b.other = _team_ahead(graph, teams, team)
		"camera":
			b.ask = Beat.Ask.JUDGE
			b.words = _any(rng, words["dares"])
		"cracker":
			b.other = others[rng.randi_range(0, others.size() - 1)]
			b.card = "win" if rng.randf() < 0.5 else "lose"
			b.words = _any(rng, words["jokes"])
		"ice":
			b.card = "glide" if rng.randf() < 0.6 else "crack"
		"shake":
			b.words = {"shift": teams.map(func(_t: TeamState) -> int: return [-2, -1, 1, 2, 2][rng.randi_range(0, 4)])}
		"flypast", "raid":
			var order := MatchRules.ranking(graph, teams)
			b.other = order[-1] if kind == "flypast" else order[0]
		"scavenger":
			b.ask = Beat.Ask.TEAM
			b.options.assign(range(teams.size()))
			b.words = _any(rng, words["treasures"])
	return b


static func _pick(rng: RandomNumberGenerator, weights: Dictionary) -> String:
	var total := 0
	for key: String in weights:
		total += int(weights[key])
	var n := rng.randf() * total
	for key: String in weights:
		n -= weights[key]
		if n <= 0.0:
			return key
	return weights.keys()[-1]


static func _any(rng: RandomNumberGenerator, list: Array) -> Dictionary:
	return list[rng.randi_range(0, list.size() - 1)]


## A team that has reached the workshop is safe from everybody.
static func _home(graph: BoardGraph, t: TeamState) -> bool:
	return t.tile == graph.finish_id


## The nearest team behind. A team in last place swaps with the one ahead instead: the Baron's plan backfires.
static func _swap_partner(graph: BoardGraph, teams: Array[TeamState], team: int) -> int:
	var order := MatchRules.ranking(graph, teams)
	var at := order.find(team)
	return order[at + 1] if at + 1 < order.size() else _team_ahead(graph, teams, team)


## The next team ahead that is still on the trail, or -1.
static func _team_ahead(graph: BoardGraph, teams: Array[TeamState], team: int) -> int:
	var order := MatchRules.ranking(graph, teams)
	var at := order.find(team)
	return order[at - 1] if at > 0 and not _home(graph, teams[order[at - 1]]) else -1


# ---------------------------------------------------------------- resolving
static func resolve(b: Beat, graph: BoardGraph, teams: Array[TeamState]) -> void:
	match b.kind:
		"present":
			_give(b, teams, b.team, 1)
		"sleigh":
			_give(b, teams, b.team, -TeamState.SACK_FULL)
			_forward(b, graph, teams, b.team, 6, "fly")
		"humbug":
			match b.card:
				"steal":
					_give(b, teams, b.team, -1)
				"shove":
					_back(b, graph, teams, b.team, 3, "shove")
				"swap":
					if b.other >= 0:
						_swap(b, teams, b.team, b.other)
				"toffee":
					_boost(b, teams, b.team, -2)
				"soft":
					_give(b, teams, b.team, 1)
					_forward(b, graph, teams, b.team, 3, "carried")
		"snowball":
			if teams[b.choice].presents > 0:
				_give(b, teams, b.choice, -1)
			else:
				_back(b, graph, teams, b.choice, 2, "shove")
		"santa":
			_give(b, teams, b.team, 1)
			_give(b, teams, b.choice, 1)
		"train":
			_forward(b, graph, teams, b.team, _steps_between(graph, teams[b.team]), "train")
		"toboggan":
			_back(b, graph, teams, b.team, 4, "toboggan")
			_give(b, teams, b.team, 1)
		"yeti":
			match b.card:
				"bribe":
					_give(b, teams, b.team, -1)
					_forward(b, graph, teams, b.team, 5, "thrown")
				"fling":
					_forward(b, graph, teams, b.team, 4, "thrown")
				"grump":
					_back(b, graph, teams, b.team, 3, "thrown")
		"wheel":
			_spin(b, graph, teams)
		"camera":
			_forward(b, graph, teams, b.team, 3 if b.choice == 1 else 1, "hop")
		"cracker":
			_forward(b, graph, teams, b.team if b.card == "win" else b.other, 2, "hop")
		"cocoa":
			_boost(b, teams, b.team, 2)
		"ice":
			if b.card == "glide":
				_forward(b, graph, teams, b.team, 2, "slide")
			else:
				_back(b, graph, teams, b.team, 1, "slide")
		"shake":
			for i in teams.size():
				var shift: int = b.words["shift"][i]
				if shift > 0:
					_forward(b, graph, teams, i, shift, "bounce")
				else:
					_back(b, graph, teams, i, -shift, "bounce")
		"flypast":
			_give(b, teams, b.other, 1)
			_forward(b, graph, teams, b.other, 3, "hop")
		"raid":
			if teams[b.other].presents > 0:
				b.card = "loot"
				_give(b, teams, b.other, -teams[b.other].presents)
			else:
				b.card = "shove"
				_back(b, graph, teams, b.other, 3, "shove")
		"scavenger":
			if b.choice >= 0:
				_give(b, teams, b.choice, 1)
				_forward(b, graph, teams, b.choice, 1, "hop")


static func _spin(b: Beat, graph: BoardGraph, teams: Array[TeamState]) -> void:
	match b.card:
		"forward3":
			_forward(b, graph, teams, b.team, 3, "hop")
		"present":
			_give(b, teams, b.team, 1)
		"jackpot":
			_forward(b, graph, teams, b.team, 6, "hop")
		"rivals":
			for i in teams.size():
				if i != b.team:
					_back(b, graph, teams, i, 1, "shove")
		"back2":
			_back(b, graph, teams, b.team, 2, "shove")
		"presents2":
			_give(b, teams, b.team, 2)
		"everyone":
			for i in teams.size():
				_forward(b, graph, teams, i, 2, "hop")
		"overtake":
			if b.other >= 0:
				_swap(b, teams, b.team, b.other)
			else:
				_forward(b, graph, teams, b.team, 2, "hop")


static func _add(b: Beat, team: int, path: Array[int], style: String) -> void:
	if path:
		var m := Beat.Move.new()
		m.team = team
		m.path = path
		m.style = style
		b.moves.append(m)


static func _forward(b: Beat, graph: BoardGraph, teams: Array[TeamState], team: int, steps: int, style: String) -> void:
	var path := graph.walk(teams[team].tile, steps, teams[team].routes)
	teams[team].go_forward(path)
	_add(b, team, path, style)


static func _back(b: Beat, graph: BoardGraph, teams: Array[TeamState], team: int, steps: int, style: String) -> void:
	if not _home(graph, teams[team]):
		_add(b, team, teams[team].go_back(steps), style)


static func _give(b: Beat, teams: Array[TeamState], team: int, count: int) -> void:
	var before := teams[team].presents
	teams[team].presents = clampi(before + count, 0, TeamState.SACK_FULL)
	b.presents[team] = teams[team].presents - before


static func _boost(b: Beat, teams: Array[TeamState], team: int, amount: int) -> void:
	teams[team].boost = clampi(teams[team].boost + amount, -2, 4)
	b.boosts[team] = amount


static func _swap(b: Beat, teams: Array[TeamState], one: int, two: int) -> void:
	var a := teams[one]
	var c := teams[two]
	var trail := a.trail
	a.trail = c.trail
	c.trail = trail
	var routes := a.routes
	a.routes = c.routes
	c.routes = routes
	a.tile = a.trail[-1]
	c.tile = c.trail[-1]
	_add(b, one, [a.tile] as Array[int], "swap")
	_add(b, two, [c.tile] as Array[int], "swap")


static func _steps_between(graph: BoardGraph, t: TeamState) -> int:
	return maxi(graph.steps_to_finish(t.tile) - graph.steps_to_finish(graph.tiles[t.tile].to), 1)


# ---------------------------------------------------------------- news
## Which news breaks before each round. Level 0 is none, 1 every third round, 2 every other round.
static func news_plan(rounds: int, level: int, cameras: bool, rng: RandomNumberGenerator) -> Array[String]:
	var plan: Array[String] = []
	plan.resize(rounds + 1)
	plan.fill("")
	if level <= 0:
		return plan
	var pool: Array[String] = []
	for n in NEWS:
		if n != "scavenger" or cameras:
			pool.append(n)
	for i in range(pool.size() - 1, 0, -1):
		var j := rng.randi_range(0, i)
		var keep := pool[i]
		pool[i] = pool[j]
		pool[j] = keep
	# nobody is far enough ahead to raid, or far enough behind to rescue, in the opening rounds
	if pool[0] in ["raid", "flypast"]:
		pool.append(pool.pop_front())
		if pool[0] in ["raid", "flypast"]:
			pool.append(pool.pop_front())
	var k := 0
	for r in range(3, rounds, 3 if level == 1 else 2):
		plan[r] = pool[k % pool.size()]
		k += 1
	return plan


## Some news happens on the spot. The rest changes the rules for the coming question.
static func is_instant(news: String) -> bool:
	return news in ["shake", "flypast", "raid", "scavenger"]
