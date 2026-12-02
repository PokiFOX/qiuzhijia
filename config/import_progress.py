import json
import os
import time

_PROGRESS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "upload")
_PROGRESS_PATH = os.path.join(_PROGRESS_DIR, "import_progress.json")


def progress_path() -> str:
	return _PROGRESS_PATH


def write_import_progress(
	*,
	running: bool = True,
	phase: str = "",
	current: int = 0,
	total: int = 0,
	message: str = "",
	status: str = "",
) -> None:
	os.makedirs(_PROGRESS_DIR, exist_ok=True)
	payload = {
		"running": running,
		"phase": phase,
		"current": current,
		"total": total,
		"message": message,
		"status": status,
		"updatedAt": int(time.time()),
	}
	with open(_PROGRESS_PATH, "w", encoding="utf-8") as f:
		json.dump(payload, f, ensure_ascii=False)


def read_import_progress() -> dict:
	default = {
		"running": False,
		"phase": "idle",
		"current": 0,
		"total": 0,
		"message": "",
		"status": "",
		"updatedAt": 0,
	}
	if not os.path.isfile(_PROGRESS_PATH):
		return default
	try:
		with open(_PROGRESS_PATH, "r", encoding="utf-8") as f:
			data = json.load(f)
		if not isinstance(data, dict):
			return default
		for key in default:
			data.setdefault(key, default[key])
		return data
	except Exception:
		return default