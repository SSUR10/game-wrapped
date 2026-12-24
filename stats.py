"""Turns raw sessions into the numbers the dashboard and Wrapped show."""
import calendar
import sqlite3
from datetime import timedelta

import pandas as pd


def load_sessions(db_path):
    con = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query("SELECT * FROM sessions", con)
    except Exception:
        df = pd.DataFrame(columns=["id", "game", "start", "end", "active_seconds"])
    finally:
        con.close()
    if df.empty:
        return df
    df["start"] = pd.to_datetime(df["start"])
    df["end"] = pd.to_datetime(df["end"])
    df["hours"] = df["active_seconds"] / 3600
    df["date"] = df["start"].dt.date
    df["year"] = df["start"].dt.year
    df["month"] = df["start"].dt.month
    df["weekday"] = df["start"].dt.dayofweek
    df["hour"] = df["start"].dt.hour
    return df


def longest_streak(dates):
    """Most consecutive days with at least one session -> (days, first, last)."""
    days = sorted(set(dates))
    if not days:
        return 0, None, None
    best = (1, days[0], days[0])
    run_start = prev = days[0]
    length = 1
    for d in days[1:]:
        if d - prev == timedelta(days=1):
            length += 1
        else:
            run_start, length = d, 1
        if length > best[0]:
            best = (length, run_start, d)
        prev = d
    return best


def fmt_hours(h):
    if h < 1:
        return f"{h * 60:.0f} min"
    return f"{h:,.1f} h"


def summarize(df):
    """Everything the Wrapped needs, for one year's sessions."""
    if df.empty:
        return None
    by_game = df.groupby("game")["hours"].sum().sort_values(ascending=False)
    by_month = df.groupby("month")["hours"].sum().reindex(range(1, 13), fill_value=0)
    by_weekday = df.groupby("weekday")["hours"].sum().reindex(range(7), fill_value=0)
    longest = df.loc[df["hours"].idxmax()]
    streak = longest_streak(df["date"])

    total = df["hours"].sum()
    late_night = df.loc[df["hour"].between(0, 4), "hours"].sum()
    top_share = by_game.iloc[0] / total if total else 0
    avg_session = df["hours"].mean()

    first_session = df.sort_values("start").iloc[0]
    new_games = len(by_game)

    if top_share >= 0.5:
        persona = ("The Loyalist", f"Over half my playtime went to {by_game.index[0]}. I know what I like.")
    elif late_night / total >= 0.25 if total else False:
        persona = ("The Night Owl", "A big chunk of my gaming started after midnight.")
    elif new_games >= 15:
        persona = ("The Explorer", f"{new_games} different games. Always exploring new worlds.")
    elif avg_session >= 3:
        persona = ("The Marathoner", "When I sit down to play, I really sit down.")
    else:
        persona = ("The All-Rounder", "A healthy mix of games, sessions and time.")

    return {
        "total_hours": total,
        "total_days": total / 24,
        "sessions": len(df),
        "games_played": new_games,
        "days_played": df["date"].nunique(),
        "by_game": by_game,
        "by_month": by_month,
        "by_weekday": by_weekday,
        "top_game": by_game.index[0],
        "top_game_hours": by_game.iloc[0],
        "top_game_share": top_share,
        "top_game_sessions": int((df["game"] == by_game.index[0]).sum()),
        "longest_session_hours": longest["hours"],
        "longest_session_game": longest["game"],
        "longest_session_date": longest["start"],
        "streak_days": streak[0],
        "streak_start": streak[1],
        "streak_end": streak[2],
        "busiest_month": calendar.month_name[int(by_month.idxmax())],
        "busiest_month_hours": by_month.max(),
        "favourite_weekday": calendar.day_name[int(by_weekday.idxmax())],
        "late_night_share": late_night / total if total else 0,
        "avg_session_hours": avg_session,
        "first_game": first_session["game"],
        "first_date": first_session["start"],
        "persona": persona,
    }
