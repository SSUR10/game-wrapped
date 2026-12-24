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


DETAILS_CACHE = data("cache", "steam_details.json")


def _release_year(text):
    years = re.findall(r"\b(19[89]\d|20\d\d)\b", text or "")
    return int(years[-1]) if years else None


def fill_details(rows, manifest_names):
    """Adds each game's name and release year (looked up once on the Steam store, then cached)."""
    cache = {}
    for path in (DETAILS_CACHE, NAMES_CACHE):
        try:
            with open(path, encoding="utf-8") as f:
                old = json.load(f)
            for k, v in old.items():
                cache.setdefault(k, v if isinstance(v, dict) else {"name": v})
        except (OSError, ValueError):
            pass

    todo = [r for r in rows if r["minutes"] > 0 and "year" not in cache.get(str(r["appid"]), {})]
    todo.sort(key=lambda r: -r["minutes"])

    def lookup(r):
        try:
            d = _http(f"https://store.steampowered.com/api/appdetails?appids={r['appid']}"
                      "&filters=basic,release_date", 8)[str(r["appid"])]
            if not d.get("success"):
                return r["appid"], {"year": None}
            info = d["data"]
            return r["appid"], {"name": info.get("name"),
                                "year": _release_year(info.get("release_date", {}).get("date"))}
        except Exception:
            return r["appid"], None  # offline or rate limited: try again next time

    with ThreadPoolExecutor(max_workers=4) as pool:
        for appid, info in pool.map(lookup, todo[:150]):
            if info is not None:
                merged = cache.get(str(appid), {})
                merged.update({k: v for k, v in info.items() if v is not None or k == "year"})
                cache[str(appid)] = merged
    os.makedirs(os.path.dirname(DETAILS_CACHE), exist_ok=True)
    with open(DETAILS_CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f)
    for r in rows:
        c = cache.get(str(r["appid"]), {})
        r["name"] = r["name"] or manifest_names.get(r["appid"]) or c.get("name") or f"Steam app {r['appid']}"
        r["release_year"] = c.get("year")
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
    cols = {r[1] for r in db.execute("PRAGMA table_info(steam_library)")}
    if "release_year" not in cols:
        db.execute("ALTER TABLE steam_library ADD COLUMN release_year INTEGER")
    db.execute("""CREATE TABLE IF NOT EXISTS steam_snapshots (
        day TEXT, appid INTEGER, name TEXT, minutes INTEGER, PRIMARY KEY (day, appid))""")


def import_steam(cfg):
    """Refreshes the Steam library and saves today's snapshot. Returns (games, message)."""
    from tracker import open_db, steam_games, steam_root

    rows, source = [], ""
    if cfg.get("steam_api_key") and cfg.get("steam_id"):
        rows, source = read_web_api(cfg["steam_api_key"], cfg["steam_id"]), "Steam Web API"
    if not rows:
        rows, source = read_local(steam_root()), "Steam's files on this PC"
        if not rows:
            return 0, "No Steam playtime found on this PC. Is Steam installed and have you signed in?"
    manifest = {g.appid: g.name for g in steam_games() if g.appid}
    rows = fill_details(rows, manifest)

    ignore = {g.lower() for g in cfg.get("ignore_games", [])}
    rows = [r for r in rows if r["name"] and r["name"].lower() not in ignore
            and not any(w in r["name"].lower() for w in SKIP_WORDS)]
    now = datetime.now()
    db = open_db()
    ensure_table(db)
    db.execute("DELETE FROM steam_library")
    db.executemany("INSERT INTO steam_library (appid, name, playtime_minutes, last_played, imported_at, release_year) "
                   "VALUES (?, ?, ?, ?, ?, ?)", [
        (r["appid"], r["name"], int(r["minutes"]),
         datetime.fromtimestamp(r["last_played"]).isoformat(timespec="seconds") if r["last_played"] else None,
         now.isoformat(timespec="seconds"), r.get("release_year")) for r in rows])
    db.executemany("INSERT OR REPLACE INTO steam_snapshots VALUES (?, ?, ?, ?)",
                   [(now.date().isoformat(), r["appid"], r["name"], int(r["minutes"])) for r in rows if r["minutes"]])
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
        df = pd.DataFrame(columns=["appid", "name", "playtime_minutes", "last_played", "imported_at", "release_year"])
    finally:
        con.close()
    if "release_year" not in df:
        df["release_year"] = None
    if not df.empty:
        df["hours"] = df["playtime_minutes"] / 60
        df["last_played"] = pd.to_datetime(df["last_played"])
    return df


# ---- Turning Steam totals into yearly hours ------------------------------------
def _key(name):
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def dated_extras(db_path, tracked):
    """Hours Steam counted between two daily snapshots that the tracker didn't see
    (Steam Deck, another PC, or Game Wrapped not running). Returns session-like rows."""
    import pandas as pd
    con = sqlite3.connect(db_path)
    try:
        snaps = pd.read_sql_query("SELECT * FROM steam_snapshots ORDER BY day", con)
    except Exception:
        return pd.DataFrame()
    finally:
        con.close()
    if snaps.empty:
        return pd.DataFrame()
    rows = []
    for appid, g in snaps.groupby("appid"):
        g = g.sort_values("day")
        for prev, cur in zip(g.itertuples(), list(g.itertuples())[1:]):
            gained = (cur.minutes - prev.minutes) / 60
            if gained <= 0.05:
                continue
            start, end = pd.Timestamp(prev.day), pd.Timestamp(cur.day) + pd.Timedelta(days=1)
            seen = 0.0
            if len(tracked):
                m = (tracked["game"].map(_key) == _key(cur.name)) & (tracked["start"] >= start) & (tracked["start"] < end)
                seen = tracked.loc[m, "hours"].sum()
            extra = gained - seen
            if extra > 0.05:
                day = pd.Timestamp(cur.day) - pd.Timedelta(days=1) if cur.day != prev.day else pd.Timestamp(cur.day)
                rows.append({"game": cur.name, "start": day + pd.Timedelta(hours=12),
                             "end": day + pd.Timedelta(hours=12), "active_seconds": extra * 3600})
    return pd.DataFrame(rows)


def credited_hours(lib, year, tracked_all, marked_names):
    """Undated Steam hours that belong to `year`:
    games released that year (all their hours must be from it) plus games you marked
    as started that year, minus hours that are already counted with dates."""
    import pandas as pd
    if lib is None or lib.empty:
        return pd.DataFrame(columns=["game", "hours", "reason"])
    marked = {_key(n) for n in marked_names}
    dated = tracked_all.groupby(tracked_all["game"].map(_key))["hours"].sum() if len(tracked_all) else {}
    out = []
    for r in lib.itertuples():
        if not r.playtime_minutes:
            continue
        lp = r.last_played
        played_this_year = lp is not None and not pd.isna(lp) and lp.year == year
        released = r.release_year if r.release_year == r.release_year else None  # NaN check
        reason = None
        if released and int(released) == year and played_this_year:
            reason = f"released in {year}"
        elif _key(r.name) in marked:
            reason = f"you started it in {year}"
        if not reason:
            continue
        remaining = r.playtime_minutes / 60 - float(dated.get(_key(r.name), 0) if len(dated) else 0)
        if remaining > 0.05:
            out.append({"game": r.name, "hours": remaining, "reason": reason})
    return pd.DataFrame(out, columns=["game", "hours", "reason"])
