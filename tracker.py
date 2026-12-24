"""
Game Wrapped - background tracker.

Watches running processes every few seconds, recognises games (Steam, Epic
and anything you add in games.json) and logs play sessions to playtime.db.

Usage:
    python tracker.py           run the tracker (use pythonw to hide the window)
    python tracker.py --list    show every game it knows about
    python tracker.py --now     show which known games are running right now
"""
import ctypes
import glob
import json
import logging
import os
import re
import socket
import sqlite3
import sys
import time
from datetime import datetime

import psutil

from paths import data, res

DB_PATH = data("playtime.db")
CONFIG_PATH = data("games.json")
EXAMPLE_CONFIG_PATH = res("games.example.json")
LOG_PATH = data("tracker.log")
LOCK_PORT = 47823  # stops two trackers from running at once
IS_WINDOWS = sys.platform == "win32"


# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------
DEFAULT_CONFIG = {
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
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if not os.path.exists(CONFIG_PATH) and os.path.exists(EXAMPLE_CONFIG_PATH):
        import shutil
        shutil.copy(EXAMPLE_CONFIG_PATH, CONFIG_PATH)  # first run: start from the example
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    return cfg


# --------------------------------------------------------------------------
# Game rules
# --------------------------------------------------------------------------
def norm(path):
    return os.path.normcase(os.path.normpath(path)) if path else ""


class Game:
    """A game and the rule for spotting its process."""

    def __init__(self, name, exes=None, folder=None, path_contains=None, source="manual", appid=None):
        self.name = name
        self.appid = appid  # Steam app id, used to fetch game art
        self.exes = {e.lower() for e in (exes or [])}
        self.folder = norm(folder) + os.sep if folder else None
        self.path_contains = path_contains.lower() if path_contains else None
        self.source = source
        # Used only when Windows hides a process's full path (common for
        # games started as admin or protected by anti-cheat).
        self.fallback_exes = set()

    def matches(self, exe_name, exe_path):
        if self.exes and exe_name not in self.exes:
            return False
        if self.folder:
            if exe_path:
                if not exe_path.startswith(self.folder):
                    return False
            elif exe_name not in self.fallback_exes:
                return False
        if self.path_contains and exe_path and self.path_contains not in exe_path.lower():
            return False
        return bool(self.exes or self.folder)

    def __repr__(self):
        rule = self.folder or ", ".join(sorted(self.exes))
        return f"{self.name}  [{self.source}]  {rule}"


def exe_names_in(folder, ignore, max_depth=4):
    found = set()
    root_depth = folder.rstrip(os.sep).count(os.sep)
    for dirpath, dirnames, filenames in os.walk(folder):
        if dirpath.count(os.sep) - root_depth >= max_depth:
            dirnames[:] = []
        for fn in filenames:
            low = fn.lower()
            if low.endswith(".exe") and low not in ignore:
                found.add(low)
    return found


def steam_root():
    if IS_WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                return winreg.QueryValueEx(k, "SteamPath")[0]
        except OSError:
            pass
    for p in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam",
              os.path.expanduser("~/.steam/steam")):
        if os.path.isdir(p):
            return p
    return None


STEAM_SKIP = ("redistributable", "steamworks", "proton", "steam linux runtime",
              "soundtrack", "dedicated server", "sdk")


def steam_games():
    root = steam_root()
    if not root:
        return []
    libraries = {root}
    vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
    if os.path.exists(vdf):
        with open(vdf, encoding="utf-8", errors="ignore") as f:
            for m in re.finditer(r'"path"\s+"([^"]+)"', f.read()):
                libraries.add(m.group(1).replace("\\\\", "\\"))
    games = []
    for lib in libraries:
        for acf in glob.glob(os.path.join(lib, "steamapps", "appmanifest_*.acf")):
            with open(acf, encoding="utf-8", errors="ignore") as f:
                text = f.read()
            name = re.search(r'"name"\s+"([^"]+)"', text)
            installdir = re.search(r'"installdir"\s+"([^"]+)"', text)
            if not (name and installdir):
                continue
            if any(word in name.group(1).lower() for word in STEAM_SKIP):
                continue
            folder = os.path.join(lib, "steamapps", "common", installdir.group(1))
            appid = re.search(r"appmanifest_(\d+)\.acf$", acf)
            if os.path.isdir(folder):
                games.append(Game(name.group(1), folder=folder, source="steam",
                                  appid=int(appid.group(1)) if appid else None))
    return games


def epic_games():
    manifests = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                             "Epic", "EpicGamesLauncher", "Data", "Manifests")
    games = []
    for item in glob.glob(os.path.join(manifests, "*.item")):
        try:
            with open(item, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        cats = [c.lower() for c in data.get("AppCategories", [])]
        if cats and "games" not in cats:
            continue
        name, loc = data.get("DisplayName"), data.get("InstallLocation")
        if name and loc and os.path.isdir(loc):
            games.append(Game(name, folder=loc, source="epic"))
    return games


def build_game_list(cfg):
    ignore_exe = {e.lower() for e in cfg["ignore_exe"]}
    ignore_games = {g.lower() for g in cfg["ignore_games"]}
    games, seen = [], set()

    def add(game):
        key = game.name.lower()
        if key in seen or key in ignore_games:
            return
        seen.add(key)
        if game.folder:
            game.fallback_exes = exe_names_in(game.folder, ignore_exe)
        games.append(game)

    # Your own entries come first so they win over auto-detected ones.
    for g in cfg["games"]:
        add(Game(g["name"], exes=g.get("exe"), folder=g.get("folder"),
                 path_contains=g.get("path_contains"), source="manual"))
    if cfg["auto_detect_steam"]:
        for g in steam_games():
            add(g)
    if cfg["auto_detect_epic"]:
        for g in epic_games():
            add(g)
    return games


def running_games(games, ignore_exe):
    running = set()
    for proc in psutil.process_iter(["name", "exe"]):
        try:
            name = (proc.info["name"] or "").lower()
            exe = norm(proc.info["exe"])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        if not name or name in ignore_exe:
            continue
        for g in games:
            if g.matches(name, exe):
                running.add(g.name)
                break
    return running


# --------------------------------------------------------------------------
# Idle detection (keyboard, mouse and Xbox-style controllers)
# --------------------------------------------------------------------------
class _LastInput(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


class _Gamepad(ctypes.Structure):
    _fields_ = [("wButtons", ctypes.c_ushort), ("bLeftTrigger", ctypes.c_ubyte),
                ("bRightTrigger", ctypes.c_ubyte), ("sThumbLX", ctypes.c_short),
                ("sThumbLY", ctypes.c_short), ("sThumbRX", ctypes.c_short),
                ("sThumbRY", ctypes.c_short)]


class _XState(ctypes.Structure):
    _fields_ = [("dwPacketNumber", ctypes.c_uint), ("Gamepad", _Gamepad)]


class ActivityWatcher:
    def __init__(self):
        self.xinput = None
        self.packets = [None] * 4
        self.last_pad_activity = time.time()
        if IS_WINDOWS:
            for dll in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
                try:
                    self.xinput = getattr(ctypes.windll, dll)
                    break
                except OSError:
                    continue

    def _keyboard_mouse_idle(self):
        if not IS_WINDOWS:
            return 0.0
        info = _LastInput()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        ticks = ctypes.windll.kernel32.GetTickCount()
        return ((ticks - info.dwTime) & 0xFFFFFFFF) / 1000.0

    def _check_controllers(self):
        if not self.xinput:
            return
        for i in range(4):
            state = _XState()
            if self.xinput.XInputGetState(i, ctypes.byref(state)) != 0:
                self.packets[i] = None
                continue
            if self.packets[i] is not None and state.dwPacketNumber != self.packets[i]:
                self.last_pad_activity = time.time()
            self.packets[i] = state.dwPacketNumber

    def idle_seconds(self):
        self._check_controllers()
        pad_idle = time.time() - self.last_pad_activity if self.xinput else float("inf")
        return min(self._keyboard_mouse_idle(), pad_idle)


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------
def open_db(path=DB_PATH):
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game TEXT NOT NULL,
        start TEXT NOT NULL,
        end TEXT NOT NULL,
        active_seconds REAL NOT NULL DEFAULT 0
    )""")
    db.commit()
    return db


def iso(ts):
    return datetime.fromtimestamp(ts).isoformat(timespec="seconds")


class SessionLog:
    def __init__(self, db, cfg):
        self.db = db
        self.cfg = cfg
        self.open = {}  # game -> {"id", "active", "end", "saved"}

    def start(self, game, now):
        cur = self.db.execute(
            "INSERT INTO sessions (game, start, end, active_seconds) VALUES (?, ?, ?, 0)",
            (game, iso(now), iso(now)))
        self.db.commit()
        self.open[game] = {"id": cur.lastrowid, "active": 0.0, "end": now, "saved": now}
        logging.info("Started: %s", game)

    def save(self, game):
        s = self.open[game]
        self.db.execute("UPDATE sessions SET end = ?, active_seconds = ? WHERE id = ?",
                        (iso(s["end"]), round(s["active"], 1), s["id"]))
        self.db.commit()
        s["saved"] = time.time()

    def close(self, game):
        s = self.open[game]
        if s["active"] < self.cfg["min_session_seconds"]:
            self.db.execute("DELETE FROM sessions WHERE id = ?", (s["id"],))
            self.db.commit()
            logging.info("Dropped short session: %s (%.0fs)", game, s["active"])
        else:
            self.save(game)
            logging.info("Ended: %s (%.1f min played)", game, s["active"] / 60)
        del self.open[game]

    def close_all(self):
        for game in list(self.open):
            self.close(game)


# --------------------------------------------------------------------------
# Main loop
# --------------------------------------------------------------------------
def run(stop_event=None, pause_event=None, status=None):
    """Runs until stop_event is set (or Ctrl+C). Returns False if already running.

    pause_event: while set, nothing is tracked.
    status: optional dict that gets {"playing": [...]} kept up to date.
    """
    import threading
    stop_event = stop_event or threading.Event()
    pause_event = pause_event or threading.Event()
    status = status if status is not None else {}

    try:
        lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        lock.bind(("127.0.0.1", LOCK_PORT))
    except OSError:
        print("The tracker is already running.")
        return False

    handlers = [logging.FileHandler(LOG_PATH, encoding="utf-8")]
    if sys.stdout:
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", handlers=handlers)

    cfg = load_config()
    games = build_game_list(cfg)
    ignore_exe = {e.lower() for e in cfg["ignore_exe"]}
    logging.info("Tracker started. Watching %d games.", len(games))

    log = SessionLog(open_db(), cfg)
    activity = ActivityWatcher()
    last_tick = last_scan = time.time()
    poll = cfg["poll_seconds"]

    try:
        while not stop_event.is_set():
            now = time.time()
            gap, last_tick = now - last_tick, now

            if pause_event.is_set():
                log.close_all()
                status["playing"] = []
                stop_event.wait(poll)
                continue

            if now - last_scan > cfg["rescan_library_seconds"]:
                cfg = load_config()
                games = build_game_list(cfg)
                ignore_exe = {e.lower() for e in cfg["ignore_exe"]}
                last_scan = now

            running = running_games(games, ignore_exe)
            status["playing"] = sorted(running)
            # A long gap means the PC was asleep, so that time doesn't count.
            counting = gap < poll * 4 and activity.idle_seconds() < cfg["idle_limit_seconds"]

            for game in running:
                if game not in log.open:
                    log.start(game, now)
                    continue
                s = log.open[game]
                if counting:
                    s["active"] += gap
                s["end"] = now
                if now - s["saved"] >= cfg["save_every_seconds"]:
                    log.save(game)

            for game in list(log.open):
                if game not in running:
                    log.close(game)

            stop_event.wait(poll)
    except KeyboardInterrupt:
        pass
    finally:
        log.close_all()
        lock.close()
        logging.info("Tracker stopped.")
    return True


def main():
    if "--list" in sys.argv or "--now" in sys.argv:
        cfg = load_config()
        games = build_game_list(cfg)
        if "--list" in sys.argv:
            print(f"{len(games)} games known:\n")
            for g in games:
                print("  ", g)
        else:
            now = running_games(games, {e.lower() for e in cfg["ignore_exe"]})
            print("Running now:", ", ".join(sorted(now)) if now else "no known games")
        return
    run()


if __name__ == "__main__":
    main()
