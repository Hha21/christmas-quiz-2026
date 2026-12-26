extends Node
## Plays the sounds and music listed in data/audio.json. The game never needs sound; press M to mute.

signal muted_changed(muted: bool)

const LIST_PATH := "res://data/audio.json"
const VOICES := 14
const FADE := 1.4
const SILENT := -60.0

var muted := false
var _cues: Dictionary = {}
var _tracks: Dictionary = {}
var _streams: Dictionary[String, AudioStream] = {}
var _voices: Array[AudioStreamPlayer] = []
var _next := 0
var _loops: Dictionary[String, AudioStreamPlayer] = {}
var _track := ""
var _music: AudioStreamPlayer
var _music_tween: Tween
var _last_file: Dictionary[String, int] = {}


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for bus: String in ["Music", "Effects"]:
		AudioServer.add_bus()
		AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)
	AudioServer.add_bus_effect(0, AudioEffectHardLimiter.new())  # fireworks, cheers and music can all land at once
	if OS.has_feature("web"):
		AudioServer.set_bus_volume_db(0, -3.0)  # browsers skip the limiter, so leave some room
	var list: Variant = JSON.parse_string(FileAccess.get_file_as_string(LIST_PATH))
	if list is Dictionary:
		_cues = list["sfx"]
		_tracks = list["music"]
	_fetch_all()
	for i in VOICES:
		_voices.append(_player("Effects"))
	Settings.changed.connect(_set_volumes)
	_set_volumes()


func _player(bus: String) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = bus
	add_child(p)
	return p


func _set_volumes() -> void:
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Music"), linear_to_db(maxf(Settings.music, 0.001)))
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Effects"), linear_to_db(maxf(Settings.sound, 0.001)))
	AudioServer.set_bus_mute(0, muted)


## Loads every sound in the background, so nothing stutters the first time it plays.
func _fetch_all() -> void:
	for cue: String in _cues:
		for file: String in _cues[cue]["files"]:
			ResourceLoader.load_threaded_request(file)
	for track: String in _tracks:
		ResourceLoader.load_threaded_request(_tracks[track]["file"])


func _stream(file: String) -> AudioStream:
	if not _streams.has(file):
		_streams[file] = ResourceLoader.load_threaded_get(file)
	return _streams[file]


## The same recording, set to go round and round.
func _on_repeat(stream: AudioStream) -> AudioStream:
	if stream is AudioStreamOggVorbis:
		(stream as AudioStreamOggVorbis).loop = true
	return stream


## Picks one recording of a cue at random, never the same one twice in a row.
func _take(cue: String) -> AudioStream:
	var files: Array = _cues[cue]["files"]
	var i := randi() % files.size()
	if files.size() > 1 and i == _last_file.get(cue, -1):
		i = (i + 1) % files.size()
	_last_file[cue] = i
	return _stream(files[i])


func play(cue: String, pitch := 1.0, louder := 0.0) -> void:
	if not _cues.has(cue):
		return
	var how: Dictionary = _cues[cue]
	var p := _voices[_next]
	_next = (_next + 1) % VOICES
	p.stream = _take(cue)
	var jitter := float(how.get("pitch_jitter", 0.0))
	p.pitch_scale = pitch * (1.0 + randf_range(-jitter, jitter))
	p.volume_db = float(how.get("volume_db", 0.0)) + louder
	p.play()


## Starts a sound that carries on, such as wind or a train, until stop_loop.
func start_loop(cue: String, louder := 0.0) -> void:
	if not _cues.has(cue):
		return
	if not _loops.has(cue):
		_loops[cue] = _player("Effects")
	var p := _loops[cue]
	if not p.playing:
		p.stream = _on_repeat(_take(cue))
		p.volume_db = SILENT
		p.play()
	create_tween().set_ignore_time_scale().tween_property(p, "volume_db", float(_cues[cue].get("volume_db", 0.0)) + louder, 0.5)


func stop_loop(cue: String, secs := 0.8) -> void:
	if _loops.has(cue) and _loops[cue].playing:
		var t := create_tween().set_ignore_time_scale()
		t.tween_property(_loops[cue], "volume_db", SILENT, secs)
		t.tween_callback(_loops[cue].stop)


## Stops every carrying sound, except the weather.
func stop_loops() -> void:
	for cue: String in _loops:
		if not cue.begins_with("wind"):
			stop_loop(cue, 0.3)


## Fades from the current tune to another. An empty name fades to silence.
func music(track: String) -> void:
	if track == _track:
		return
	_track = track
	if _music:
		var old := _music
		var out := create_tween().set_ignore_time_scale()
		out.tween_property(old, "volume_db", SILENT, FADE)
		out.tween_callback(old.queue_free)
		_music = null
	if not _tracks.has(track):
		return
	_music = _player("Music")
	_music.stream = _on_repeat(_stream(_tracks[track]["file"]))
	_music.volume_db = SILENT
	_music.play()
	if _music_tween:
		_music_tween.kill()
	_music_tween = create_tween().set_ignore_time_scale()
	_music_tween.tween_property(_music, "volume_db", float(_tracks[track].get("volume_db", 0.0)), FADE)


func toggle_mute() -> void:
	muted = not muted
	_set_volumes()
	muted_changed.emit(muted)
