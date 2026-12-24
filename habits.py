"""Daily check-in streaks (for gacha games) and weekly totals."""
import sqlite3
from datetime import date, datetime, timedelta

import pandas as pd


def game_day(ts, reset_hour):
    """The 'game day' a moment belongs to. With a 4 AM reset, 2 AM counts as yesterday."""
    return (pd.Timestamp(ts) - pd.Timedelta(hours=reset_hour)).date()


def today_game_day(reset_hour, now=None):
    return game_day(now or datetime.now(), reset_hour)


def daily_status(df_all, game, reset_hour, now=None):
    """-> dict(done_today, streak, best, days=set of game days played)."""
    today = today_game_day(reset_hour, now)
    sub = df_all[df_all["game"] == game] if not df_all.empty else df_all
    days = {game_day(t, reset_hour) for t in sub["start"]} if len(sub) else set()
    done = today in days

    # Current streak: counts back from today (or yesterday, if today isn't done yet)
    streak, d = 0, today if done else today - timedelta(days=1)
    while d in days:
        streak += 1
        d -= timedelta(days=1)

    best = run = 0
    prev = None
    for d in sorted(days):
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        best = max(best, run)
        prev = d
    return {"done_today": done, "streak": streak, "best": best, "days": days, "today": today}


def week_start(now=None):
    d = (now or datetime.now()).date()
    return d - timedelta(days=d.weekday())


def hours_since(db_path, since):
    """Total tracked hours since a date (reads the database directly; used by the tray)."""
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2)
        row = con.execute("SELECT COALESCE(SUM(active_seconds), 0) FROM sessions WHERE start >= ?",
                          (since.isoformat() if isinstance(since, date) else since,)).fetchone()
        con.close()
        return row[0] / 3600
    except sqlite3.Error:
        return 0.0


def played_on_game_day(db_path, game, reset_hour, now=None):
    now = now or datetime.now()
    day_start = datetime.combine(today_game_day(reset_hour, now), datetime.min.time()) + timedelta(hours=reset_hour)
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2)
        row = con.execute("SELECT COUNT(*) FROM sessions WHERE game = ? AND start >= ?",
                          (game, day_start.isoformat(timespec="seconds"))).fetchone()
        con.close()
        return row[0] > 0
    except sqlite3.Error:
        return False
