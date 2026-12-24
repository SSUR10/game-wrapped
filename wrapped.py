"""Builds the Wrapped slides from the yearly summary. Used by both the
dashboard (animated web version) and cards.py (shareable PNGs)."""
from art import CYAN, MAGENTA, PINK, PURPLE
import calendar

from stats import fmt_hours


def build_slides(s, year, story=None):
    top = s["top_game"]
    top5 = [(g, f"{fmt_hours(h)} · {h / s['total_hours']:.0%}") for g, h in s["by_game"].head(5).items()]
    night = s["late_night_share"]
    streak_sub = (f"{s['streak_start']:%d %b} to {s['streak_end']:%d %b}, without missing a day."
                  if s["streak_days"] > 1 else "Plenty of room to grow next year.")

    top3 = list(s["by_game"].head(3).index)
    months = [round(float(v), 1) for v in s["by_month"].values]
    slides = [
        {"id": "summary", "title": "Summary", "kicker": f"My {year} in games",
         "game": top, "big": f"{s['total_hours']:,.0f} HOURS",
         "sub": f"#1 game: {top}", "color": MAGENTA,
         "stats": [("Sessions", f"{s['sessions']:,}"), ("Games", str(s["games_played"])),
                   ("Best streak", f"{s['streak_days']} days"),
                   ("Longest session", fmt_hours(s["longest_session_hours"]))]},
        {"id": "total", "title": "Time played", "kicker": "Time played", "bg_game": top,
         "big": f"{s['total_hours']:,.0f} HOURS", "color": PURPLE,
         "visual": {"type": "fan", "games": top3},
         "sub": f"That's {s['total_days']:.1f} full days across {s['sessions']:,} sessions "
                f"on {s['days_played']} different days."},
        {"id": "first", "title": "First game", "kicker": "It all started with",
         "game": s["first_game"], "big": s["first_game"].upper(), "color": CYAN,
         "sub": f"My first session of {year}, on {s['first_date']:%d %B}."},
        {"id": "top", "title": "#1 game", "kicker": f"My #1 game of {year}", "game": top,
         "big": top.upper(), "color": MAGENTA,
         "sub": f"{fmt_hours(s['top_game_hours'])} over {s['top_game_sessions']} sessions. "
                f"{s['top_game_share']:.0%} of my whole year."},
        {"id": "top5", "title": "Top 5", "kicker": "My top 5 games", "bg_game": top,
         "list": top5, "color": PURPLE},
        {"id": "longest", "title": "Longest session", "kicker": "My longest session",
         "game": s["longest_session_game"], "big": fmt_hours(s["longest_session_hours"]).upper(),
         "color": PINK,
         "sub": f"{s['longest_session_game']} on {s['longest_session_date']:%d %B}. No breaks."},
        {"id": "streak", "title": "Streak", "kicker": "Longest streak", "bg_game": top,
         "big": f"{s['streak_days']} DAYS", "sub": streak_sub, "color": CYAN,
         "visual": {"type": "streak", "days": int(s["streak_days"])}},
        {"id": "month", "title": "Busiest month", "kicker": "My busiest month", "bg_game": top,
         "big": s["busiest_month"].upper(), "color": PURPLE,
         "visual": {"type": "bars", "values": months, "labels": [m[0] for m in calendar.month_abbr[1:]]},
         "sub": f"{fmt_hours(s['busiest_month_hours'])} played. Favourite day to play: {s['favourite_weekday']}."},
        {"id": "night", "title": "After midnight", "kicker": "After midnight",
         "big": f"{night:.0%}", "color": MAGENTA, "visual": {"type": "moon"},
         "sub": "of my playtime started between midnight and 5 AM." if night >= 0.05
                else "of my gaming happened after midnight. Well rested!"},
        {"id": "persona", "title": "Gamer type", "kicker": "My gamer type", "bg_game": top,
         "big": s["persona"][0].upper(), "sub": s["persona"][1], "color": PINK,
         "visual": {"type": "fan", "games": top3}},
    ]
    if story:
        slides.append({"id": "story", "title": "My story", "kicker": f"My {year}, in a story",
                       "bg_game": top, "sub": story, "color": PURPLE})
    return slides
