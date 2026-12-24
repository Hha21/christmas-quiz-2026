class_name QuestionBank
extends RefCounted
## Loads the questions and picks a running order with no repeats.

const PATH := "res://data/questions.json"
const CREDITS_PATH := "res://data/photo_credits.json"
const USED_PATH := "user://used_questions.dat"
## Category order for a match. Longer matches start again from the top.
const PATTERN: Array[String] = ["trivia", "photo", "tradition", "screen", "photo", "trivia",
	"tradition", "photo", "screen", "trivia", "photo", "tradition"]

var questions: Array[QuestionData] = []
var errors: PackedStringArray = []
var remember_used := true
var _used: Dictionary = {}


func load_all() -> void:
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	if not data is Dictionary:
		errors.append("data/questions.json is not valid JSON")
		return
	var credits: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(CREDITS_PATH))
	var seen := {}
	for entry: Dictionary in data["questions"]:
		var q := QuestionData.from_dict(entry)
		q.credit = credits.get(q.image, "")
		var why := "duplicate id" if seen.has(q.id) else q.problem()
		if why.is_empty():
			questions.append(q)
			seen[q.id] = true
		else:
			errors.append("Question '%s' skipped: %s" % [q.id, why])
	if remember_used and FileAccess.file_exists(USED_PATH):
		_used = FileAccess.open(USED_PATH, FileAccess.READ).get_var()


func by_id(id: String) -> QuestionData:
	for q in questions:
		if q.id == id:
			return q
	return null


func build_order(rounds: int, rng: RandomNumberGenerator) -> Array[QuestionData]:
	var order: Array[QuestionData] = []
	for i in rounds:
		var q := pick(PATTERN[i % PATTERN.size()], order, rng)
		if q:
			order.append(q)
	return order


## Pick a fresh question. Prefers ones not seen in earlier matches, then any not in this match.
func pick(category: String, taken: Array[QuestionData], rng: RandomNumberGenerator) -> QuestionData:
	var homes := {}
	for q in taken:
		if not q.home.is_empty():
			homes[q.home] = true
	var best: Array[QuestionData] = []
	var best_score := 99
	for q in questions:
		if q in taken:
			continue
		var score := 0
		score += 1 if _used.has(q.id) else 0
		score += 2 if homes.has(q.home) else 0
		score += 4 if q.category != category else 0
		if score < best_score:
			best_score = score
			best.clear()
		if score == best_score:
			best.append(q)
	return best[rng.randi_range(0, best.size() - 1)] if best else null


func mark_used(q: QuestionData) -> void:
	_used[q.id] = true
	if not remember_used:
		return
	# Once nearly everything has been seen, start afresh.
	if _used.size() > questions.size() - 6:
		_used = {q.id: true}
	FileAccess.open(USED_PATH, FileAccess.WRITE).store_var(_used)
