"""Where Game Wrapped keeps its files.

- App files (code, fonts) live next to the code, or inside the installed app.
- Your data (playtime.db, games.json, logs, downloaded art, your pictures) lives in:
    installed app:  %LOCALAPPDATA%\\GameWrapped
    running from source:  the project folder (same as before)
  Set the GAME_WRAPPED_DATA environment variable to use another folder.
"""
import os
import sys

APP_NAME = "GameWrapped"
VERSION = "1.1.0"
REPO_URL = "https://github.com/SSUR10/game-wrapped"

FROZEN = getattr(sys, "frozen", False)
RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def _data_dir():
    if os.environ.get("GAME_WRAPPED_DATA"):
        return os.environ["GAME_WRAPPED_DATA"]
    if FROZEN:
        root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local/share")
        return os.path.join(root, APP_NAME)
    return RES_DIR


DATA_DIR = _data_dir()
os.makedirs(DATA_DIR, exist_ok=True)


def res(*parts):
    """A file shipped with the app."""
    return os.path.join(RES_DIR, *parts)


def data(*parts):
    """A file in the user's data folder."""
    return os.path.join(DATA_DIR, *parts)
