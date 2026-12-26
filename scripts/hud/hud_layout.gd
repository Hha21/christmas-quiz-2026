class_name HudLayout
extends RefCounted
## Shared screen positions for a 1920 x 1080 canvas. Everything important sits inside
## these margins, away from where Zoom puts its toolbar and floating video panel.

const SIDE := 68.0
const CARD_SIZE := Vector2(344, 118)
const CARD_GAP := 16.0
const CARD_TOP := 922.0
## The question card: smaller for plain questions, so the island shows around it.
const TEXT_PANEL := Rect2(170, 52, 1580, 724)
const PHOTO_PANEL := Rect2(68, 40, 1784, 784)
const EVENT_CARD := Rect2(330, 36, 1260, 190)


static func card_pos(team: int) -> Vector2:
	var step := CARD_SIZE.x + CARD_GAP
	var wide := GameManager.teams.size() * step - CARD_GAP
	return Vector2((1920.0 - wide) / 2 + team * step, CARD_TOP)


static func card_center(team: int) -> Vector2:
	return card_pos(team) + CARD_SIZE / 2
