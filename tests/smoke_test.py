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

    at = AppTest.from_file(os.path.join(ROOT, "dashboard.py"), default_timeout=180).run()
    assert not at.exception, [e.value for e in at.exception]
    size = [r for r in at.radio if r.label == "Card size"][0]
    size.set_value(size.options[1]).run()
    assert not at.exception, [e.value for e in at.exception]
    print("ok: dashboard runs without errors")


if __name__ == "__main__":
    main()
