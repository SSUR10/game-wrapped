"""Quick checks that run on GitHub before every build (and locally with
`python tests/smoke_test.py`). Uses a temporary data folder, so your real data
is never touched."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["GAME_WRAPPED_DATA"] = tempfile.mkdtemp(prefix="gw_test_")
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import cards  # noqa: E402
import demo_data  # noqa: E402
import wrapped  # noqa: E402
from stats import load_sessions, summarize  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402


def main():
    demo_data.main()
    df = load_sessions(os.path.join(os.environ["GAME_WRAPPED_DATA"], "demo.db"))
    year = int(df["year"].max())
    s = summarize(df[df["year"] == year])
    slides = wrapped.build_slides(s, year)
    for sl in slides:
        for fmt in ("story", "post"):
            img = cards.render(sl, fmt, {"player": "Tester", "year": year})
            assert img.size == cards.FORMATS[fmt], (sl["id"], fmt, img.size)
    print(f"ok: {len(slides) * 2} share cards rendered")

    import video
    mp4 = video.make_video([wrapped.intro_slide(s, str(year))] + slides[:2], {"player": "T", "year": year},
                           seconds_per_slide=0.5, fps=10)
    assert mp4[4:8] == b"ftyp" and len(mp4) > 10000, len(mp4)
    print(f"ok: video export ({len(mp4) // 1024} KB)")

    import habits
    from datetime import datetime
    last_day = df["start"].max()
    st = habits.daily_status(df, s["top_game"], 4, last_day.to_pydatetime())
    assert st["streak"] >= 1 and st["best"] >= st["streak"], st
    print(f"ok: daily streaks (streak {st['streak']}, best {st['best']})")

    import overlay
    import json as _json
    import urllib.request
    server = overlay.start({"sessions": {"Test Game": {"active": 1800, "start": 0}}}, 8599)
    body = _json.loads(urllib.request.urlopen("http://127.0.0.1:8599/overlay.json", timeout=5).read())
    assert body["game"] == "Test Game" and body["session_minutes"] == 30, body
    assert b"Orbitron" in urllib.request.urlopen("http://127.0.0.1:8599/overlay", timeout=5).read()
    assert urllib.request.urlopen("http://127.0.0.1:8599/art?game=Test%20Game", timeout=5).read()[:2] == b"\xff\xd8"
    server.shutdown()
    print("ok: stream overlay")

    at = AppTest.from_file(os.path.join(ROOT, "dashboard.py"), default_timeout=180).run()
    assert not at.exception, [e.value for e in at.exception]
    size = [r for r in at.radio if r.label == "Card size"][0]
    size.set_value(size.options[1]).run()
    assert not at.exception, [e.value for e in at.exception]
    for choice in ("Month", "Week"):
        per = [r for r in at.radio if r.label == "Period"][0]
        per.set_value(choice).run()
        assert not at.exception, (choice, [e.value for e in at.exception])
    print("ok: dashboard runs without errors")


if __name__ == "__main__":
    main()
