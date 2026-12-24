# 🎮 Game Wrapped

**Your gaming year, wrapped.** Game Wrapped tracks how long you play *every* game on
your PC — Steam, Epic, and standalone launchers like Wuthering Waves — and turns it
into neon stats, an Instagram-story style **Wrapped**, and share cards for Instagram
and WhatsApp.

![Dashboard](docs/dashboard.png)

<p>
  <img src="docs/wrapped.png" width="300" alt="Wrapped">
  <img src="docs/share_cards.jpg" width="520" alt="Share cards">
</p>

## Download

**[⬇ Get the latest version for Windows](../../releases/latest)**: download
`GameWrapped-Setup-x.y.z.exe` and run it. No admin rights needed.

> **"Windows protected your PC"?** The app isn't signed with a paid certificate yet,
> so Windows shows this for new apps. Click **More info → Run anyway**. The code is
> all here in this repo if you'd like to check it.

There's also a **portable zip** on the releases page if you'd rather not install.

## Features

- **Stats**: your #1 game, top games with posters, monthly playtime, time of day, a year
  activity calendar, and a weekly playtime goal bar.
- **Wrapped**: an Instagram-story style slideshow of your year.
- **Share**: every slide as a Story (9:16) or Post (1:1) card. Pick the **year, a month or a
  week** for mini-Wrapped cards all year round, and export a **vertical video** for Reels,
  Shorts and WhatsApp Status.
- **Dailies**: check-in streaks for the games you log into every day (gacha dailies), with
  an evening reminder if you haven't logged in yet. The day resets at 4 AM by default.
- **Library**: your all-time Steam hours (imported automatically from Steam's own files),
  plus installed games you've **never played** or **forgotten** about.
- **Stream overlay**: a live "now playing / session / today / this week" widget for OBS.
- **Wellbeing**: optional break reminders during long sessions and a weekly playtime goal.

All of these are set up in the dashboard's **Settings** tab.

### Stream overlay (OBS / Streamlabs)

Add a **Browser** source with `http://localhost:8520/overlay` (520 × 160), or
`http://localhost:8520/overlay?layout=bar` for a slim line (700 × 60). Tray →
**Copy stream overlay link** copies it for you. Add `?hide=week` to hide parts.

## How it works

- Game Wrapped sits in your **system tray** (by the clock) and notices when a game is
  running. It doesn't hook into launchers or games, so it works with anything.
- **Steam and Epic games are found automatically.** Other games: open the data folder
  (tray → *Open data folder*) and add them to `games.json` (see below).
- Idle time doesn't count. No keyboard, mouse or controller input for 10 minutes
  pauses the clock, and so does the PC sleeping.
- Click the tray icon to open the dashboard: **Stats**, **Wrapped** and **Share**.

### Tray menu

| Option | What it does |
|---|---|
| Open Game Wrapped | Opens the dashboard in your browser |
| Open on my phone | Shows a link to open the dashboard on your phone (same Wi-Fi), handy for posting cards |
| Pause tracking | Stops tracking until you turn it back on |
| Start with Windows | Recommended, so no session is missed |
| Open data folder | Your settings, play history and custom pictures |

## Adding games from other launchers

In the data folder, edit `games.json` → `"games"`:

```json
{ "name": "Silver Palace", "exe": ["TheGame.exe"], "path_contains": "Silver Palace" }
{ "name": "Some Game", "folder": "D:\\Games\\Some Game" }
```

To find a game's exe: open the game → Task Manager → right-click it →
**Open file location**. Changes are picked up within 10 minutes, or right away
after restarting Game Wrapped.

## Game pictures

Steam's official art is used automatically. For games that aren't on Steam (like
Fortnite), add a free [SteamGridDB](https://www.steamgriddb.com/profile/preferences/api)
API key to `games.json` as `"steamgriddb_api_key"`, or drop your own picture into
`assets/game_art` in the data folder, named after the game (e.g. `Silver Palace.jpg`).
Put a `logo.png` in `assets` to use your own logo on everything.

## Privacy

Everything stays on your PC. Game Wrapped only reads the **names of running programs**
to recognise games, and checks whether there's been any input (not *what* was typed)
to pause during idle time. It sends nothing anywhere. The only internet use is
downloading game pictures and game names from Steam (and SteamGridDB, or the Steam Web
API, only if you add a key). Your lifetime Steam hours are read from Steam's own files.

Your data lives in `%LOCALAPPDATA%\GameWrapped` and is kept if you uninstall.

## Running from source

```
pip install -r requirements.txt
python app.py              # tray app (or run_from_source.bat)
python app.py --list       # games it found
python -m streamlit run dashboard.py   # just the dashboard
python tests/smoke_test.py # checks
```

When running from source, your data is kept in the project folder.

## Releasing a new version

Publish a new Release on GitHub with a tag like `v1.0.1`. GitHub Actions tests the code, builds the app and the
installer on Windows, and publishes them as a Release. See [PUBLISHING.md](PUBLISHING.md).

## Licence

MIT. Fonts: Orbitron and Rajdhani, SIL Open Font License (`assets/fonts/OFL.txt`).
Game artwork belongs to the respective publishers and is downloaded to each user's PC,
not included here.
