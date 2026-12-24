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
downloading game pictures from Steam (and SteamGridDB if you add a key).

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
