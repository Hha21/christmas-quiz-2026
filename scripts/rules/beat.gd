class_name Beat
extends RefCounted
## One event on the board: who it happens to, what luck drew, and everything it changes.
## Events fills it in. The board acts it out and the HUD explains it.

enum Ask { NOTHING, TEAM, JUDGE }


class Move:
	extends RefCounted
	var team := 0
	var path: Array[int] = []
	## hop, slide, shove, fly, train, toboggan, swap, carried, thrown or bounce
	var style := "hop"


var kind := ""
## The team it happens to, or -1 when it is news for everyone.
var team := -1
var ask := Ask.NOTHING
## Teams the host may pick.
var options: Array[int] = []
## The team picked, or 1 (yes) and 0 (no) for a dare.
var choice := -1
## True once the result is settled: at once, or when the host has chosen.
var decided := false
## What luck drew: a prank, a wedge of the wheel, a throw.
var card := ""
var wedge := 0
## A second team drawn by luck.
var other := -1
## The words of a dare, a joke or a treasure hunt.
var words: Dictionary = {}
var moves: Array[Move] = []
## Team number to the change in presents or in the next roll.
var presents: Dictionary = {}
var boosts: Dictionary = {}
## True when a present was handed over to avoid something worse.
var shielded := false
