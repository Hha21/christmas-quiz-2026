class_name MatchSave
extends RefCounted
## Keeps the match on disk, so a crash or a closed window never loses it.

const VERSION := 2


## Writes a new file first and then swaps it in, so a crash half way leaves the old one intact.
static func write(path: String, data: Dictionary) -> bool:
	var half := path + ".new"
	var file := FileAccess.open(half, FileAccess.WRITE)
	if file == null:
		return false
	data["version"] = VERSION
	file.store_var(data)
	file.close()
	return DirAccess.rename_absolute(ProjectSettings.globalize_path(half), ProjectSettings.globalize_path(path)) == OK


## The saved match, or an empty dictionary if there is none that this version can read.
static func read(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() < 8:
		return {}
	var data: Variant = file.get_var()
	return data if data is Dictionary and data.get("version", 0) == VERSION else {}


static func forget(path: String) -> void:
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
