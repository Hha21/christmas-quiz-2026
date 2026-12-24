class_name Turn
extends RefCounted
## The order things happen in once the tokens have moved. The game and the simulator share it.


## Teams that rolled their way onto a special tile, last place first, so the drama builds.
static func landings(graph: BoardGraph, teams: Array[TeamState], plans: Array[MatchRules.MovePlan]) -> Array[int]:
	var queue: Array[int] = []
	for i in MatchRules.ranking(graph, teams):
		for p in plans:
			if p.team == i and p.path and not p.backwards and graph.tiles[teams[i].tile].type in Events.TILE_EVENTS:
				queue.push_front(i)
	return queue


## A team with a full sack goes for a sleigh ride at once, unless it is already home.
static func sleigh_rider(graph: BoardGraph, teams: Array[TeamState]) -> int:
	for i in teams.size():
		if teams[i].presents >= TeamState.SACK_FULL and teams[i].tile != graph.finish_id:
			return i
	return -1


static func someone_finished(graph: BoardGraph, teams: Array[TeamState]) -> bool:
	return teams.any(func(t: TeamState) -> bool: return t.tile == graph.finish_id)
