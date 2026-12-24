"""
Imports your lifetime Steam playtime, so a new install doesn't start empty.

Two ways, tried in this order:
  1. Steam's own files on this PC (no setup). Steam keeps each game's total
     playtime and last-played date in userdata/<id>/config/localconfig.vdf.
  2. The Steam Web API, if you add a key and your Steam ID in Settings
     (covers everything on your account, with names).

The totals have no dates, so they go into an "All-time on Steam" section,
not into a year's Wrapped.
"""
import glob
import json
import os
import re
import sqlite3
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from paths import data

NAMES_CACHE = data("cache", "steam_names.json")
SKIP_WORDS = ("redistributable", "steamworks", "proton", "steam linux runtime", "soundtrack",
              "dedicated server", "sdk", "wallpaper engine", "steamvr")


# ---- VDF (Valve's text format) ---------------------------------------------
def parse_vdf(text):
    tokens = re.findall(r'"((?:[^"\\]|\\.)*)"|([{}])', text)
    root, stack, key = {}, [], None
    cur = root
    for quoted, brace in tokens:
        if brace == "{":
            new = {}
            cur[key] = new
            stack.append(cur)
            cur, key = new, None
        elif brace == "}":
            cur = stack.pop() if stack else root
        elif key is None:
            key = quoted
        else:
            cur[key] = quoted
            key = None
    return root


def _get(d, *path):
    for p in path:
        if not isinstance(d, dict):
            return None
        match = next((k for k in d if k.lower() == p.lower()), None)
        if match is None:
            return None
        d = d[match]
    return d


# ---- Local files -------------------------------------------------------------
def find_localconfig(steam_root):
    files = glob.glob(os.path.join(steam_root, "userdata", "*", "config", "localconfig.vdf"))
    return max(files, key=os.path.getmtime) if files else None


def read_local(steam_root):
    path = find_localconfig(steam_root) if steam_root else None
    if not path:
        return []
    with open(path, encoding="utf-8", errors="ignore") as f:
        tree = parse_vdf(f.read())
    apps = _get(tree, "UserLocalConfigStore", "Software", "Valve", "Steam", "apps") or {}
    out = []
    for appid, info in apps.items():
        if not (appid.isdigit() and isinstance(info, dict)):
            continue
        minutes = int(info.get("Playtime", info.get("playtime", 0)) or 0)
        last = int(info.get("LastPlayed", info.get("lastplayed", 0)) or 0)
        if minutes or last:
            out.append({"appid": int(appid), "name": None, "minutes": minutes, "last_played": last})
    return out


def _http(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "GameWrapped/1.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def fill_names(rows, manifest_names):
    cache = {}
    try:
        with open(NAMES_CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except (OSError, ValueError):
        pass
    for r in rows:
        r["name"] = r["name"] or manifest_names.get(r["appid"]) or cache.get(str(r["appid"]))
    missing = [r for r in rows if not r["name"] and r["minutes"] > 0]
    missing.sort(key=lambda r: -r["minutes"])

    def lookup(r):
        try:
            d = _http(f"https://store.steampowered.com/api/appdetails?appids={r['appid']}&filters=basic", 8)
            name = d[str(r["appid"])]["data"]["name"]
        except Exception:
            name = None
        return r["appid"], name

    with ThreadPoolExecutor(max_workers=4) as pool:
        for appid, name in pool.map(lookup, missing[:120]):
            if name:
                cache[str(appid)] = name
    os.makedirs(os.path.dirname(NAMES_CACHE), exist_ok=True)
    with open(NAMES_CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f)
    for r in rows:
        r["name"] = r["name"] or cache.get(str(r["appid"])) or f"Steam app {r['appid']}"
    return rows


# ---- Web API -------------------------------------------------------------------
def resolve_steam_id(key, steam_id):
    s = steam_id.strip().rstrip("/")
    m = re.search(r"(7656\d{13})", s)
    if m:
        return m.group(1)
    vanity = s.split("/id/")[-1] if "/id/" in s else s
    d = _http("https://api.steampowered.com/ISteamUser/ResolveVanityURL/v1/?key="
              f"{urllib.parse.quote(key)}&vanityurl={urllib.parse.quote(vanity)}")
    if d.get("response", {}).get("success") == 1:
        return d["response"]["steamid"]
    raise ValueError("Couldn't find that Steam profile. Paste your profile link or 17-digit Steam ID.")


def read_web_api(key, steam_id):
    sid = resolve_steam_id(key, steam_id)
    d = _http("https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/?include_appinfo=1"
              f"&include_played_free_games=1&key={urllib.parse.quote(key)}&steamid={sid}", 20)
    games = d.get("response", {}).get("games")
    if games is None:
        raise ValueError("Steam returned no games. In Steam → Profile → Edit Profile → Privacy, "
                         "set 'Game details' to Public.")
    return [{"appid": g["appid"], "name": g.get("name"), "minutes": g.get("playtime_forever", 0),
             "last_played": g.get("rtime_last_played", 0)} for g in games]


# ---- Storage -------------------------------------------------------------------
def ensure_table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS steam_library (
        appid INTEGER PRIMARY KEY, name TEXT, playtime_minutes INTEGER,
        last_played TEXT, imported_at TEXT)""")


def import_steam(cfg):
    """Returns (number of games, message)."""
    from tracker import open_db, steam_games, steam_root

    rows, source = [], ""
    if cfg.get("steam_api_key") and cfg.get("steam_id"):
        rows, source = read_web_api(cfg["steam_api_key"], cfg["steam_id"]), "Steam Web API"
    if not rows:
        rows, source = read_local(steam_root()), "Steam's files on this PC"
        if not rows:
            return 0, "No Steam playtime found on this PC. Is Steam installed and have you signed in?"
        manifest = {g.appid: g.name for g in steam_games() if g.appid}
        rows = fill_names(rows, manifest)

    ignore = {g.lower() for g in cfg.get("ignore_games", [])}
    rows = [r for r in rows if r["name"] and r["name"].lower() not in ignore
            and not any(w in r["name"].lower() for w in SKIP_WORDS)]
    now = datetime.now().isoformat(timespec="seconds")
    db = open_db()
    ensure_table(db)
    db.execute("DELETE FROM steam_library")
    db.executemany("INSERT OR REPLACE INTO steam_library VALUES (?, ?, ?, ?, ?)", [
        (r["appid"], r["name"], int(r["minutes"]),
         datetime.fromtimestamp(r["last_played"]).isoformat(timespec="seconds") if r["last_played"] else None,
         now) for r in rows])
    db.commit()
    db.close()
    played = sum(1 for r in rows if r["minutes"] > 0)
    return played, f"Imported {played} played games from {source}."


def load_library(db_path):
    import pandas as pd
    con = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query("SELECT * FROM steam_library", con)
    except Exception:
        df = pd.DataFrame(columns=["appid", "name", "playtime_minutes", "last_played", "imported_at"])
    finally:
        con.close()
    if not df.empty:
        df["hours"] = df["playtime_minutes"] / 60
        df["last_played"] = pd.to_datetime(df["last_played"])
    return df
