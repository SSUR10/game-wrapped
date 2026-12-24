"""
Builds the Windows app into dist/GameWrapped/ with PyInstaller.
GitHub Actions runs this for you; you only need it to build locally.

    pip install -r requirements.txt pyinstaller
    python build.py --version 1.0.0
"""
import argparse
import os
import re

import PyInstaller.__main__

HERE = os.path.dirname(os.path.abspath(__file__))
SEP = os.pathsep


def set_constants(version):
    """Stamps the version (and, on GitHub, the repo link) into paths.py."""
    path = os.path.join(HERE, "paths.py")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r'VERSION = "[^"]*"', f'VERSION = "{version}"', text)
    repo = os.environ.get("GITHUB_REPOSITORY")
    if repo:
        text = re.sub(r'REPO_URL = "[^"]*"', f'REPO_URL = "https://github.com/{repo}"', text)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def make_icon_file():
    from art import make_icon
    os.makedirs(os.path.join(HERE, "build_assets"), exist_ok=True)
    out = os.path.join(HERE, "build_assets", "icon.ico")
    make_icon(256).save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="0.0.0-dev")
    args = ap.parse_args()

    set_constants(args.version)
    icon = make_icon_file()
    # The dashboard is run as a script, so PyInstaller can't see what it imports.
    # Bundle every module of this project explicitly.
    own_modules = sorted(f[:-3] for f in os.listdir(HERE)
                         if f.endswith(".py") and f not in ("build.py", "app.py", "dashboard.py"))
    PyInstaller.__main__.run([
        os.path.join(HERE, "app.py"),
        "--name=GameWrapped",
        "--onedir",
        "--windowed",
        "--noconfirm",
        "--clean",
        f"--icon={icon}",
        f"--add-data={os.path.join(HERE, 'dashboard.py')}{SEP}.",
        f"--add-data={os.path.join(HERE, 'games.example.json')}{SEP}.",
        f"--add-data={os.path.join(HERE, 'assets')}{SEP}assets",
        "--collect-all=streamlit",
        "--copy-metadata=streamlit",
        "--collect-data=altair",
        "--collect-all=imageio_ffmpeg",
        "--hidden-import=pystray._win32",
        *[f"--hidden-import={m}" for m in own_modules],
        # Not needed, and leaving them out keeps the download much smaller
        *[f"--exclude-module={m}" for m in (
            "tkinter", "scipy", "matplotlib", "lxml", "IPython", "jupyter", "notebook",
            "pytest", "sphinx", "PyQt5", "PyQt6", "PySide2", "PySide6", "pkg_resources",
            "torch", "tensorflow", "sklearn", "cv2")],
    ])


if __name__ == "__main__":
    main()
