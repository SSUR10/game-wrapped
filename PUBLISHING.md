# Putting Game Wrapped on GitHub

## 1. Create the repository

1. On github.com, click **+ → New repository**.
2. Name it `game-wrapped`, set it to **Public**, and leave "Add a README" **unticked**
   (this project already has one). Click **Create repository**.

## 2. Upload the code

**Option A: GitHub Desktop (easiest)**
1. Install GitHub Desktop and sign in.
2. **File → Add local repository** → pick this folder. When it says it isn't a git
   repository, click **create a repository** (keep the name, click Create).
3. Click **Publish repository**, untick *Keep this code private*, and publish.
   (If you made the repo on the website first, use **Repository → Repository settings
   → Remote** and paste its URL instead.)

**Option B: command line** (in this folder):
```
git init
git add .
git commit -m "Game Wrapped 1.0"
git branch -M main
git remote add origin https://github.com/SSUR10/game-wrapped.git
git push -u origin main
```

`.gitignore` already keeps your own data (playtime.db, games.json, cache) out of GitHub.

## 3. Publish the first release

**On the website:** your repo → **Releases → Create a new release** → *Choose a tag* →
type `v1.0.0` → **Create new tag** → **Publish release**.

**Or command line:** `git tag v1.0.0` then `git push origin v1.0.0`.

Then open the **Actions** tab. The *Build Windows app* job takes about 5–10 minutes.
It tests the code, builds the app, checks that it starts, makes the installer and
attaches it to the release. The download link to share is:

```
https://github.com/SSUR10/game-wrapped/releases/latest
```

## Updating later

Change the code, push it, then make a new release with a higher number (`v1.0.1`,
`v1.1.0`…). The app's **Check for updates** menu item opens your releases page.

## If a build fails

Open the failed run in the **Actions** tab, click the red step and copy the error.
You can also run a build without releasing: **Actions → Build Windows app →
Run workflow**. The installer then appears under *Artifacts* on that run.
