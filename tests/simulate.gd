extends SceneTree
## Plays many matches with no graphics, to check the rules and the pacing.
## Run: godot-4 --headless --path . --script tests/simulate.gd

const MATCHES := 1500


func _init() -> void:
	var graph := BoardGraph.new()
	graph.load_file()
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
	var ends := {}
	var shared := 0
	var route_wins := [0, 0]
	var gap := 0
	var skill_wins := 0
	for m in MATCHES:
		var order := bank.build_order(12, rng)
		assert(order.size() == 12)
		var homes := {}
		for i in order.size():
			assert(order.find(order[i]) == i)
			assert(order[i].home.is_empty() or not homes.has(order[i].home))
			homes[order[i].home] = true
		var teams: Array[TeamState] = []
		var skill: Array[float] = []
		for i in 5:
			var t := TeamState.new()
			t.reset(graph.start_id)
			for id in graph.tiles:
				if graph.tiles[id].next.size() > 1:
					t.routes[id] = i % 2
			teams.append(t)
			skill.append(rng.randf_range(0.45, 0.85))
		var ended := 12
		for r in range(1, 13):
			for i in 5:
				var t := teams[i]
				var ok := rng.randf() < skill[i]
				t.streak = t.streak + 1 if ok else 0
				t.correct += int(ok)
				var before := t.tile
				var p := MatchRules.resolve(graph, t, i, ok, m, r, r == 12)
				assert(t.tile == t.trail[-1] and p.steps >= 1)
				assert(p.path.size() <= p.steps and (p.path or before == graph.finish_id))
			if teams.any(func(t: TeamState) -> bool: return t.tile == graph.finish_id):
				ended = r
				break
		ends[ended] = ends.get(ended, 0) + 1
		var win := MatchRules.winners(graph, teams)
		shared += int(win.size() > 1)
		for w in win:
			route_wins[w % 2] += 1
		skill_wins += int(teams[win[0]].correct == teams.map(func(t: TeamState) -> int: return t.correct).max())
		var rank := MatchRules.ranking(graph, teams)
		gap += graph.steps_to_finish(teams[rank[4]].tile) - graph.steps_to_finish(teams[rank[0]].tile)
	ends.sort()
	print("last round played: ", ends)
	print("shared wins %d, scenic wins per team %.0f, shortcut wins per team %.0f" % [shared, route_wins[0] / 3.0, route_wins[1] / 2.0])
	print("average gap first to last %.1f, winner also top quizzer %.0f%%" % [gap / float(MATCHES), 100.0 * skill_wins / MATCHES])
	print("SIMULATION OK")
	quit()
