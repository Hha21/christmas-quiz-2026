class_name ReadingPanel
extends Control
## A page of text over the title screen: how to play, or the credits.

const CREDITS_PATH := "res://CREDITS.md"
const HOW_TO_PLAY := """[b]Get together.[/b] One person runs the game. Share the screen on a video call, or sit round one screen. There can be two to five teams, and the computer can play for any of them.

[b]Answer.[/b] Every team secretly picks A, B, C or D. Click \"Call for answers\", and on SHOW! everybody holds up their answer. Then click each team's answer, one team after another.

[b]Move.[/b] A right answer rolls the dice. A wrong one is only a small hop.

[b]Look where you land.[/b] There are trains, toboggans, a yeti, Santa, and Baron Humbug, who spoils everything. Presents keep the Baron away, and three of them buy a sleigh ride.

[b]Win.[/b] Be first to Santa's workshop, or the furthest up the mountain after the last round. The final round rolls two dice, so nobody is out of it.

Typed something wrong? \"Undo\" takes back the whole round. Close the page by accident? \"Carry on last game\" picks it up again."""

var _title := ""
var _text := ""


func _init(title: String, text: String) -> void:
	_title = title
	_text = text


static func how_to_play() -> ReadingPanel:
	return ReadingPanel.new("How to play", HOW_TO_PLAY)


## Everybody whose photos, music and sounds are in the game.
static func credits() -> ReadingPanel:
	return ReadingPanel.new("Credits", _from_markdown(FileAccess.get_file_as_string(CREDITS_PATH)))


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	UiKit.panel(self, Rect2(230, 36, 1460, 1008), UiKit.box(UiKit.CREAM, 30)).mouse_filter = MOUSE_FILTER_STOP
	UiKit.label(self, _title, Rect2(290, 52, 700, 76), 62, UiKit.BERRY, UiKit.DISPLAY)
	var words := RichTextLabel.new()
	words.position = Vector2(290, 140)
	words.size = Vector2(1340, 750)
	words.bbcode_enabled = true
	words.add_theme_font_override("normal_font", UiKit.body(700))
	words.add_theme_font_override("bold_font", UiKit.body(900))
	words.add_theme_font_size_override("normal_font_size", 29)
	words.add_theme_font_size_override("bold_font_size", 29)
	words.add_theme_color_override("default_color", UiKit.INK)
	words.text = _text
	words.meta_clicked.connect(func(link: Variant) -> void: OS.shell_open(str(link)))
	add_child(words)
	UiKit.button(self, "Back", Rect2(290, 912, 300, 100), UiKit.BERRY, Color.WHITE, 44).pressed.connect(queue_free)


## Only the parts of Markdown that CREDITS.md uses.
static func _from_markdown(text: String) -> String:
	var link := RegEx.create_from_string("\\[([^\\]]+)\\]\\(((?:[^()]|\\([^()]*\\))+)\\)")
	var bold := RegEx.create_from_string("\\*\\*(.+?)\\*\\*")
	var lines: PackedStringArray = []
	for line in text.split("\n"):
		if not line.begins_with("# "):
			lines.append(line.trim_prefix("- ").replace("`", ""))
	text = bold.sub("\n".join(lines).strip_edges(), "$1", true)
	return link.sub(text, "[url=$2][color=#a01c30]$1[/color][/url]", true)
