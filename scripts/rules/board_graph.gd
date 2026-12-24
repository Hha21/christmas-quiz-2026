class_name BoardGraph
extends Resource
## The trail as a graph: which tile leads where, and how far it is to the finish.

const PATH := "res://data/board.json"

var tiles: Dictionary[int, BoardTileData] = {}
var start_id := 0
var finish_id := 0
var _distance: Dictionary[int, int] = {}


func load_file(path := PATH) -> void:
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	start_id = int(data["start"])
	finish_id = int(data["finish"])
	for d: Dictionary in data["tiles"]:
		var t := BoardTileData.new()
		t.id = int(d["id"])
		t.type = d["type"]
		t.pos = Vector3(d["pos"][0], d["pos"][1], d["pos"][2])
		t.to = int(d.get("to", -1))
		for n: float in d["next"]:
			t.next.append(int(n))
		t.prompt = d.get("prompt", "")
		t.labels = PackedStringArray(d.get("labels", []))
		t.hints = PackedStringArray(d.get("hints", []))
		tiles[t.id] = t
	_measure()


## Breadth-first search back from the finish, so each tile knows its shortest way home.
func _measure() -> void:
	_distance = {finish_id: 0}
	var queue: Array[int] = [finish_id]
	while queue:
		var here: int = queue.pop_front()
		for t: BoardTileData in tiles.values():
			if here in t.next and not _distance.has(t.id):
				_distance[t.id] = _distance[here] + 1
				queue.append(t.id)


func steps_to_finish(id: int) -> int:
	return _distance.get(id, 999)


## Tiles visited when moving forward. `routes` maps a junction id to the chosen branch.
func walk(from: int, steps: int, routes: Dictionary) -> Array[int]:
	var path: Array[int] = []
	var here := from
	for i in steps:
		var options := tiles[here].next
		if options.is_empty():
			break
		here = options[clampi(routes.get(here, 0), 0, options.size() - 1)]
		path.append(here)
	return path


## The first undecided junction a team would leave within `steps`, or -1.
func junction_ahead(from: int, steps: int, routes: Dictionary) -> int:
	var here := from
	for i in steps:
		var options := tiles[here].next
		if options.is_empty():
			return -1
		if options.size() > 1 and not routes.has(here):
			return here
		here = options[clampi(routes.get(here, 0), 0, options.size() - 1)]
	return -1
