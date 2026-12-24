"""Creates demo.db with a believable year of fake sessions, so you can try the
dashboard before the tracker has collected real data.

    python demo_data.py
"""
import os
import random
from datetime import datetime, timedelta

from tracker import open_db

GAMES = {  # name: (how often it's picked, typical session hours)
    "Wuthering Waves": (30, 1.5),
    "Silver Palace": (12, 2.0),
    "Cyberpunk 2077": (10, 2.5),
    "Elden Ring": (9, 2.2),
    "Counter-Strike 2": (14, 1.0),
    "Fortnite": (6, 1.2),
    "Rocket League": (5, 0.7),
    "Hades II": (4, 1.3),
}


def main(year=None, path=None):
    year = year or datetime.now().year
    from paths import data
    path = path or data("demo.db")
    if os.path.exists(path):
        os.remove(path)
    db = open_db(path)
    random.seed(year)
    names, weights = zip(*[(n, w) for n, (w, _) in GAMES.items()])

    day = datetime(year, 1, 1)
    end = min(datetime(year, 12, 31), datetime.now())
    rows = []
    while day <= end:
        busy = day.month in (5, 6, 12)  # holidays = more gaming
        if random.random() < (0.85 if busy else 0.6):
            for _ in range(random.choice([1, 1, 2, 3])):
                game = random.choices(names, weights)[0]
                hours = max(0.1, random.gauss(GAMES[game][1], 0.6))
                start = day + timedelta(hours=random.choice([10, 14, 18, 20, 21, 22, 23, 0, 1]),
                                        minutes=random.randint(0, 59))
                active = hours * 3600
                finish = start + timedelta(seconds=active * random.uniform(1.0, 1.15))
                rows.append((game, start.isoformat(timespec="seconds"),
                             finish.isoformat(timespec="seconds"), round(active, 1)))
        day += timedelta(days=1)

    db.executemany("INSERT INTO sessions (game, start, end, active_seconds) VALUES (?, ?, ?, ?)", rows)
    db.commit()
    db.close()
    print(f"Wrote {len(rows)} demo sessions to {path}")


if __name__ == "__main__":
    main()
