extends RefCounted
## Sets up events for the tests: puts the teams around the right kind of tile and starts the scene.

const CARDS := {
	"humbug": ["steal", "shove", "swap", "toffee", "soft"], "ice": ["glide", "crack"], "yeti": ["bribe", "fling", "grump"],
	"wheel": ["forward3", "present", "jackpot", "rivals", "back2", "presents2", "everyone", "overtake"],
	"cracker": ["win", "lose"], "snowball": ["hit", "blocked"], "camera": ["yes", "no"], "scavenger": ["found", "nobody"],
	"raid": ["shove", "loot"],
}


## Every event worth acting out, as "kind" or "kind:card".
static func everything() -> PackedStringArray:
	var all: PackedStringArray = []
	for kind in Events.TILE_EVENTS + PackedStringArray(["sleigh"]) + Events.NEWS:
		for card: String in CARDS.get(kind, [""]):
			all.append(kind + (":" + card if card else ""))
	return all


## The tests need five teams, whoever played last.
static func five_teams() -> void:
	GameManager._use_teams(range(5).map(func(i: int) -> Dictionary:
		return {"name": GameManager.tokens[i]["label"], "place": "Test %d" % (i + 1), "token": i}))


## The first team stands on a tile of this kind and the others are spread around it.
static func place_teams(kind: String, card := "") -> void:
	var graph := GameManager.graph
	var spots: Array[int] = []
	for id in graph.tiles:
		if graph.tiles[id].type == kind:
			spots.append(id)
	var here: int = spots[spots.size() / 2] if spots else 20
	var stands := [here, maxi(here - 7, 0), here + 5 if here < 45 else here - 4, maxi(here - 12, 0), maxi(here - 3, 0)]
	for i in 5:
		var t := GameManager.teams[i]
		t.reset(graph.start_id)
		t.routes = {}
		for id in graph.tiles:
			if graph.tiles[id].next.size() > 1:
				t.routes[id] = 1 if here in graph.walk(id, 8, {id: 1}) else 0
		var path := graph.walk(graph.start_id, 70, t.routes)
		var at := path.find(stands[i])
		t.go_forward(path.slice(0, at + 1) if at >= 0 else path.slice(0, 10 + i))
	if card in ["steal", "bribe"]:
		GameManager.teams[0].presents = 1
	elif card == "blocked":
		GameManager.teams[1].presents = 1
	elif card == "loot":
		GameManager.teams[2].presents = 2
	elif kind == "sleigh":
		GameManager.teams[0].presents = 3
	GameManager.board_reset.emit()


## Starts one event with a chosen card. An event that asks the host something then waits for an answer.
static func start(kind: String, card := "") -> void:
	var S := GameManager.State
	var news := kind in Events.NEWS
	GameManager.news = kind if news else ""
	GameManager.beat = null
	GameManager._landings.clear()
	GameManager.go(S.NEWS_FLASH if news else S.OBSTACLE_EFFECT)
	if news and not Events.is_instant(kind):
		return
	var b := Events.draw(kind, -1 if news else 0, GameManager.graph, GameManager.teams, MatchRules.luck(7, 3, kind + card), GameManager._fresh_words(0))
	if kind in ["humbug", "ice", "yeti", "wheel", "cracker"] and card:
		b.card = card
		b.wedge = maxi(Events.WEDGES.find(card), 0)
		b.shielded = card == "steal"
		if card in ["swap", "overtake"]:
			b.other = 2
	GameManager.beat = b
	GameManager.beat_started.emit(b)
	if b.ask == Beat.Ask.NOTHING:
		GameManager._resolve()


## The answer the host gives when a scene asks for one.
static func answer(card: String) -> int:
	return {"no": 0, "nobody": -1}.get(card, 1)
