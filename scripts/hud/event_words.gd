class_name EventWords
extends RefCounted
## Every line the event cards say.

const TITLES := {
	"present": "A present!", "sleigh": "Sleigh ride!", "humbug": "Baron Humbug!", "snowball": "Giant snowball",
	"santa": "Secret Santa", "train": "All aboard!", "toboggan": "Toboggan run", "yeti": "You woke the yeti",
	"wheel": "Spin the wheel", "camera": "Show time!", "cracker": "Pull a cracker", "cocoa": "Cocoa stop", "ice": "Thin ice",
	"aurora": "Northern Lights", "shake": "Who shook the globe?", "hijack": "The Baron has stolen the quiz!",
	"flypast": "Santa's fly-past", "blizzard": "Blizzard!", "scavenger": "Treasure hunt", "power_cut": "Power cut!",
	"raid": "The Baron is on the prowl",
}
const PRANKS := {"steal": "Pinch a present", "shove": "The big shove", "swap": "Swap places", "toffee": "Sticky toffee", "soft": "Soft centre"}
const WEDGES := {"forward3": "+3", "present": "Present", "jackpot": "+6", "rivals": "Others -1", "back2": "-2",
	"presents2": "2 presents", "everyone": "All +2", "overtake": "Overtake"}


static func _name(team: int) -> String:
	return GameManager.teams[team].name if team >= 0 else ""


static func _steps(b: Beat, team: int) -> int:
	for m in b.moves:
		if m.team == team:
			return m.path.size()
	return 0


## What the card says when the event begins.
static func opening(b: Beat) -> String:
	var who := _name(b.team)
	match b.kind:
		"present":
			return "%s found something in the snow." % who
		"sleigh":
			return "Three presents buy %s the fastest ride in town." % who
		"humbug":
			return "He has his beady eye on %s. What will he do?" % who
		"snowball":
			return "Who should %s throw it at?" % who
		"santa":
			return "One present for %s, and one to give away. Who gets it?" % who
		"train":
			return "%s catches the mountain express." % who
		"toboggan":
			return "Hold tight, %s. It's downhill from here." % who
		"yeti":
			return "%s trod on something big and furry." % who
		"wheel":
			return "Round and round it goes, %s." % who
		"camera":
			return "%s: %s" % [who, b.words["text"]]
		"cracker":
			return "%s and %s take an end each." % [who, _name(b.other)]
		"cocoa":
			return "Extra marshmallows for %s." % who
		"ice":
			return "%s heard a creak." % who
		"aurora":
			return "The sky is putting on a show. This round, a right answer rolls two dice!"
		"shake":
			return "Hold on to your hats, everybody."
		"hijack":
			return "His rules this round: right answers get 2 extra, wrong answers go back 2."
		"flypast":
			return "He's spotted %s, all alone at the back." % _name(b.other)
		"blizzard":
			return "You can hardly see the dice. Every roll is 2 less this round."
		"scavenger":
			return "First team to show the camera %s!" % b.words["text"]
		"power_cut":
			return "The lights are out! Get %d right answers between you to bring them back, with 1 extra step for everyone." % Events.lights_needed(GameManager.teams.size())
		"raid":
			return "He's after the leader. Look out, %s." % _name(b.other)
	return ""


## What happened, once it has been acted out.
static func result(b: Beat) -> String:
	var who := _name(b.team)
	var pal := _name(b.choice)
	var steps := _steps(b, b.team)
	match b.kind:
		"present":
			return "Into the sack it goes. %s" % ("That's three, enough for a sleigh ride!" if GameManager.teams[b.team].presents >= TeamState.SACK_FULL
				else "Collect three for a sleigh ride.")
		"sleigh":
			return "%s flies forward %d!" % [who, steps]
		"humbug":
			return _prank(b, who, steps)
		"snowball":
			if b.presents.get(b.choice, 0) < 0:
				return "%s hid behind a present. It's now a very flat present." % pal
			return "Splat! %s slides back %d." % [pal, _steps(b, b.choice)] if b.moves else "Splat! But %s won't budge." % pal
		"santa":
			return "One for %s, one for %s. Merry Christmas!" % [who, pal]
		"train":
			return "Next stop, the mountain. Forward %d!" % steps
		"toboggan":
			return "Wheee! Back %d, but there was a present at the bottom." % steps
		"yeti":
			match b.card:
				"bribe":
					return "He loves presents! He took one, and threw %s forward %d." % [who, steps]
				"fling":
					return "He only wants to help. Forward %d!" % steps
			return "He was having such a nice nap. Back %d." % steps
		"wheel":
			return _wheel(b, who)
		"camera":
			return "Bravo! Forward %d." % steps if b.choice == 1 else "Well, that was brave. Forward %d." % steps
		"cracker":
			return "%s wins the pull and goes forward 2." % (who if b.card == "win" else _name(b.other))
		"cocoa":
			return "Warm and wobbly. %s gets 2 extra on the next roll." % who
		"ice":
			return "Whoosh! %s glides on %d." % [who, steps] if b.card == "glide" else "Crack! %s scrambles back %d." % [who, steps]
		"shake":
			return "When the snow settles, nobody is quite where they were."
		"flypast":
			return "A present for %s, and a push forward %d." % [_name(b.other), _steps(b, b.other)]
		"scavenger":
			return "%s found it! A present, and forward 1." % pal if b.choice >= 0 else "Nobody? The Baron is delighted."
		"raid":
			return "He emptied %s's whole sack!" % _name(b.other) if b.card == "loot" else "No presents to pinch, so %s goes back %d." % [_name(b.other), _steps(b, b.other)]
	return ""


static func _prank(b: Beat, who: String, steps: int) -> String:
	match b.card:
		"steal":
			return "He pinched a present and ran. It could have been worse, %s." % who
		"shove":
			return "One big shove, and %s slides back %d." % [who, steps] if steps else "He shoved, but %s has nowhere to go." % who
		"swap":
			return "Hocus pocus! %s and %s swap places." % [who, _name(b.other)] if b.other >= 0 else "He waved his wand, and nothing happened."
		"toffee":
			return "Sticky toffee everywhere. %s's next roll is 2 less." % who
	return "He has a soft centre after all! A present, and forward %d." % steps


static func _wheel(b: Beat, who: String) -> String:
	match b.card:
		"forward3":
			return "%s goes forward 3!" % who
		"present":
			return "A present for %s." % who
		"jackpot":
			return "Jackpot! %s goes forward 6!" % who
		"rivals":
			return "Everyone else goes back 1. Sorry, everyone else."
		"back2":
			return "Oh dear. %s goes back 2." % who
		"presents2":
			return "Two presents for %s!" % who
		"everyone":
			return "Everybody goes forward 2!"
	return "%s and %s swap places!" % [who, _name(b.other)] if b.other >= 0 else "Nobody left to overtake, so forward 2."
