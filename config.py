"""Settings in games.json, shared by the tracker, tray app and dashboard."""
import json
import os
import shutil

from paths import data, res

CONFIG_PATH = data("games.json")
EXAMPLE_CONFIG_PATH = res("games.example.json")

DEFAULT_CONFIG = {
    # Tracking
    "poll_seconds": 5,
    "idle_limit_seconds": 600,
    "min_session_seconds": 60,
    "save_every_seconds": 60,
    "rescan_library_seconds": 600,
    "auto_detect_steam": True,
    "auto_detect_epic": True,
    "games": [],
    "ignore_games": [],
    "ignore_exe": [],
    # Profile and art
    "player_name": "",
    "steamgriddb_api_key": "",
    # Steam import (lifetime playtime)
    "steam_import": True,
    "steam_api_key": "",
    "steam_id": "",
    # Daily check-ins (gacha games)
    "daily_games": [],
    "daily_reset_hour": 4,
    "daily_reminder_time": "21:00",
    # Wellbeing
    "break_reminder_hours": 0,
    "weekly_goal_hours": 0,
    # Stream overlay
    "overlay_port": 8520,
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if not os.path.exists(CONFIG_PATH) and os.path.exists(EXAMPLE_CONFIG_PATH):
        shutil.copy(EXAMPLE_CONFIG_PATH, CONFIG_PATH)  # first run: start from the example
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg.update(json.load(f))
        except ValueError:
            pass  # a typo in games.json shouldn't stop the app; defaults are used
    return cfg


def save_config(updates):
    """Changes only the given keys and keeps everything else in games.json."""
    current = {}
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            current = json.load(f)
    current.update(updates)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(current, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CONFIG_PATH)
