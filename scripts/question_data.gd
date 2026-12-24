class_name QuestionData
extends Resource
## One quiz question, loaded from data/questions.json.

const CATEGORY_LABELS := {
	"photo": "Where in the world?",
	"tradition": "Odd traditions",
	"screen": "Film and music",
	"trivia": "Strange but true",
}

@export var id := ""
@export var category := "trivia"
@export var prompt := ""
@export var choices: PackedStringArray = []
@export var correct_index := 0
@export var difficulty := 1
@export var explanation := ""
## Photo questions only: file name in assets/photos, credit line, and where the zoom starts (0 to 1).
@export var image := ""
@export var credit := ""
@export var focus := Vector2(0.5, 0.5)
## Set when one team's home country has a head start. A match uses at most one per country.
@export var home := ""


static func from_dict(d: Dictionary) -> QuestionData:
	var q := QuestionData.new()
	q.id = str(d.get("id", ""))
	q.category = str(d.get("category", "trivia"))
	q.prompt = str(d.get("prompt", ""))
	q.choices = PackedStringArray(d.get("choices", []))
	q.correct_index = int(d.get("correct_index", -1))
	q.difficulty = int(d.get("difficulty", 1))
	q.explanation = str(d.get("explanation", ""))
	q.image = str(d.get("image", ""))
	q.home = str(d.get("home", ""))
	var f: Array = d.get("focus", [0.5, 0.5])
	q.focus = Vector2(f[0], f[1])
	return q


## Returns a plain-English problem, or "" if the question is fine.
func problem() -> String:
	if id.is_empty() or prompt.is_empty():
		return "needs an id and a prompt"
	if choices.size() != 4:
		return "needs exactly 4 choices"
	if correct_index < 0 or correct_index > 3:
		return "correct_index must be 0, 1, 2 or 3"
	if not CATEGORY_LABELS.has(category):
		return "unknown category '%s'" % category
	if category == "photo" and not ResourceLoader.exists("res://assets/photos/" + image):
		return "photo not found: assets/photos/%s" % image
	return ""
