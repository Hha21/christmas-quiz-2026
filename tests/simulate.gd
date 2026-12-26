extends SceneTree
## Plays many matches with no graphics, to check the rules and the pacing.
## Run: godot-4 --headless --path . --script tests/simulate.gd -- --level=1
## Without --level it plays all three mayhem levels, one after the other. --teams=2 to 5 sets how many play.

const MATCHES := 1500
const ROUNDS := 12

var graph := BoardGraph.new()
var words: Dictionary
var tally := {}
var moved := {}
var played := 0
var team_count := 5


func _init() -> void:
	graph.load_file()
	words = JSON.parse_string(FileAccess.get_file_as_string("res://data/challenges.json"))
	var bank := QuestionBank.new()
	bank.remember_used = false
	bank.load_all()
	for e in bank.errors:
		print("QUESTION PROBLEM: ", e)
	assert(bank.errors.is_empty())
	print("%d questions, %d tiles, shortest way %d steps" % [bank.questions.size(), graph.tiles.size(), graph.steps_to_finish(0)])
	for id in graph.tiles:
		assert(graph.steps_to_finish(id) < 999)
	var rng := RandomNumberGenerator.new()
	rng.seed = 2026
	var levels := [0, 1, 2]
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--level="):
			levels = [int(arg.trim_prefix("--level="))]
		elif arg.begins_with("--teams="):
			team_count = int(arg.trim_prefix("--teams="))
	for level: int in levels:
		_play(level, bank, rng)
	if played == MATCHES * levels.size():
		print("SIMULATION OK")
	quit(0 if played == MATCHES * levels.size() else 1)


func _play(level: int, bank: QuestionBank, rng: RandomNumberGenerator) -> void:
	var ends := {}
	var shared := 0
	var route_wins := [0, 0]
	var gap := 0
	var skilled := 0
	var beats := 0
	var rounds := 0
	var leads := 0
	tally.clear()
	moved.clear()
	for m in MATCHES:
		var order := bank.build_order(ROUNDS, rng)
		assert(order.size() == ROUNDS)
		var homes := {}
		for i in order.size():
			assert(order.find(order[i]) == i)
			assert(order[i].home.is_empty() or not homes.has(order[i].home))
			homes[order[i].home] = true
		var teams: Array[TeamState] = []
		var skill: Array[float] = []
		for i in team_count:
			var t := TeamState.new()
			t.reset(graph.start_id)
			for id in graph.tiles:
				if graph.tiles[id].next.size() > 1:
					t.routes[id] = i % 2
			teams.append(t)
			skill.append(rng.randf_range(0.45, 0.85))
		var plan := Events.news_plan(ROUNDS, level, true, rng)
		var ended := ROUNDS
		var leader := -1
		for r in range(1, ROUNDS + 1):
			rounds += 1
			var news: String = plan[r]
			if news and Events.is_instant(news):
				beats += _event(news, -1, teams, m, r, rng)
			var right: Array[bool] = []
			for i in team_count:
				right.append(rng.randf() < skill[i])
				teams[i].streak = teams[i].streak + 1 if right[i] else 0
				teams[i].correct += int(right[i])
			var saved := right.count(true) >= Events.lights_needed(team_count)
			var windy := MatchRules.tailwinds(graph, teams)
			var plans: Array[MatchRules.MovePlan] = []
			for i in team_count:
				var before := teams[i].tile
				var p := MatchRules.roll(graph, teams[i], i, right[i], m, r, r == ROUNDS, news, saved, windy[i])
				assert(p.path.size() <= p.steps and (p.path or before == graph.finish_id or before == graph.start_id))
				plans.append(p)
			for i in Turn.landings(graph, teams, plans):
				var kind := graph.tiles[teams[i].tile].type
				if teams[i].tile == plans[i].path[-1]:
					beats += _event(kind, i, teams, m, r, rng)
			var ahead := MatchRules.ranking(graph, teams)[0]
			leads += int(ahead != leader)
			leader = ahead
			if Turn.someone_finished(graph, teams):
				ended = r
				break
		ends[ended] = ends.get(ended, 0) + 1
		played += 1
		var win := MatchRules.winners(graph, teams)
		shared += int(win.size() > 1)
		for w in win:
			route_wins[w % 2] += 1
		skilled += int(teams[win[0]].correct >= teams.map(func(t: TeamState) -> int: return t.correct).max() - 1)
		var rank := MatchRules.ranking(graph, teams)
		gap += graph.steps_to_finish(teams[rank[-1]].tile) - graph.steps_to_finish(teams[rank[0]].tile)
	ends.sort()
	print("\nMayhem level %d. Last round played: %s" % [level, ends])
	print("  events per round %.1f, leader changes per match %.1f, average gap first to last %.1f" % [beats / float(rounds), leads / float(MATCHES), gap / float(MATCHES)])
	print("  shared wins %.0f%%, wins per long-route team %.0f, per short-cut team %.0f" % [100.0 * shared / MATCHES, route_wins[0] / float(ceili(team_count / 2.0)), route_wins[1] / float(team_count / 2)])
	print("  winner was within one answer of the best quizzer: %.0f%%" % [100.0 * skilled / MATCHES])
	if level == 1:
		var lines: PackedStringArray = []
		for k: String in tally:
			lines.append("%s %d (%+.1f)" % [k, tally[k], moved.get(k, 0) / float(tally[k])])
		lines.sort()
		print("  events, and average steps for the team: ", ", ".join(lines))


## Plays one event, plus any sleigh rides it earns. Returns how many there were.
func _event(kind: String, team: int, teams: Array[TeamState], m: int, r: int, rng: RandomNumberGenerator) -> int:
	var count := 1
	var before := teams.map(func(t: TeamState) -> int: return graph.steps_to_finish(t.tile))
	var b := Events.draw(kind, team, graph, teams, MatchRules.luck(m, r, [kind, team]), words)
	match b.ask:
		Beat.Ask.TEAM:
			# people usually pick on the leader, or share a present with whoever they fancy
			var order := MatchRules.ranking(graph, teams)
			b.choice = order[0] if kind == "snowball" and order[0] != team else b.options[rng.randi_range(0, b.options.size() - 1)]
		Beat.Ask.JUDGE:
			b.choice = int(rng.randf() < 0.8)
	Events.resolve(b, graph, teams)
	for t in teams:
		assert(t.tile == t.trail[-1] and t.trail[0] == graph.start_id)
		assert(t.presents >= 0 and t.presents <= TeamState.SACK_FULL)
		for i in range(1, t.trail.size()):
			assert(t.trail[i] in graph.tiles[t.trail[i - 1]].next)
	var name := kind + (":" + b.card if b.card else "")
	tally[name] = tally.get(name, 0) + 1
	if team >= 0:
		moved[name] = moved.get(name, 0) + before[team] - graph.steps_to_finish(teams[team].tile)
	var rider := Turn.sleigh_rider(graph, teams)
	while rider >= 0:
		count += _event("sleigh", rider, teams, m, r, rng)
		rider = Turn.sleigh_rider(graph, teams)
	return count
