class_name Token
extends Actor
## One team's playing piece.

var team := 0
## The tile it stands on in the picture. During a scene this lags behind the match.
var tile := 0
var moving := false


func _init(index: int) -> void:
	team = index
	super(GameManager.tokens[GameManager.teams[index].token]["model"], GameManager.color_of(index))


## Look towards the viewer.
func face_front(secs := 0.3) -> void:
	turn_to(atan2(-position.x * 0.6, CameraRig.HOME_EYE.z - position.z), secs)
