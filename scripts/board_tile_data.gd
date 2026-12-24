class_name BoardTileData
extends Resource
## One tile on the trail.

@export var id := 0
## start, finish, standard, junction, ice, drift, gust or gift
@export var type := "standard"
@export var pos := Vector2.ZERO
@export var next: Array[int] = []
## Junctions only: the question, then one label and one hint per route.
@export var prompt := ""
@export var labels: PackedStringArray = []
@export var hints: PackedStringArray = []
