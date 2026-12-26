class_name CreditsPanel
extends Control
## Everybody whose photos, music and sounds are in the game, read from CREDITS.md.

const PATH := "res://CREDITS.md"


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	UiKit.panel(self, Rect2(230, 36, 1460, 1008), UiKit.box(UiKit.CREAM, 30))
	UiKit.label(self, "Credits", Rect2(290, 52, 700, 76), 62, UiKit.BERRY, UiKit.DISPLAY)
	var words := RichTextLabel.new()
	words.position = Vector2(290, 140)
	words.size = Vector2(1340, 750)
	words.bbcode_enabled = true
	words.add_theme_font_override("normal_font", UiKit.body(700))
	words.add_theme_font_size_override("normal_font_size", 26)
	words.add_theme_color_override("default_color", UiKit.INK)
	words.text = _to_bbcode(FileAccess.get_file_as_string(PATH))
	words.meta_clicked.connect(func(link: Variant) -> void: OS.shell_open(str(link)))
	add_child(words)
	UiKit.button(self, "Back", Rect2(290, 912, 300, 100), UiKit.BERRY, Color.WHITE, 44).pressed.connect(queue_free)


## Only the parts of Markdown that CREDITS.md uses.
static func _to_bbcode(text: String) -> String:
	var link := RegEx.create_from_string("\\[([^\\]]+)\\]\\(((?:[^()]|\\([^()]*\\))+)\\)")
	var bold := RegEx.create_from_string("\\*\\*(.+?)\\*\\*")
	var lines: PackedStringArray = []
	for line in text.split("\n"):
		if not line.begins_with("# "):
			lines.append(line.trim_prefix("- ").replace("`", ""))
	text = bold.sub("\n".join(lines).strip_edges(), "$1", true)
	return link.sub(text, "[url=$2][color=#a01c30]$1[/color][/url]", true)
