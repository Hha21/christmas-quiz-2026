class_name TeamState
extends Resource
## Everything about one team during a match.

const FIELDS: PackedStringArray = ["name", "place", "token", "is_ai", "tile", "trail", "routes",
	"streak", "best_streak", "correct", "pick", "presents", "boost"]
const NO_PICK := -1
const NO_ANSWER := 4
const SACK_FULL := 3

@export var name := ""
@export var place := ""
@export var token := 0
@export var is_ai := false
@export var tile := 0
## Every tile from the start to here, in order. Going backwards retraces it.
@export var trail: Array[int] = []
@export var routes: Dictionary = {}
@export var streak := 0
@export var best_streak := 0
@export var correct := 0
@export var pick := NO_PICK
## Presents in the sack, 0 to 3. They fend off the Baron, and three buy a sleigh ride.
@export var presents := 0
## Added to the next roll: +2 after cocoa, -2 in sticky toffee.
@export var boost := 0


func to_dict() -> Dictionary:
	var d := {}
	for f in FIELDS:
		var v: Variant = get(f)
		d[f] = v.duplicate() if v is Array or v is Dictionary else v
	return d


static func from_dict(d: Dictionary) -> TeamState:
	var t := TeamState.new()
	t.trail.assign(d.get("trail", []))
	for f in FIELDS:
		if d.has(f) and f != "trail":
			var v: Variant = d[f]
			t.set(f, v.duplicate() if v is Dictionary else v)
	return t


func reset(start_tile: int) -> void:
	tile = start_tile
	trail = [start_tile]
	routes = {}
	streak = 0
	best_streak = 0
	correct = 0
	pick = NO_PICK
	presents = 0
	boost = 0


## Move along tiles that follow on from this one.
func go_forward(path: Array[int]) -> void:
	trail.append_array(path)
	tile = trail[-1]


## Retrace up to `steps` tiles and return the ones passed on the way.
func go_back(steps: int) -> Array[int]:
	var path: Array[int] = []
	for i in mini(steps, trail.size() - 1):
		trail.pop_back()
		path.append(trail[-1])
	tile = trail[-1]
	return path
