class_name TeamState
extends Resource
## Everything about one team during a match.

const FIELDS: PackedStringArray = ["name", "place", "token", "is_ai", "tile", "trail", "routes",
	"streak", "best_streak", "correct", "drifted", "pick"]
const NO_PICK := -1
const NO_ANSWER := 4

@export var name := ""
@export var place := ""
@export var token := 0
@export var is_ai := false
@export var tile := 0
@export var trail: Array[int] = []
@export var routes: Dictionary = {}
@export var streak := 0
@export var best_streak := 0
@export var correct := 0
@export var drifted := false
@export var pick := NO_PICK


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
	drifted = false
	pick = NO_PICK
