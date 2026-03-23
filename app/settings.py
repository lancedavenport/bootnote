"""
Per-user settings — defaults, load, save.
"""
import json
from app.db import get_db

DEFAULTS = {
    "dashboard_sort": "updated",
    "dashboard_reverse": False,
    "reuse_empty_notes": True,
    "autosave_delay": 500,
    "spellcheck_enabled": True,
    "font_size": 18,
    "mobile_font_size": 10,
    "line_height": 1.6,
    "theme": "auto",
    "show_char_count": True,
    "hotkey_save": "meta+s",
    "hotkey_paste_code": "meta+shift+p",
    "hotkey_toggle_toolbar": "meta+shift+o",
    "hotkey_clear_format": "meta+shift+k",
    "hotkey_toggle_spellcheck": "meta+shift+0",
    "hotkey_close_toolbar": "Escape",
}


def _decode(value: str):
    try:
        return json.loads(value)
    except (json.JSONDecodeError, ValueError):
        return value


def get_settings(user_id: int = 0) -> dict:
    settings = DEFAULTS.copy()
    with get_db() as db:
        for row in db.execute("SELECT key, value FROM settings WHERE user_id = ?", (user_id,)):
            if row["key"] in DEFAULTS:
                settings[row["key"]] = _decode(row["value"])
    return settings


def save_settings(settings: dict, user_id: int = 0) -> bool:
    try:
        with get_db() as db:
            for key, value in settings.items():
                if key in DEFAULTS:
                    db.execute(
                        "INSERT INTO settings (key, user_id, value) VALUES (?, ?, ?) "
                        "ON CONFLICT(key, user_id) DO UPDATE SET value = excluded.value",
                        (key, user_id, json.dumps(value)),
                    )
        return True
    except Exception as e:
        print(f"Error saving settings: {e}")
        return False
