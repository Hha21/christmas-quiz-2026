class_name Cue
extends RefCounted
## The running order of one scene: do this, wait, then do that. Built on a tween, so a scene
## always ends, and can be stopped at any moment.

var _tween: Tween


func _init(tween: Tween) -> void:
	_tween = tween


func do(what: Callable) -> Cue:
	_tween.tween_callback(what)
	return self


func wait(secs: float) -> Cue:
	_tween.tween_interval(secs)
	return self


func say(cue: String, pitch := 1.0, louder := 0.0) -> Cue:
	return do(Sfx.play.bind(cue, pitch, louder))
