"""
Game Wrapped desktop app: a tray icon that runs the tracker in the background
and opens the dashboard in your browser.

    python app.py              start the app (tray icon)
    python app.py --dashboard  (used internally) run only the dashboard server
    python app.py --list       list the games it knows about
"""
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import date, timedelta

from paths import APP_NAME, DATA_DIR, FROZEN, REPO_URL, VERSION, data, res

PORT = 8519
IS_WINDOWS = sys.platform == "win32"
SETTINGS_PATH = data("app_settings.json")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def redirect_output():
    """A windowed .exe has no console; send any output to app.log instead."""
    if sys.stdout is None or sys.stderr is None:
        log = open(data("app.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def load_settings():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(s):
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)


def first_run_setup():
    art_dir = data("assets", "game_art")
    os.makedirs(art_dir, exist_ok=True)
    note = res("assets", "game_art", "PUT_YOUR_GAME_PICTURES_HERE.txt")
    if os.path.exists(note) and not os.path.exists(os.path.join(art_dir, os.path.basename(note))):
        shutil.copy(note, art_dir)


# ---------------------------------------------------------------------------
# Dashboard (a Streamlit server in a separate process)
# ---------------------------------------------------------------------------
def run_dashboard(lan=False):
    import altair, pandas  # noqa: F401  (makes sure the installer bundles them)
    import art, cards, demo_data, stats, wrapped  # noqa: F401
    import streamlit.components.v1  # noqa: F401
    from streamlit.web import cli as stcli

    sys.argv = [
        "streamlit", "run", res("dashboard.py"),
        "--global.developmentMode=false",
        "--server.headless=true",
        "--server.fileWatcherType=none",
        f"--server.port={PORT}",
        f"--server.address={'0.0.0.0' if lan else '127.0.0.1'}",
        "--browser.gatherUsageStats=false",
        "--client.toolbarMode=viewer",
        "--theme.base=dark",
        "--theme.primaryColor=#a855f7",
        "--theme.backgroundColor=#08040f",
        "--theme.secondaryBackgroundColor=#170a2b",
        "--theme.textColor=#efe7ff",
    ]
    sys.exit(stcli.main())


def selftest():
    """Imports everything the dashboard needs. Used by the build to catch missing modules."""
    import ast
    import importlib
    import traceback
    with open(res("dashboard.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    names.update(["video", "overlay", "habits", "steam_import", "imageio_ffmpeg"])
    names.discard("anthropic")  # optional (AI story slide)
    if IS_WINDOWS:
        names.add("pystray")
    failed = []
    for name in sorted(names):
        try:
            importlib.import_module(name)
        except Exception:
            failed.append(name)
            traceback.print_exc()
    try:
        import imageio_ffmpeg
        assert os.path.exists(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        failed.append("ffmpeg binary")
        traceback.print_exc()
    print("SELFTEST", "FAILED: " + ", ".join(failed) if failed else "OK", flush=True)
    sys.exit(1 if failed else 0)


def port_open(port, host="127.0.0.1"):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "your-pc-ip"


class Dashboard:
    def __init__(self):
        self.proc = None

    def command(self, lan):
        base = [sys.executable] if FROZEN else [sys.executable, os.path.abspath(__file__)]
        return base + ["--dashboard"] + (["--lan"] if lan else [])

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, lan=False):
        if self.running() or port_open(PORT):
            return
        flags = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
        self.proc = subprocess.Popen(self.command(lan), creationflags=flags, cwd=DATA_DIR)

    def open(self, lan=False, notify=None):
        def worker():
            if not port_open(PORT):
                if notify:
                    notify("Opening your dashboard…")
                self.start(lan)
                for _ in range(120):
                    if port_open(PORT):
                        break
                    time.sleep(0.25)
            webbrowser.open(f"http://127.0.0.1:{PORT}")
        threading.Thread(target=worker, daemon=True).start()

    def stop(self):
        if self.running():
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def restart(self, lan):
        self.stop()
        for _ in range(20):
            if not port_open(PORT):
                break
            time.sleep(0.25)
        self.start(lan)


# ---------------------------------------------------------------------------
# Start with Windows
# ---------------------------------------------------------------------------
def autostart_command():
    if FROZEN:
        return f'"{sys.executable}"'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pyw if os.path.exists(pyw) else sys.executable}" "{os.path.abspath(__file__)}"'


def autostart_enabled():
    if not IS_WINDOWS:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(on):
    if not IS_WINDOWS:
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Tray
# ---------------------------------------------------------------------------
def today_hours():
    try:
        con = sqlite3.connect(f"file:{data('playtime.db')}?mode=ro", uri=True, timeout=2)
        row = con.execute("SELECT COALESCE(SUM(active_seconds), 0) FROM sessions WHERE start >= ?",
                          (date.today().isoformat(),)).fetchone()
        con.close()
        return row[0] / 3600
    except sqlite3.Error:
        return 0.0


def fmt(h):
    return f"{h * 60:.0f} min" if h < 1 else f"{h:.1f} h"


def tracker_already_running():
    from tracker import LOCK_PORT
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", LOCK_PORT))
            return False
        except OSError:
            return True


def run_tray():
    import pystray
    from pystray import Menu
    from pystray import MenuItem as Item

    import tracker
    from art import make_icon

    first_run_setup()
    settings = load_settings()
    dash = Dashboard()

    if tracker_already_running():
        # The app (or the old tracker script) is already running: just open the dashboard.
        dash.open()
        time.sleep(3)
        return

    stop, pause, status = threading.Event(), threading.Event(), {"playing": []}
    worker = threading.Thread(target=tracker.run, args=(stop, pause, status), daemon=True)
    worker.start()

    icon = pystray.Icon(APP_NAME, make_icon(64), "Game Wrapped")

    def notify(msg):
        try:
            icon.notify(msg, "Game Wrapped")
        except Exception:
            pass

    def playing_text(_):
        if pause.is_set():
            return "⏸ Tracking paused"
        p = status.get("playing") or []
        return f"🎮 Playing: {', '.join(p)}" if p else "Not playing anything"

    def toggle_pause(_, __):
        pause.clear() if pause.is_set() else pause.set()
        notify("Tracking paused" if pause.is_set() else "Tracking resumed")

    def toggle_lan(_, __):
        settings["lan"] = not settings.get("lan", False)
        save_settings(settings)
        if dash.running() or port_open(PORT):
            threading.Thread(target=dash.restart, args=(settings["lan"],), daemon=True).start()
        if settings["lan"]:
            notify(f"On your phone (same Wi-Fi) open:  http://{lan_ip()}:{PORT}")
        else:
            notify("Phone access turned off")

    def show_phone_link(_, __):
        if not settings.get("lan"):
            toggle_lan(None, None)
        else:
            notify(f"On your phone (same Wi-Fi) open:  http://{lan_ip()}:{PORT}")
        dash.open(settings["lan"], notify)

    def toggle_autostart(_, __):
        set_autostart(not autostart_enabled())

    def open_folder(_, __):
        if IS_WINDOWS:
            os.startfile(DATA_DIR)
        else:
            webbrowser.open(DATA_DIR)

    def copy_overlay_link():
        url = f"http://localhost:{int(load_config().get('overlay_port', 8520))}/overlay"
        if IS_WINDOWS:
            subprocess.run(["clip"], input=url.encode("ascii"), creationflags=subprocess.CREATE_NO_WINDOW)
            notify(f"Copied {url}. In OBS add a Browser source with it (520 x 160).")
        else:
            notify(f"Stream overlay: {url}")

    def quit_app(_, __):
        stop.set()
        worker.join(10)
        if overlay_server:
            overlay_server.shutdown()
        dash.stop()
        icon.stop()

    icon.menu = Menu(
        Item(playing_text, None, enabled=False),
        Item(lambda _: f"Today: {fmt(today_hours())}", None, enabled=False),
        Menu.SEPARATOR,
        Item("Open Game Wrapped", lambda _, __: dash.open(settings.get("lan", False), notify), default=True),
        Item("Open on my phone", show_phone_link),
        Item("Copy stream overlay link", lambda _, __: copy_overlay_link()),
        Menu.SEPARATOR,
        Item("Pause tracking", toggle_pause, checked=lambda _: pause.is_set()),
        Item("Allow phone access (same Wi-Fi)", toggle_lan, checked=lambda _: settings.get("lan", False)),
        Item("Start with Windows", toggle_autostart, checked=lambda _: autostart_enabled(), visible=IS_WINDOWS),
        Menu.SEPARATOR,
        Item("Open data folder", open_folder),
        Item(f"Check for updates (v{VERSION})", lambda _, __: webbrowser.open(REPO_URL + "/releases")),
        Item("Quit", quit_app),
    )

    import overlay
    from config import load_config
    overlay_server = overlay.start(status, int(load_config().get("overlay_port", 8520)))

    def reminders():
        """Break reminders, weekly goal heads-up and daily check-in reminders."""
        from habits import hours_since, played_on_game_day, today_game_day, week_start
        sent = load_settings().get("sent", {})
        break_marks = {}  # game -> how many break reminders this session

        def once(key):
            if sent.get(key):
                return False
            sent[key] = True
            s2 = load_settings()
            s2["sent"] = {k: v for k, v in sent.items() if k.split("|")[-1] >= str(date.today() - timedelta(days=14))}
            save_settings(s2)
            return True

        while not stop.wait(60):
            if pause.is_set():
                continue
            cfg = load_config()
            sessions = status.get("sessions") or {}

            # Daily Steam snapshot, so Steam play gets dates (Steam Deck, other PCs, app closed)
            if cfg.get("steam_import", True) and once(f"steamimport|{date.today()}"):
                try:
                    import steam_import
                    steam_import.import_steam(cfg)
                except Exception:
                    pass

            every = float(cfg.get("break_reminder_hours") or 0)
            for game in list(break_marks):
                if game not in sessions:
                    del break_marks[game]
            if every > 0:
                for game, info in sessions.items():
                    n = int(info["active"] / 3600 // every)
                    if n > break_marks.get(game, 0):
                        break_marks[game] = n
                        notify(f"You've been playing {game} for {fmt(info['active'] / 3600)}. "
                               "Good moment to stretch, drink some water and rest your eyes.")

            goal = float(cfg.get("weekly_goal_hours") or 0)
            if goal > 0:
                wk = week_start()
                if hours_since(data("playtime.db"), wk) >= goal and once(f"goal|{wk}"):
                    notify(f"You've reached your {fmt(goal)} weekly playtime goal.")

            when = (cfg.get("daily_reminder_time") or "").strip()
            games = cfg.get("daily_games") or []
            if when and games and time.strftime("%H:%M") >= when:
                reset = int(cfg.get("daily_reset_hour", 4))
                day = today_game_day(reset)
                missing = [g for g in games if g not in sessions
                           and not played_on_game_day(data("playtime.db"), g, reset)]
                if missing and once(f"daily|{','.join(missing)}|{day}"):
                    notify(f"Daily check-in: you haven't opened {', '.join(missing)} today. "
                           "Log in to keep your streak going.")

    threading.Thread(target=reminders, daemon=True).start()

    def refresher():
        while not stop.is_set():
            p = status.get("playing") or []
            icon.title = f"Game Wrapped · {'Playing ' + ', '.join(p) if p else 'Today ' + fmt(today_hours())}"[:120]
            try:
                icon.update_menu()
            except Exception:
                pass
            stop.wait(15)

    def setup(ic):
        ic.visible = True
        threading.Thread(target=refresher, daemon=True).start()
        if not settings.get("welcomed"):
            settings["welcomed"] = True
            save_settings(settings)
            notify("Game Wrapped is running here in your tray and tracking your games. "
                   "Right-click the icon for options.")

    icon.run(setup)


def main():
    redirect_output()
    args = sys.argv[1:]
    if "--selftest" in args:
        selftest()
    elif "--dashboard" in args:
        run_dashboard(lan="--lan" in args)
    elif "--list" in args or "--now" in args:
        import tracker
        tracker.main()
    else:
        run_tray()


if __name__ == "__main__":
    main()
