extends Node
## Choices that are remembered between games: who plays, match length, mayhem, sound and picture quality.

signal changed

const PATH := "user://settings.cfg"
const MAYHEM_NAMES: PackedStringArray = ["Calm", "Lively", "Wild"]
const GRAPHICS_NAMES: PackedStringArray = ["Best", "Simple"]

var rounds := 12
var timer := 30
## How often news breaks: 0 never, 1 every third round, 2 every other round.
var mayhem := 1
## Dares and treasure hunts, which need people to use their cameras.
var cameras := true
var music := 0.5
var sound := 0.8
## Browsers have less power to spare, so they start with Simple.
var graphics := 1 if OS.has_feature("web") else 0
## Name, place, token and is_ai of each team in the last match. Empty before the first one.
var teams: Array = []
## Tests turn this off, so they never touch the real settings.
var remember := true


func _ready() -> void:
	var file := ConfigFile.new()
	if file.load(PATH) != OK:
		return
	for key in _keys():
		var value: Variant = file.get_value("game", key, get(key))
		if typeof(value) == typeof(get(key)):
			set(key, value)


func put(key: String, value: Variant) -> void:
	set(key, value)
	changed.emit()
	if not remember:
		return
	var file := ConfigFile.new()
	for k in _keys():
		file.set_value("game", k, get(k))
	if file.save(PATH) != OK:
		push_warning("Could not save the settings")


func _keys() -> PackedStringArray:
	return ["rounds", "timer", "mayhem", "cameras", "music", "sound", "graphics", "teams"]
