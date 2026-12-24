"""
Game Wrapped - dashboard.

    python -m streamlit run dashboard.py
"""
import calendar
import html
import json
import os
from datetime import date, datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import art
import cards
from stats import fmt_hours, load_sessions, summarize, with_steam_rows
from wrapped import build_period_slides, build_slides, intro_slide

import steam_import
from config import load_config, save_config
from habits import daily_status, week_start
from paths import REPO_URL, VERSION, data

DATABASES = {"My playtime": "playtime.db", "Demo data": "demo.db"}

st.set_page_config(page_title="Game Wrapped", page_icon="🎮", layout="wide")


# ==========================================================================
# Theme
# ==========================================================================
@st.cache_resource
def fonts_css():
    return (
        "@font-face{font-family:'Orbitron';font-weight:400 900;"
        f"src:url(data:font/ttf;base64,{art.font_b64('Orbitron.ttf')}) format('truetype');}}"
        "@font-face{font-family:'Rajdhani';font-weight:700;"
        f"src:url(data:font/ttf;base64,{art.font_b64('Rajdhani-Bold.ttf')}) format('truetype');}}"
        "@font-face{font-family:'Rajdhani';font-weight:600;"
        f"src:url(data:font/ttf;base64,{art.font_b64('Rajdhani-SemiBold.ttf')}) format('truetype');}}"
        "@font-face{font-family:'Rajdhani';font-weight:500;"
        f"src:url(data:font/ttf;base64,{art.font_b64('Rajdhani-Medium.ttf')}) format('truetype');}}"
    )


@st.cache_resource
def logo_uri(height=110):
    return art.to_data_uri(art.make_logo(height), "PNG")


CSS = """
:root{--bg:#08040f;--panel:rgba(22,10,42,.72);--line:rgba(168,85,247,.35);--purple:#a855f7;
--magenta:#d946ef;--cyan:#22d3ee;--pink:#f472b6;--text:#efe7ff;--muted:#c4b5fd;}
html,body,[class*="css"],.stApp,.stMarkdown,p,li,label,span,div{font-family:'Rajdhani',sans-serif;}
.stApp{background:radial-gradient(1200px 600px at 15% -10%,rgba(168,85,247,.25),transparent 60%),
radial-gradient(900px 500px at 100% 0%,rgba(217,70,239,.16),transparent 60%),var(--bg);}
[data-testid="stHeader"]{background:transparent;}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#12071f,#08040f);border-right:1px solid var(--line);}
h1,h2,h3{font-family:'Orbitron',sans-serif!important;font-weight:800!important;letter-spacing:.02em;color:#fff!important;}
h3{font-size:1.15rem!important;text-transform:uppercase;letter-spacing:.12em;color:var(--muted)!important;margin-top:.6rem!important;}
.stTabs [data-baseweb="tab-list"]{gap:6px;border-bottom:1px solid var(--line);}
.stTabs [data-baseweb="tab"]{font-family:'Orbitron',sans-serif;font-weight:700;font-size:.85rem;letter-spacing:.08em;
padding:10px 18px;border-radius:12px 12px 0 0;color:var(--muted);}
.stTabs [aria-selected="true"]{color:#fff;background:linear-gradient(180deg,rgba(168,85,247,.35),rgba(168,85,247,.05));}
.stButton button,.stDownloadButton button{font-family:'Orbitron',sans-serif;font-weight:700;letter-spacing:.06em;
border-radius:12px;border:1px solid var(--line);background:rgba(168,85,247,.12);color:#fff;}
.stButton button:hover,.stDownloadButton button:hover{border-color:var(--magenta);box-shadow:0 0 18px rgba(217,70,239,.45);color:#fff;}
.stDownloadButton button[kind="primary"],.stButton button[kind="primary"]{background:linear-gradient(90deg,#7c3aed,#d946ef);border:none;}

.top{display:flex;align-items:center;gap:22px;margin:-10px 0 18px;}
.top img{height:64px;filter:drop-shadow(0 0 14px rgba(168,85,247,.6));}
.top .t1{font-family:'Orbitron';font-weight:900;font-size:2rem;color:#fff;line-height:1.05;text-shadow:0 0 22px rgba(168,85,247,.7);}
.top .t2{color:var(--muted);font-size:1.15rem;font-weight:600;letter-spacing:.05em;}

.hero{position:relative;border-radius:22px;overflow:hidden;min-height:260px;border:1px solid var(--line);
background-size:cover;background-position:center 30%;box-shadow:0 0 40px rgba(168,85,247,.25);}
.hero:before{content:"";position:absolute;inset:0;background:linear-gradient(90deg,rgba(8,4,15,.95) 0%,rgba(8,4,15,.7) 45%,rgba(8,4,15,.15) 100%);}
.hero .in{position:relative;padding:36px 40px;display:flex;gap:28px;align-items:center;}
.hero .cov{width:130px;border-radius:14px;border:2px solid var(--magenta);box-shadow:0 0 26px rgba(217,70,239,.6);}
.hero .k{color:var(--muted);letter-spacing:.25em;font-weight:700;font-size:.95rem;}
.hero .n{font-family:'Orbitron';font-weight:900;font-size:2.4rem;color:#fff;line-height:1.1;margin:6px 0;text-shadow:0 0 24px rgba(217,70,239,.7);}
.hero .s{color:#eadcff;font-size:1.25rem;font-weight:600;}

.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin:18px 0 6px;}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:18px 18px 14px;position:relative;overflow:hidden;}
.kpi:after{content:"";position:absolute;left:0;right:0;top:0;height:3px;background:linear-gradient(90deg,var(--purple),var(--magenta),var(--cyan));}
.kpi .v{font-family:'Orbitron';font-weight:900;font-size:1.9rem;color:#fff;text-shadow:0 0 16px rgba(168,85,247,.8);}
.kpi .v small{font-size:1rem;color:var(--muted);margin-left:4px;}
.kpi .l{color:var(--muted);font-weight:700;letter-spacing:.14em;font-size:.85rem;text-transform:uppercase;}
.kpi .x{color:#a78bfa;font-size:.95rem;font-weight:600;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}

.posters{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:16px;}
.poster{position:relative;border-radius:16px;overflow:hidden;background:var(--panel);border:1px solid var(--line);transition:.2s;}
.poster:hover{transform:translateY(-4px);border-color:var(--magenta);box-shadow:0 0 24px rgba(217,70,239,.45);}
.poster img{width:100%;aspect-ratio:2/3;object-fit:cover;display:block;}
.poster .rk{position:absolute;top:8px;left:8px;font-family:'Orbitron';font-weight:900;font-size:.95rem;color:#fff;
background:rgba(8,4,15,.75);border:1px solid var(--magenta);border-radius:10px;padding:3px 9px;box-shadow:0 0 12px rgba(217,70,239,.6);}
.poster .pi{padding:10px 12px 12px;}
.poster .pn{color:#fff;font-weight:700;font-size:1.08rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.poster .pm{color:var(--muted);font-weight:600;font-size:.95rem;}
.bar{height:5px;border-radius:5px;background:rgba(168,85,247,.18);margin-top:7px;overflow:hidden;}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--purple),var(--magenta));box-shadow:0 0 10px var(--magenta);}

.gbars{display:flex;flex-direction:column;gap:10px;}
.grow{display:grid;grid-template-columns:150px 1fr 90px;gap:14px;align-items:center;}
.grow img{width:150px;height:70px;object-fit:cover;border-radius:10px;border:1px solid var(--line);}
.grow .nm{color:#fff;font-weight:700;font-size:1.1rem;margin-bottom:6px;}
.grow .tr{height:16px;border-radius:9px;background:rgba(168,85,247,.14);overflow:hidden;}
.grow .fl{height:100%;border-radius:9px;background:linear-gradient(90deg,#7c3aed,#d946ef);box-shadow:0 0 14px rgba(217,70,239,.6);}
.grow .vl{font-family:'Orbitron';font-weight:800;color:#fff;text-align:right;font-size:1rem;}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:18px 20px;}
.daily{display:grid;grid-template-columns:120px 1fr 300px;gap:22px;align-items:center;margin-bottom:16px}
.daily img{width:120px;border-radius:12px;border:2px solid var(--magenta);box-shadow:0 0 18px rgba(217,70,239,.5)}
.dname{font-family:'Orbitron';font-weight:900;font-size:1.5rem;color:#fff}
.dstate{font-weight:700;font-size:1.2rem;margin:4px 0 12px}
.dnums{display:flex;gap:26px}.dnums b{display:block;font-family:'Orbitron';font-size:1.6rem;color:#fff;text-shadow:0 0 14px #d946ef}
.dnums span{color:var(--muted);font-weight:700;letter-spacing:.12em;font-size:.8rem;text-transform:uppercase}
.calh{font-family:'Orbitron';font-weight:800;color:var(--muted);margin-bottom:6px;letter-spacing:.1em}
.calg{display:grid;grid-template-columns:repeat(7,1fr);gap:5px}
.calg u{text-decoration:none;text-align:center;color:#a78bfa;font-weight:700;font-size:.8rem}
.calg i{font-style:normal;text-align:center;font-size:.8rem;font-weight:700;padding:5px 0;border-radius:7px;
background:rgba(168,85,247,.08);color:#7c6a9a}
.calg i.pad{background:none}.calg i.on{background:linear-gradient(135deg,#7c3aed,#d946ef);color:#fff;box-shadow:0 0 10px rgba(217,70,239,.6)}
.calg i.miss{background:rgba(244,114,182,.08);color:#6b4f7a}.calg i.today{outline:2px dashed #22d3ee;color:#fff}
.tip{background:rgba(34,211,238,.08);border:1px solid rgba(34,211,238,.35);border-radius:14px;padding:14px 18px;color:#dff9ff;font-size:1.05rem;}
.tip b{color:#fff;}
"""

st.markdown(f"<style>{fonts_css()}{CSS}</style>", unsafe_allow_html=True)


def neon_theme():
    return {"config": {
        "background": "transparent", "view": {"stroke": None}, "font": "Rajdhani",
        "axis": {"labelColor": "#c4b5fd", "titleColor": "#a78bfa", "gridColor": "rgba(168,85,247,0.14)",
                 "domainColor": "rgba(168,85,247,0.35)", "tickColor": "transparent",
                 "labelFontSize": 13, "labelFontWeight": 600, "titleFontSize": 13},
        "legend": {"labelColor": "#e9d5ff", "titleColor": "#a78bfa", "labelFontSize": 13,
                   "labelFontWeight": 600},
        "range": {"category": ["#d946ef", "#a855f7", "#22d3ee", "#f472b6", "#818cf8", "#34d399", "#6b7280"]},
    }}


try:
    alt.theme.register("neon", enable=True)(neon_theme)
except AttributeError:  # Altair < 5.5
    alt.themes.register("neon", neon_theme)
    alt.themes.enable("neon")


def chart(c):
    st.altair_chart(c, width="stretch", theme=None)


def esc(x):
    return html.escape(str(x))


def md(h):
    st.markdown(h, unsafe_allow_html=True)


def poster_grid(items):
    """items: list of (game, line1, line2, badge, bar_pct or None)."""
    out = []
    for g, l1, l2, badge, pct in items:
        bar = f'<div class="bar"><i style="width:{pct:.1f}%"></i></div>' if pct is not None else ""
        out.append(f'<div class="poster"><img src="{uri(g, "cover", 300, NONCE)}"><div class="rk">{esc(badge)}</div>'
                   f'<div class="pi"><div class="pn" title="{esc(g)}">{esc(g)}</div>'
                   f'<div class="pm">{esc(l1)}</div><div class="pm" style="opacity:.8">{esc(l2)}</div>{bar}</div></div>')
    md('<div class="posters">' + "".join(out) + "</div>")


def render_lifetime(lib):
    played = lib[lib["hours"] > 0].sort_values("hours", ascending=False)
    if played.empty:
        return
    st.subheader("All-time on Steam")
    total = played["hours"].sum()
    md('<div class="kpis" style="grid-template-columns:repeat(3,1fr)">'
       f'<div class="kpi"><div class="l">Lifetime hours</div><div class="v">{total:,.0f}<small>h</small></div>'
       f'<div class="x">{total / 24:,.0f} full days</div></div>'
       f'<div class="kpi"><div class="l">Games played</div><div class="v">{len(played)}</div>'
       f'<div class="x">of {len(lib)} in your library</div></div>'
       f'<div class="kpi"><div class="l">Most played ever</div><div class="v" style="font-size:1.3rem">'
       f'{esc(played.iloc[0]["name"])}</div><div class="x">{fmt_hours(played.iloc[0]["hours"])}</div></div></div>')
    poster_grid([(r["name"], fmt_hours(r["hours"]),
                  f"last played {r['last_played']:%b %Y}" if pd.notna(r["last_played"]) else "",
                  f"#{i}", r["hours"] / played["hours"].iloc[0] * 100)
                 for i, (_, r) in enumerate(played.head(12).iterrows(), 1)])
    st.caption("From Steam's own records. These totals have no dates, so they aren't part of a year's Wrapped.")


# ==========================================================================
# Data
# ==========================================================================
cfg = load_config()


@st.cache_resource(show_spinner=False)
def fetch_art(names, nonce):
    art.prefetch(list(names))
    return True


@st.cache_data(show_spinner=False)
def uri(name, kind, width, nonce=0):
    return art.art_uri(name, kind, width)


@st.cache_resource(show_spinner=False)
def auto_steam_import(day):
    """Refreshes the Steam history once a day."""
    if not cfg.get("steam_import", True):
        return None
    try:
        return steam_import.import_steam(cfg)
    except Exception as e:  # never block the dashboard over this
        return 0, f"Steam import didn't work: {e}"


if "art_nonce" not in st.session_state:
    st.session_state["art_nonce"] = 0
with st.spinner("Checking your Steam history…"):
    auto_steam_import(date.today().isoformat())

available = {label: data(f) for label, f in DATABASES.items() if os.path.exists(data(f))}
lib = steam_import.load_library(data("playtime.db")) if os.path.exists(data("playtime.db")) else pd.DataFrame()

if not available:
    md(f'<div class="top"><img src="{logo_uri()}"></div>')
    st.info("No play sessions yet. Leave Game Wrapped running in the tray, play a game for a "
            "minute or more, then come back here.")
    if st.button("Try it with demo data"):
        import demo_data
        demo_data.main()
        st.rerun()
    st.stop()

with st.sidebar:
    source = st.radio("Data", list(available))
    df_all = load_sessions(available[source])
    if not df_all.empty:
        years = sorted(df_all["year"].unique(), reverse=True)
        year = st.selectbox("Year", years)
    player = st.text_input("Your name (shown on Wrapped cards)", value=cfg.get("player_name", ""))
    if player != cfg.get("player_name", ""):
        save_config({"player_name": player})
    st.caption(f"{len(df_all):,} sessions recorded in total")
    st.divider()
    refresh = st.button("🖼️ Refresh game art", width="stretch")
    st.caption("Missing or wrong picture? Put your own image in **assets/game_art** inside your "
               "data folder, named after the game, e.g. `Silver Palace.jpg`.")
    st.caption(f"Game Wrapped v{VERSION} · [GitHub]({REPO_URL})")

if refresh:
    art.forget_missing()
    st.session_state["art_nonce"] += 1
    st.cache_data.clear()
NONCE = st.session_state["art_nonce"]
if source != "My playtime":
    lib = pd.DataFrame()  # demo data: don't mix in your real Steam history

if df_all.empty:
    md(f'<div class="top"><img src="{logo_uri()}"><div><div class="t1">Welcome to Game Wrapped</div>'
       '<div class="t2">Play a game for a minute or more and your stats start here.</div></div></div>')
    if len(lib):
        with st.spinner("Fetching game art…"):
            fetch_art(tuple(lib.sort_values("hours", ascending=False)["name"].head(12)), NONCE)
        render_lifetime(lib)
    st.stop()

# Steam history: dated play from daily snapshots, plus undated hours credited to this year
if source == "My playtime":
    df_all = with_steam_rows(df_all, steam_import.dated_extras(data("playtime.db"), df_all))
marked = (cfg.get("steam_started_in") or {}).get(str(year), [])
credit = steam_import.credited_hours(lib, int(year), df_all, marked) if len(lib) else pd.DataFrame()
undated = credit.set_index("game")["hours"] if len(credit) else None
df = df_all[df_all["year"] == year]
s = summarize(df, undated)
games_needed = list(dict.fromkeys(list(s["by_game"].head(12).index) +
                                  [s["first_game"], s["longest_session_game"]]))
if len(lib):
    games_needed += list(lib.sort_values("hours", ascending=False)["name"].head(12))
with st.spinner("Fetching game art…"):
    fetch_art(tuple(dict.fromkeys(games_needed)), NONCE)


# ==========================================================================
# Header
# ==========================================================================
who = f"{player.strip()}'s " if player.strip() else "Your "
steam_note = (f' <span style="color:#22d3ee">(incl. {fmt_hours(s["undated_hours"])} from Steam history)</span>'
              if s.get("undated_hours") else "")
md(f'<div class="top"><img src="{logo_uri()}"><div><div class="t1">{esc(who)}{year} in games</div>'
   f'<div class="t2">{fmt_hours(s["total_hours"])} played{steam_note} · {s["games_played"]} games · '
   f'{s["sessions"]:,} sessions</div></div></div>')

tab_stats, tab_wrapped, tab_share, tab_daily, tab_library, tab_settings, tab_sessions = st.tabs(
    ["📊  STATS", "🎁  WRAPPED", "📤  SHARE", "🔥  DAILIES", "📚  LIBRARY", "⚙  SETTINGS", "🗂  SESSIONS"])

# ==========================================================================
# Stats
# ==========================================================================
with tab_stats:
    goal = float(cfg.get("weekly_goal_hours") or 0)
    if goal > 0 and source == "My playtime":
        wk = df_all[df_all["start"] >= pd.Timestamp(week_start())]["hours"].sum()
        pct = min(100, wk / goal * 100)
        color = "linear-gradient(90deg,#7c3aed,#d946ef)" if wk <= goal else "linear-gradient(90deg,#f97316,#ef4444)"
        md(f'<div class="panel" style="margin-bottom:16px"><div style="display:flex;justify-content:space-between;'
           f'font-weight:700;font-size:1.1rem"><span>THIS WEEK</span><span>{fmt_hours(wk)} of your '
           f'{fmt_hours(goal)} goal</span></div><div class="bar" style="height:12px"><i style="width:{pct:.0f}%;'
           f'background:{color}"></i></div></div>')
    top = s["top_game"]
    md(f'<div class="hero" style="background-image:url({uri(top, "hero", 1600, NONCE)})"><div class="in">'
       f'<img class="cov" src="{uri(top, "cover", 300, NONCE)}"><div>'
       f'<div class="k">MOST PLAYED IN {year}</div><div class="n">{esc(top)}</div>'
       f'<div class="s">{fmt_hours(s["top_game_hours"])} · {s["top_game_sessions"]} sessions · '
       f'{s["top_game_share"]:.0%} of your year</div></div></div></div>')

    def kpi(label, value, unit="", extra=""):
        return (f'<div class="kpi"><div class="l">{label}</div><div class="v">{value}<small>{unit}</small></div>'
                f'<div class="x">{esc(extra)}</div></div>')

    md('<div class="kpis">'
       + kpi("Time played", f"{s['total_hours']:,.0f}", "h",
             f"{fmt_hours(s['undated_hours'])} from Steam history" if s.get("undated_hours")
             else f"{s['total_days']:.1f} days of play")
       + kpi("Sessions", f"{s['sessions']:,}", "", f"avg {fmt_hours(s['avg_session_hours'])}")
       + kpi("Games", s["games_played"], "", f"on {s['days_played']} days")
       + kpi("Longest session", f"{s['longest_session_hours']:.1f}", "h", s["longest_session_game"])
       + kpi("Longest streak", s["streak_days"], "days",
             f"{s['streak_start']:%d %b} – {s['streak_end']:%d %b}" if s["streak_start"] else "")
       + "</div>")

    st.subheader("Your top games")
    total = s["total_hours"]
    tracked_n = df[df["kind"] == "tracked"].groupby("game").size()
    from_steam = set(undated.index) if undated is not None else set()
    items = []
    for i, (g, h) in enumerate(s["by_game"].head(12).items(), 1):
        n = int(tracked_n.get(g, 0))
        line2 = (f"{n} sessions" if n else "") + (" + Steam history" if g in from_steam else "")
        items.append((g, fmt_hours(h), line2.strip(" +") if not n else line2, f"#{i}", h / total * 100))
    poster_grid(items)
    if s.get("undated_hours"):
        st.caption(f"{fmt_hours(s['undated_hours'])} comes from your Steam history for games released in {year} "
                   "or that you marked as started this year (Library tab). Steam doesn't record dates, so those "
                   "hours count in your totals but not in the monthly, weekday or calendar charts.")

    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("Playtime by game")
        peak = s["by_game"].iloc[0]
        rows = [f'<div class="grow"><img src="{uri(g, "header", 300, NONCE)}"><div>'
                f'<div class="nm">{esc(g)}</div><div class="tr"><div class="fl" style="width:{h / peak * 100:.1f}%">'
                f'</div></div></div><div class="vl">{fmt_hours(h)}</div></div>'
                for g, h in s["by_game"].head(8).items()]
        md('<div class="panel"><div class="gbars">' + "".join(rows) + "</div></div>")
    with right:
        st.subheader("Monthly playtime")
        months = pd.DataFrame({"Month": list(calendar.month_abbr)[1:], "Hours": s["by_month"].values})
        peak_m = months["Hours"].max()
        months["Top"] = months["Hours"] == peak_m
        chart(alt.Chart(months).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6).encode(
            x=alt.X("Month:N", sort=list(calendar.month_abbr)[1:], title=None),
            y=alt.Y("Hours:Q", title="Hours"),
            color=alt.condition("datum.Top", alt.value("#d946ef"), alt.value("#7c3aed")),
            tooltip=["Month", alt.Tooltip("Hours", format=".1f")]).properties(height=300))
        st.subheader("When you play")
        hours = df.groupby("hour")["hours"].sum().reindex(range(24), fill_value=0).reset_index()
        hours.columns = ["Hour", "Hours"]
        hours["Label"] = hours["Hour"].apply(lambda h: f"{h % 12 or 12}{'am' if h < 12 else 'pm'}")
        chart(alt.Chart(hours).mark_area(
            line={"color": "#22d3ee", "strokeWidth": 2.5}, interpolate="monotone",
            color=alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                               stops=[alt.GradientStop(color="rgba(34,211,238,0)", offset=0),
                                      alt.GradientStop(color="rgba(34,211,238,0.45)", offset=1)])).encode(
            x=alt.X("Hour:Q", title="Session start time", scale=alt.Scale(domain=[0, 23]),
                    axis=alt.Axis(values=[0, 3, 6, 9, 12, 15, 18, 21],
                                  labelExpr="datum.value == 0 ? '12am' : datum.value < 12 ? datum.value + 'am' : "
                                            "datum.value == 12 ? '12pm' : (datum.value - 12) + 'pm'")),
            y=alt.Y("Hours:Q", title="Hours"),
            tooltip=["Label", alt.Tooltip("Hours", format=".1f")]).properties(height=200))

    st.subheader("Activity calendar")
    daily = df.groupby("date")["hours"].sum()
    days = pd.date_range(f"{year}-01-01", f"{year}-12-31")
    cal = pd.DataFrame({"Date": days, "Hours": [daily.get(d.date(), 0.0) for d in days]})
    cal["Week"] = ((cal["Date"].dt.dayofyear - 1 + pd.Timestamp(f"{year}-01-01").dayofweek) // 7)
    cal["Day"] = cal["Date"].dt.day_name().str[:3]
    cal["Month"] = cal["Date"].dt.strftime("%b")
    chart(alt.Chart(cal).mark_rect(cornerRadius=3, stroke="#08040f", strokeWidth=2).encode(
        x=alt.X("Week:O", title=None, axis=alt.Axis(labels=False, ticks=False, domain=False)),
        y=alt.Y("Day:N", sort=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], title=None,
                axis=alt.Axis(domain=False)),
        color=alt.Color("Hours:Q", title="Hours", scale=alt.Scale(
            domain=[0, max(0.1, float(cal["Hours"].quantile(0.97)))],
            range=["#1a0d2e", "#6d28d9", "#d946ef", "#f5d0fe"], clamp=True)),
        tooltip=[alt.Tooltip("Date:T", format="%a %d %b"), alt.Tooltip("Hours", format=".1f")],
    ).properties(height=190))

    left, right = st.columns(2)
    with left:
        st.subheader("By day of week")
        wd = pd.DataFrame({"Day": list(calendar.day_abbr), "Hours": s["by_weekday"].values})
        chart(alt.Chart(wd).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color="#22d3ee").encode(
            x=alt.X("Day:N", sort=list(calendar.day_abbr), title=None), y=alt.Y("Hours:Q"),
            tooltip=["Day", alt.Tooltip("Hours", format=".1f")]).properties(height=280))
    with right:
        st.subheader("Monthly mix by game")
        names = list(s["by_game"].head(6).index)
        mix = df.assign(Game=df["game"].where(df["game"].isin(names), "Other"),
                        Month=df["month"].apply(lambda m: calendar.month_abbr[m]))
        mix = mix.groupby(["Month", "Game"], as_index=False)["hours"].sum()
        chart(alt.Chart(mix).mark_bar().encode(
            x=alt.X("Month:N", sort=list(calendar.month_abbr)[1:], title=None),
            y=alt.Y("hours:Q", title="Hours"),
            color=alt.Color("Game:N", sort=names + ["Other"], legend=alt.Legend(orient="bottom", columns=3)),
            tooltip=["Month", "Game", alt.Tooltip("hours", format=".1f")]).properties(height=280))


# ==========================================================================
# Wrapped (animated, story-style)
# ==========================================================================
def css_rgb(c):
    return f"rgb({c[0]},{c[1]},{c[2]})"


def web_slides(slides):
    out = []
    for sl in slides:
        w = {k: sl.get(k) for k in ("id", "kicker", "big", "sub")}
        w["color"] = css_rgb(sl.get("color", art.PURPLE))
        bg_game = sl.get("bg_game") or sl.get("game")
        w["bg"] = uri(bg_game, "cover", 240, NONCE) if bg_game else None
        if sl.get("game") and not sl.get("list"):
            w["cover"] = uri(sl["game"], "cover", 420, NONCE)
        if sl.get("list"):
            w["list"] = [{"name": n, "value": v, "img": uri(n, "header", 300, NONCE)} for n, v in sl["list"]]
        if sl.get("stats"):
            w["stats"] = [{"label": a, "value": b} for a, b in sl["stats"]]
        v = sl.get("visual")
        if v:
            v = dict(v)
            if v["type"] == "fan":
                v["imgs"] = [uri(g, "cover", 300, NONCE) for g in v["games"]]
            w["visual"] = v
        out.append(w)
    # Web flow: intro first, the summary card as the finale
    return out[1:] + out[:1]


WRAPPED_HTML = r"""<!doctype html><html><head><meta charset="utf-8"><style>
__FONTS__
*{box-sizing:border-box;margin:0;padding:0}
body{background:transparent;font-family:'Rajdhani',sans-serif;color:#fff;overflow:hidden;user-select:none}
.wrap{display:flex;align-items:center;justify-content:center;gap:26px;height:820px}
.phone{position:relative;width:430px;height:780px;border-radius:30px;overflow:hidden;background:#08040f;
border:2px solid rgba(168,85,247,.55);box-shadow:0 0 60px rgba(168,85,247,.45),0 0 0 8px rgba(20,8,40,.8)}
.nav{width:54px;height:54px;border-radius:50%;border:1px solid rgba(168,85,247,.6);background:rgba(168,85,247,.12);
color:#fff;font-size:22px;cursor:pointer;transition:.2s}
.nav:hover{box-shadow:0 0 20px rgba(217,70,239,.7);border-color:#d946ef}
.progress{position:absolute;top:14px;left:14px;right:14px;display:flex;gap:5px;z-index:20}
.progress div{flex:1;height:4px;border-radius:3px;background:rgba(255,255,255,.22);overflow:hidden}
.progress i{display:block;height:100%;width:0;background:#fff;box-shadow:0 0 8px #d946ef}
.slide{position:absolute;inset:0;opacity:0;transform:scale(1.04);transition:opacity .6s,transform .8s;pointer-events:none}
.slide.on{opacity:1;transform:none}
.bg{position:absolute;inset:-40px;background-size:cover;background-position:center;filter:blur(26px) brightness(.42) saturate(1.4);
animation:drift 16s ease-in-out infinite alternate}
.noart{position:absolute;inset:0;background:radial-gradient(500px 420px at 50% 30%,rgba(124,58,237,.55),transparent 70%),#08040f}
@keyframes drift{from{transform:scale(1.1) translate(-10px,-6px)}to{transform:scale(1.25) translate(12px,10px)}}
.vig{position:absolute;inset:0;background:radial-gradient(ellipse at center,transparent 40%,rgba(0,0,0,.65) 100%)}
.grid{position:absolute;left:-50%;right:-50%;bottom:-8%;height:34%;transform:perspective(260px) rotateX(62deg);
background-image:linear-gradient(rgba(217,70,239,.55) 2px,transparent 2px),linear-gradient(90deg,rgba(217,70,239,.55) 2px,transparent 2px);
background-size:46px 46px;animation:run 1.6s linear infinite;mask-image:linear-gradient(to bottom,transparent,#000 35%);
-webkit-mask-image:linear-gradient(to bottom,transparent,#000 35%)}
.horizon{position:absolute;left:0;right:0;bottom:25%;height:2px;background:#f472b6;box-shadow:0 0 18px 4px rgba(244,114,182,.7)}
@keyframes run{from{background-position:0 0}to{background-position:0 46px}}
.scan{position:absolute;inset:0;background:repeating-linear-gradient(transparent 0 3px,rgba(0,0,0,.12) 3px 4px);pointer-events:none}
.content{position:absolute;inset:60px 26px 70px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:14px}
.kicker{font-weight:700;letter-spacing:.3em;font-size:15px;color:#d8b4fe;text-transform:uppercase}
.big{font-family:'Orbitron';font-weight:900;font-size:52px;line-height:1.02;text-shadow:0 0 22px var(--c),0 0 44px var(--c);word-break:break-word}
.big.long{font-size:34px}.big.xl{font-size:26px}
.sub{font-weight:600;font-size:19px;line-height:1.35;color:#ece2ff;max-width:360px}
.cover{width:210px;border-radius:14px;border:2px solid var(--c);box-shadow:0 0 30px var(--c);animation:float 5s ease-in-out infinite}
.cover.small{width:150px}
@keyframes float{50%{transform:translateY(-8px)}}
.on .kicker,.on .big,.on .sub,.on .cover,.on .visual,.on .list,.on .stats{animation:rise .7s both}
.on .cover{animation:rise .7s .1s both,float 5s 1s ease-in-out infinite}
.on .visual{animation-delay:.15s}.on .big{animation-delay:.25s}.on .sub{animation-delay:.4s}.on .list,.on .stats{animation-delay:.45s}
@keyframes rise{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}
.list{width:100%;display:flex;flex-direction:column;gap:10px}
.row{display:flex;align-items:center;gap:12px;text-align:left;opacity:0}
.on .row{animation:slidein .5s both}
@keyframes slidein{from{opacity:0;transform:translateX(-30px)}to{opacity:1;transform:none}}
.row .n{font-family:'Orbitron';font-weight:900;font-size:24px;width:26px;text-shadow:0 0 12px #d946ef}
.row img{width:128px;height:60px;object-fit:cover;border-radius:9px;border:1px solid rgba(217,70,239,.7);box-shadow:0 0 12px rgba(217,70,239,.45)}
.row .t{font-weight:700;font-size:18px;line-height:1.1}.row .t small{display:block;color:#c4b5fd;font-weight:600;font-size:15px}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:10px;width:100%}
.stat{background:rgba(20,8,40,.75);border:1px solid rgba(168,85,247,.6);border-radius:14px;padding:10px 6px}
.stat b{display:block;font-family:'Orbitron';font-weight:900;font-size:21px;text-shadow:0 0 12px #d946ef}
.stat span{color:#d8b4fe;font-weight:700;font-size:12px;letter-spacing:.14em;text-transform:uppercase}
.fan{position:relative;width:300px;height:220px}
.fan img{position:absolute;top:10px;width:128px;border-radius:12px;border:2px solid #a855f7;box-shadow:0 0 22px rgba(168,85,247,.7)}
.fan img:nth-child(1){left:86px;z-index:3;border-color:#d946ef;top:0}
.fan img:nth-child(2){left:10px;transform:rotate(-12deg)}.fan img:nth-child(3){right:10px;transform:rotate(12deg)}
.bars{display:flex;align-items:flex-end;gap:6px;height:170px;width:320px}
.bars div{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;height:100%;gap:6px}
.bars i{display:block;width:100%;border-radius:6px 6px 3px 3px;background:#7c3aed;transform-origin:bottom;opacity:.8}
.bars i.top{background:#d946ef;box-shadow:0 0 18px #d946ef;opacity:1}
.on .bars i{animation:grow .9s cubic-bezier(.2,.9,.3,1.2) both}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
.bars span{font-weight:700;font-size:12px;color:#c4b5fd}
.moon{width:150px;height:150px;border-radius:50%;box-shadow:inset 34px -14px 0 0 #f5d0fe;transform:rotate(-20deg);
filter:drop-shadow(0 0 24px rgba(245,208,254,.8));margin:10px}
.dots{display:grid;grid-template-columns:repeat(10,22px);gap:8px;justify-content:center}
.dots i{width:22px;height:22px;border-radius:6px;background:#22d3ee;box-shadow:0 0 12px #22d3ee;opacity:0}
.on .dots i{animation:pop .35s both}
@keyframes pop{from{opacity:0;transform:scale(.2)}to{opacity:1;transform:none}}
.intro .logo{width:300px;filter:drop-shadow(0 0 22px rgba(168,85,247,.8));animation:pulse 2.4s ease-in-out infinite}
@keyframes pulse{50%{filter:drop-shadow(0 0 40px rgba(217,70,239,1))}}
.intro .who{font-family:'Orbitron';font-weight:900;font-size:30px;line-height:1.2;text-shadow:0 0 24px #a855f7}
.intro .go{margin-top:26px;font-weight:700;letter-spacing:.25em;color:#d8b4fe;animation:blink 1.4s infinite}
@keyframes blink{50%{opacity:.35}}
.foot{position:absolute;bottom:22px;left:0;right:0;text-align:center;font-weight:700;font-size:12px;letter-spacing:.3em;color:rgba(255,255,255,.75);z-index:5}
.tap{position:absolute;top:0;bottom:0;width:50%;z-index:10;cursor:pointer}.tap.l{left:0}.tap.r{right:0}
.ctl{position:absolute;bottom:14px;right:14px;z-index:21;background:rgba(8,4,15,.6);border:1px solid rgba(168,85,247,.5);color:#fff;
border-radius:10px;padding:4px 10px;font-size:13px;cursor:pointer;font-family:'Rajdhani';font-weight:700}
</style></head><body>
<div class="wrap">
 <button class="nav" id="prev">◀</button>
 <div class="phone" id="phone"><div class="progress" id="prog"></div><div id="stage"></div>
  <div class="tap l" id="tl"></div><div class="tap r" id="tr"></div><button class="ctl" id="pp">❚❚ pause</button></div>
 <button class="nav" id="next">▶</button>
</div>
<script>
const D = __DATA__;
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function visual(v){
  if(!v) return "";
  if(v.type==="fan") return `<div class="visual fan">${v.imgs.map(u=>`<img src="${u}">`).join("")}</div>`;
  if(v.type==="bars"){const m=Math.max(...v.values)||1;return `<div class="visual bars">${v.values.map((x,i)=>
    `<div><i class="${x===m?"top":""}" style="height:${Math.max(4,x/m*140)}px;animation-delay:${i*45}ms"></i><span>${v.labels[i]}</span></div>`).join("")}</div>`;}
  if(v.type==="moon") return `<div class="visual moon"></div>`;
  if(v.type==="streak"){const n=Math.min(Math.max(v.days,1),40);let h="";for(let i=0;i<n;i++)h+=`<i style="animation-delay:${200+i*40}ms"></i>`;return `<div class="visual dots">${h}</div>`;}
  return "";
}
function bigClass(t){const n=(t||"").length;return n>16?"big xl":n>9?"big long":"big";}
function slide(s){
  let h = s.bg ? `<div class="bg" style="background-image:url(${s.bg})"></div>` : `<div class="noart"></div>`;
  h += `<div class="vig"></div><div class="grid"></div><div class="horizon"></div><div class="scan"></div><div class="content">`;
  h += `<div class="kicker">${esc(s.kicker)}</div>`;
  if(s.cover) h += `<img class="cover ${s.stats?"small":""}" src="${s.cover}">`;
  h += visual(s.visual);
  if(s.big) h += `<div class="${bigClass(s.big)}" data-big="${esc(s.big)}">${esc(s.big)}</div>`;
  if(s.sub) h += `<div class="sub">${esc(s.sub)}</div>`;
  if(s.list) h += `<div class="list">${s.list.map((r,i)=>`<div class="row" style="animation-delay:${450+i*120}ms"><div class="n">${i+1}</div>
     <img src="${r.img}"><div class="t">${esc(r.name)}<small>${esc(r.value)}</small></div></div>`).join("")}</div>`;
  if(s.stats) h += `<div class="stats">${s.stats.map(x=>`<div class="stat"><b>${esc(x.value)}</b><span>${esc(x.label)}</span></div>`).join("")}</div>`;
  return h + `</div><div class="foot">${esc(D.foot)}</div>`;
}
const slides = [{intro:true}, ...D.slides];
const stage = document.getElementById("stage"), prog = document.getElementById("prog");
slides.forEach((s,i)=>{
  const el=document.createElement("div"); el.className="slide"+(s.intro?" intro":""); el.style.setProperty("--c", s.color||"#a855f7");
  el.innerHTML = s.intro ? `<div class="noart"></div><div class="grid"></div><div class="horizon"></div><div class="scan"></div>
     <div class="content"><img class="logo" src="${D.logo}"><div class="who">${esc(D.title)}</div><div class="go">TAP TO START ▶</div></div>` : slide(s);
  stage.appendChild(el);
  const b=document.createElement("div"); b.innerHTML="<i></i>"; prog.appendChild(b);
});
const els=[...stage.children], bars=[...prog.querySelectorAll("i")];
let cur=0, t0=performance.now(), paused=false; const DUR=6500;
function countUp(el){
  const big=el.querySelector("[data-big]"); if(!big) return;
  const txt=big.dataset.big, m=txt.match(/^([\d,]+(?:\.\d+)?)(.*)$/); if(!m) return;
  const target=parseFloat(m[1].replace(/,/g,"")), dec=(m[1].split(".")[1]||"").length, start=performance.now();
  (function step(now){const p=Math.min(1,(now-start)/1200), e=1-Math.pow(1-p,3);
    big.textContent=(target*e).toLocaleString("en-US",{minimumFractionDigits:dec,maximumFractionDigits:dec})+m[2];
    if(p<1) requestAnimationFrame(step);})(start);
}
function show(i){
  cur=Math.max(0,Math.min(slides.length-1,i));
  els.forEach((e,k)=>{e.classList.toggle("on",k===cur);});
  bars.forEach((b,k)=>b.style.width=k<cur?"100%":"0");
  const on=els[cur]; on.querySelectorAll(".row,.dots i,.bars i").forEach(x=>{x.style.animationName="none";void x.offsetWidth;x.style.animationName="";});
  countUp(on); t0=performance.now();
}
function tick(now){
  if(!paused && cur>0 && cur<slides.length-1){const p=(now-t0)/DUR; bars[cur].style.width=Math.min(100,p*100)+"%"; if(p>=1) show(cur+1);}
  if(cur===slides.length-1) bars[cur].style.width="100%";
  requestAnimationFrame(tick);
}
document.getElementById("tr").onclick=document.getElementById("next").onclick=()=>show(cur+1);
document.getElementById("tl").onclick=document.getElementById("prev").onclick=()=>show(cur-1);
const pp=document.getElementById("pp"); pp.onclick=e=>{paused=!paused; pp.textContent=paused?"▶ play":"❚❚ pause"; t0=performance.now()-(parseFloat(bars[cur].style.width)||0)/100*DUR;};
document.addEventListener("keydown",e=>{if(e.key==="ArrowRight")show(cur+1);if(e.key==="ArrowLeft")show(cur-1);if(e.key===" ")pp.click();});
show(0); requestAnimationFrame(tick);
</script></body></html>"""


def write_story(s, year):
    import anthropic  # optional dependency
    facts = {
        "year": int(year), "total_hours": round(s["total_hours"], 1), "sessions": s["sessions"],
        "top_games": {g: round(h, 1) for g, h in s["by_game"].head(5).items()},
        "longest_session": f"{s['longest_session_hours']:.1f}h of {s['longest_session_game']}",
        "longest_streak_days": s["streak_days"], "busiest_month": s["busiest_month"],
        "late_night_share": f"{s['late_night_share']:.0%}", "gamer_type": s["persona"][0],
    }
    msg = anthropic.Anthropic().messages.create(
        model="claude-haiku-5-5", max_tokens=300,
        messages=[{"role": "user", "content":
                   "Write a short, fun, Spotify-Wrapped style recap (max 60 words, first person, "
                   "playful but not cringe) of this gamer's year. Only use these facts:\n"
                   + json.dumps(facts)}])
    return msg.content[0].text.strip()


story_key = f"story_{year}_{source}"
slides = build_slides(s, year, st.session_state.get(story_key), lifetime=lib if len(lib) else None)
foot = (f"{player.strip().upper()}'S {year} GAMING WRAPPED" if player.strip() else f"MY {year} GAMING WRAPPED")

with tab_wrapped:
    data = {"slides": web_slides(slides), "logo": logo_uri(110), "foot": foot,
            "title": (f"{player.strip()}'s {year}" if player.strip() else f"Your {year}") + " Gaming Wrapped"}
    page = (WRAPPED_HTML.replace("__FONTS__", fonts_css())
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    if hasattr(st, "iframe"):
        st.iframe(page, height=830)
    else:
        components.html(page, height=830)
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        st.caption("Tap the right side or press → for the next slide. Every slide can be downloaded "
                   "as a share card in the **SHARE** tab.")
        if os.environ.get("ANTHROPIC_API_KEY") and not st.session_state.get(story_key):
            if st.button("✨ Add an AI-written story slide (Claude)", width="stretch"):
                try:
                    with st.spinner("Writing your story…"):
                        st.session_state[story_key] = write_story(s, year)
                    st.rerun()
                except ImportError:
                    st.error("Install the SDK first: pip install anthropic")
                except Exception as e:
                    st.error(f"Couldn't write the story: {e}")


# ==========================================================================
# Share cards + video
# ==========================================================================
@st.cache_data(show_spinner=False, max_entries=60)
def card_png(slide_json, fmt, player, label, nonce):
    sl = json.loads(slide_json)
    if sl.get("list"):
        sl["list"] = [tuple(x) for x in sl["list"]]
    if sl.get("stats"):
        sl["stats"] = [tuple(x) for x in sl["stats"]]
    sl["color"] = tuple(sl.get("color", art.PURPLE))
    return cards.to_png(cards.render(sl, fmt, {"player": player, "year": label, "label": label}))


def period_choices(df_all):
    months = sorted({(d.year, d.month) for d in df_all["start"]}, reverse=True)
    weeks = sorted({(d - timedelta(days=d.weekday())).date() for d in df_all["start"]}, reverse=True)
    return months, weeks


with tab_share:
    st.subheader("Share your Wrapped")
    c1, c2, c3 = st.columns([1, 1.3, 2])
    with c1:
        period = st.radio("Period", ["Year", "Month", "Week"], horizontal=True)
    months, weeks = period_choices(df_all)
    with c2:
        if period == "Month":
            ym = st.selectbox("Month", months, format_func=lambda m: f"{calendar.month_name[m[1]]} {m[0]}")
        elif period == "Week":
            wk = st.selectbox("Week", weeks, format_func=lambda d: f"Week of {d:%d %b %Y}")
    with c3:
        fmt_label = st.radio("Card size", ["📱 Story (9:16) — Instagram / WhatsApp Status",
                                           "🟪 Post (1:1) — Instagram feed"], horizontal=True)
    fmt = "story" if fmt_label.startswith("📱") else "post"
    pname = player.strip()

    if period == "Year":
        label, p_slides, p_summary = str(year), slides, s
        video_order = slides[1:] + slides[:1]
    else:
        if period == "Month":
            y, m = ym
            start = pd.Timestamp(y, m, 1)
            end = start + pd.offsets.MonthBegin(1)
            prev_start = start - pd.offsets.MonthBegin(1)
            label = f"{calendar.month_name[m]} {y}"
        else:
            start = pd.Timestamp(wk)
            end = start + pd.Timedelta(days=7)
            prev_start = start - pd.Timedelta(days=7)
            label = f"week of {wk:%d %b}"
        dfp = df_all[(df_all["start"] >= start) & (df_all["start"] < end)]
        prev = df_all[(df_all["start"] >= prev_start) & (df_all["start"] < start)]["hours"].sum()
        p_summary = summarize(dfp)
        fetch_art(tuple(p_summary["by_game"].head(6).index) + (p_summary["longest_session_game"],), NONCE)
        p_slides = build_period_slides(p_summary, label, prev if prev > 0 else None, period.lower())
        video_order = p_slides[1:] + p_slides[:1]
    file_prefix = f"{(pname or 'my').replace(' ', '_')}_{label.replace(' ', '_')}_wrapped"

    with st.spinner("Rendering your cards…"):
        pngs = [(sl, card_png(json.dumps(sl, default=str), fmt, pname, label, NONCE)) for sl in p_slides]

    summary_sl, summary_png = pngs[0]
    left, right = st.columns([1, 1.25] if fmt == "story" else [1.1, 1])
    with left:
        st.image(summary_png, width="stretch")
    with right:
        md(f'<div class="panel"><h2 style="margin:0 0 6px">Your {esc(label)} card</h2>'
           '<div style="color:#c4b5fd;font-size:1.1rem;font-weight:600">The one to post. Your big numbers '
           'with your #1 game, on a neon gaming background.</div></div>')
        st.write("")
        st.download_button("⬇  Download this card", summary_png, f"{file_prefix}_summary_{fmt}.png",
                           "image/png", type="primary", width="stretch")
        st.download_button("⬇  Download ALL cards (.zip)",
                           cards.zip_bytes([(f"{i:02d}_{sl['id']}_{fmt}.png", png) for i, (sl, png) in enumerate(pngs, 1)]),
                           f"{file_prefix}_{fmt}_cards.zip", "application/zip", width="stretch")

        st.write("")
        md('<div class="panel"><h3 style="margin:0">🎬 Wrapped video</h3><div style="color:#c4b5fd;font-weight:600">'
           'A vertical video of these slides for Reels, Shorts and Status. Add a trending sound when you '
           'post it.</div></div>')
        vkey = f"video_{source}_{label}_{pname}_{NONCE}"
        if st.button("Make my video", width="stretch", key=f"mk_{vkey}"):
            import video
            bar = st.progress(0.0, "Starting…")
            try:
                st.session_state[vkey] = video.make_video(
                    [intro_slide(p_summary, label, pname)] + video_order,
                    {"player": pname, "year": label, "label": label},
                    progress=lambda f, msg: bar.progress(min(1.0, f), msg))
            except Exception as e:
                st.error(f"Couldn't make the video: {e}")
            bar.empty()
        if st.session_state.get(vkey):
            st.video(st.session_state[vkey])
            st.download_button("⬇  Download video (.mp4)", st.session_state[vkey], f"{file_prefix}.mp4",
                               "video/mp4", type="primary", width="stretch")

        st.write("")
        md('<div class="tip"><b>Getting them onto your phone</b><br>'
           '• <b>Easiest:</b> right-click the Game Wrapped icon in your tray and choose <b>Open on my phone</b>. '
           'It shows a link to open on your phone while it is on the same Wi-Fi. Download there and '
           'share straight to Instagram or WhatsApp.<br>'
           '• Or send the files to yourself on WhatsApp (“Message yourself”), Google Drive or Telegram.</div>')

    st.subheader("Every slide")
    cols = st.columns(4 if fmt == "story" else 3)
    for i, (sl, png) in enumerate(pngs[1:]):
        with cols[i % len(cols)]:
            st.image(png, width="stretch")
            st.download_button(f"⬇ {sl['title']}", png, f"{file_prefix}_{sl['id']}_{fmt}.png", "image/png",
                               width="stretch", key=f"dl_{sl['id']}_{fmt}_{label}")


# ==========================================================================
# Dailies (check-in streaks)
# ==========================================================================
with tab_daily:
    reset = int(cfg.get("daily_reset_hour", 4))
    daily_games = [g for g in cfg.get("daily_games", []) if g]
    tracked = list(df_all.groupby("game").size().sort_values(ascending=False).index)
    if not daily_games:
        st.subheader("Daily check-ins")
        st.write("Pick the games you log into every day (gacha dailies, battle passes) and Game Wrapped "
                 "tracks your check-in streak, and can remind you in the evening if you haven't logged in yet.")
        pick = st.multiselect("Your daily games", tracked)
        if st.button("Save", type="primary") and pick:
            save_config({"daily_games": pick})
            st.rerun()
    else:
        st.subheader("Daily check-ins")
        st.caption(f"A new day starts at {reset}:00 (most gacha games reset around then). Change this in Settings.")
        now = datetime.now()
        for g in daily_games:
            ds = daily_status(df_all, g, reset, now)
            today = ds["today"]
            first = today.replace(day=1)
            ndays = calendar.monthrange(today.year, today.month)[1]
            cells = "".join('<i class="pad"></i>' for _ in range(first.weekday()))
            for d in range(1, ndays + 1):
                day = first.replace(day=d)
                cls = "on" if day in ds["days"] else ("today" if day == today else ("miss" if day < today else ""))
                cells += f'<i class="{cls}" title="{day:%d %b}">{d}</i>'
            state = ('<span style="color:#22d3ee">✓ Checked in today</span>' if ds["done_today"]
                     else '<span style="color:#f472b6">✗ Not yet today</span>')
            md(f'<div class="panel daily"><img src="{uri(g, "cover", 240, NONCE)}"><div class="dinfo">'
               f'<div class="dname">{esc(g)}</div><div class="dstate">{state}</div>'
               f'<div class="dnums"><div><b>🔥 {ds["streak"]}</b><span>day streak</span></div>'
               f'<div><b>{ds["best"]}</b><span>best streak</span></div>'
               f'<div><b>{sum(1 for x in ds["days"] if x.month == today.month and x.year == today.year)}/{today.day}</b>'
               f'<span>this month</span></div></div></div>'
               f'<div class="cal"><div class="calh">{today:%B}</div><div class="calg">'
               + "".join(f'<u>{x}</u>' for x in "MTWTFSS") + cells + '</div></div></div>')
        with st.expander("Change daily games"):
            pick = st.multiselect("Your daily games", sorted(set(tracked) | set(daily_games)), default=daily_games)
            if st.button("Save daily games"):
                save_config({"daily_games": pick})
                st.rerun()


# ==========================================================================
# Library: never played and forgotten games
# ==========================================================================
@st.cache_data(ttl=600, show_spinner=False)
def installed_games():
    import tracker
    try:
        return [(g.name, g.source) for g in tracker.build_game_list(load_config(), scan_exes=False)]
    except Exception:
        return []


with tab_library:
    if len(lib):
        played_y = lib[(lib["hours"] > 0) & (lib["last_played"].dt.year == int(year))].sort_values("hours", ascending=False)
        if len(played_y):
            st.subheader(f"Steam hours in your {year}")
            auto = played_y[played_y["release_year"] == int(year)]
            others = played_y[played_y["release_year"] != int(year)]
            if len(auto):
                st.markdown("**Counted automatically** (released in " + str(year) + ", so all their hours are from "
                            + str(year) + "): " + ", ".join(f"{n} ({fmt_hours(h)})" for n, h in zip(auto["name"], auto["hours"])))
            if len(others):
                st.write(f"Steam doesn't record *when* you played, so for older games tick the ones you started in "
                         f"{year}. All their Steam hours will count toward your {year}.")
                labels = {n: f"{n} · {fmt_hours(h)}" + (f" · released {int(ry)}" if ry == ry and ry else "")
                          for n, h, ry in zip(others["name"], others["hours"], others["release_year"])}
                current = [n for n in marked if n in labels]
                pick = st.multiselect(f"Games I started in {year}", list(labels), default=current,
                                      format_func=labels.get, key=f"started_{year}")
                if st.button("Save", key=f"save_started_{year}"):
                    started = dict(cfg.get("steam_started_in") or {})
                    started[str(year)] = pick
                    save_config({"steam_started_in": started})
                    st.rerun()
            st.divider()
        render_lifetime(lib)
    inst = installed_games() if source == "My playtime" else []
    if not inst:
        st.info("Installed games show up here once Game Wrapped finds your Steam and Epic libraries.")
    else:
        last = df_all.groupby("game")["end"].max().to_dict()
        lib_last = {n.lower(): (r_last, mins) for n, r_last, mins in
                    zip(lib.get("name", []), lib.get("last_played", []), lib.get("playtime_minutes", []))}
        rows = []
        for name, src in inst:
            seen = [x for x in (last.get(name), lib_last.get(name.lower(), (None,))[0]) if x is not None and pd.notna(x)]
            mins = lib_last.get(name.lower(), (None, 0))[1] or 0
            rows.append((name, src, max(seen) if seen else None, mins))
        days_limit = st.slider("Forgotten = not played for at least", 30, 365, 60, 15, format="%d days")
        never = [r for r in rows if r[2] is None and r[3] == 0]
        cutoff = pd.Timestamp.now() - pd.Timedelta(days=days_limit)
        forgotten = sorted([r for r in rows if r[2] is not None and r[2] < cutoff], key=lambda r: r[2])
        fetch_art(tuple(r[0] for r in never[:24] + forgotten[:24]), NONCE)
        st.subheader(f"Never played ({len(never)})")
        if never:
            poster_grid([(n, f"Installed · {src.title()}", "No playtime yet", "NEW", None) for n, src, _, _ in never[:24]])
        else:
            st.caption("Nothing here. You've played everything you've installed!")
        st.subheader(f"Forgotten ({len(forgotten)})")
        if forgotten:
            poster_grid([(n, f"Last played {lp:%d %b %Y}", f"{(pd.Timestamp.now() - lp).days} days ago",
                          f"{(pd.Timestamp.now() - lp).days}d", None) for n, _, lp, _ in forgotten[:24]])
        else:
            st.caption(f"No installed game has gone {days_limit}+ days without being played.")
        st.caption("Games from other launchers count as played once Game Wrapped has tracked them.")


# ==========================================================================
# Settings
# ==========================================================================
with tab_settings:
    st.subheader("Settings")
    st.caption("Saved to games.json in your data folder. The tray app picks up changes within a minute.")

    with st.form("profile"):
        st.markdown("**Profile & game art**")
        name = st.text_input("Your name on Wrapped cards", cfg.get("player_name", ""))
        sgdb = st.text_input("SteamGridDB API key (art for non-Steam games, optional)",
                             cfg.get("steamgriddb_api_key", ""), type="password",
                             help="Free at steamgriddb.com → Preferences → API.")
        if st.form_submit_button("Save"):
            save_config({"player_name": name, "steamgriddb_api_key": sgdb})
            st.success("Saved.")

    with st.form("steam"):
        st.markdown("**Steam history**")
        st.caption("Game Wrapped reads your lifetime Steam playtime from Steam's own files on this PC. "
                   "Adding a Web API key is optional and also covers games that were never on this PC.")
        imp = st.checkbox("Import my Steam playtime (once a day)", cfg.get("steam_import", True))
        key = st.text_input("Steam Web API key (optional)", cfg.get("steam_api_key", ""), type="password",
                            help="Get one at steamcommunity.com/dev/apikey (any domain name works).")
        sid = st.text_input("Steam profile link or Steam ID (needed with an API key)", cfg.get("steam_id", ""))
        a, b = st.columns(2)
        save_steam = a.form_submit_button("Save")
        run_now = b.form_submit_button("Save and import now")
        if save_steam or run_now:
            save_config({"steam_import": imp, "steam_api_key": key.strip(), "steam_id": sid.strip()})
            st.success("Saved.")
        if run_now:
            with st.spinner("Importing from Steam…"):
                try:
                    n, msg = steam_import.import_steam(load_config())
                    st.success(msg)
                    auto_steam_import.clear()
                except Exception as e:
                    st.error(str(e))

    with st.form("dailies"):
        st.markdown("**Daily check-ins**")
        dg = st.multiselect("Daily games", sorted(set(df_all["game"]) | set(cfg.get("daily_games", []))),
                            cfg.get("daily_games", []))
        rh = st.number_input("New day starts at (hour, 0–23)", 0, 23, int(cfg.get("daily_reset_hour", 4)))
        rt = st.text_input("Remind me if I haven't checked in by (HH:MM, empty = off)",
                           cfg.get("daily_reminder_time", "21:00"))
        if st.form_submit_button("Save"):
            ok = rt.strip() == "" or (len(rt.strip()) == 5 and rt.strip()[2] == ":")
            if not ok:
                st.error("Use the 24-hour HH:MM format, like 21:00.")
            else:
                save_config({"daily_games": dg, "daily_reset_hour": int(rh), "daily_reminder_time": rt.strip()})
                st.success("Saved.")

    with st.form("wellbeing"):
        st.markdown("**Wellbeing**")
        opts = {0: "Off", 1: "Every hour", 1.5: "Every 1.5 hours", 2: "Every 2 hours", 3: "Every 3 hours", 4: "Every 4 hours"}
        cur = float(cfg.get("break_reminder_hours") or 0)
        br = st.selectbox("Break reminder while playing", list(opts), format_func=opts.get,
                          index=list(opts).index(cur) if cur in opts else 0)
        wg = st.number_input("Weekly playtime goal in hours (0 = off)", 0.0, 168.0,
                             float(cfg.get("weekly_goal_hours") or 0), 1.0,
                             help="Shown as a bar on the Stats tab, with a heads-up when you pass it.")
        if st.form_submit_button("Save"):
            save_config({"break_reminder_hours": br, "weekly_goal_hours": wg})
            st.success("Saved.")

    st.markdown("**Stream overlay (OBS / Streamlabs)**")
    port = int(cfg.get("overlay_port", 8520))
    url = f"http://localhost:{port}/overlay"
    md(f'<div class="panel">In OBS add a <b>Browser</b> source with this URL, width <b>520</b>, height <b>160</b>:'
       f'<pre style="margin:8px 0;font-size:1.05rem">{url}</pre>'
       f'Slim single line instead: <code>{url}?layout=bar</code> (width 700, height 60). '
       'Hide parts with <code>?hide=week</code> or <code>?hide=today,week</code>. '
       'It shows the game you are playing, this session, today and this week, and updates by itself. '
       'The overlay runs while Game Wrapped is in your tray.</div>')
    import socket as _socket
    with _socket.socket() as _s:
        _s.settimeout(0.3)
        live = _s.connect_ex(("127.0.0.1", port)) == 0
    if live:
        st.caption("Preview (transparent in OBS):")
        if hasattr(st, "iframe"):
            st.iframe(url, height=170)
        else:
            components.iframe(url, height=170)
    else:
        st.caption("The overlay isn't running right now. Start Game Wrapped from the Start menu to use it.")


# ==========================================================================
# Sessions
# ==========================================================================
with tab_sessions:
    st.subheader("Per game")
    per_game = df.groupby("game").agg(
        Hours=("hours", "sum"), Sessions=("id", "count"),
        Longest=("hours", "max"), Last_played=("start", "max"),
    ).sort_values("Hours", ascending=False)
    per_game["Avg session"] = per_game["Hours"] / per_game["Sessions"]
    per_game[["Hours", "Longest", "Avg session"]] = per_game[["Hours", "Longest", "Avg session"]].round(2)
    st.dataframe(per_game, width="stretch")

    st.subheader("All sessions")
    view = df.sort_values("start", ascending=False)[["game", "start", "end", "hours"]]
    view = view.rename(columns={"game": "Game", "start": "Started", "end": "Ended", "hours": "Hours played"})
    view["Hours played"] = view["Hours played"].round(2)
    st.dataframe(view, width="stretch", hide_index=True)
