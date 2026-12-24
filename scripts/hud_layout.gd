class_name HudLayout
extends RefCounted
## Shared screen positions for a 1920 x 1080 canvas. Everything important sits inside
## these margins, away from where Zoom puts its toolbar and floating video panel.

const SIDE := 68.0
const CARD_SIZE := Vector2(344, 168)
const CARD_GAP := 16.0
const CARD_TOP := 854.0
const PANEL := Rect2(68, 44, 1784, 784)


static func card_pos(team: int) -> Vector2:
	return Vector2(SIDE + team * (CARD_SIZE.x + CARD_GAP), CARD_TOP)


static func card_center(team: int) -> Vector2:
	return card_pos(team) + CARD_SIZE / 2
