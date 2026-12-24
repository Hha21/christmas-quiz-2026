extends Node
## Small sound effects. The game never needs sound; press M to mute.

signal muted_changed(muted: bool)

const NAMES: PackedStringArray = ["tick", "lock", "reveal", "dice", "hop", "gift", "hazard", "win"]

var muted := false
var _streams: Dictionary[String, AudioStream] = {}
var _players: Array[AudioStreamPlayer] = []
var _next := 0


func _ready() -> void:
	for n in NAMES:
		_streams[n] = load("res://assets/sfx/%s.wav" % n)
	for i in 6:
		var p := AudioStreamPlayer.new()
		p.volume_db = -8.0
		add_child(p)
		_players.append(p)


func play(sound: String, pitch := 1.0) -> void:
	if muted:
		return
	var p := _players[_next]
	_next = (_next + 1) % _players.size()
	p.stream = _streams[sound]
	p.pitch_scale = pitch
	p.play()


func toggle_mute() -> void:
	muted = not muted
	muted_changed.emit(muted)
