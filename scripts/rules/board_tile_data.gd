class_name BoardTileData
extends Resource
## One tile on the trail.

@export var id := 0
## start, finish, normal, fork, or the name of the event that happens there (see events.gd)
@export var type := "normal"
@export var pos := Vector3.ZERO
@export var next: Array[int] = []
## Train and toboggan: the tile they carry you to.
@export var to := -1
## Forks only: the question, then one label and one hint per route.
@export var prompt := ""
@export var labels: PackedStringArray = []
@export var hints: PackedStringArray = []
