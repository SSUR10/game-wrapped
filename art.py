"""
Game art, logo and theme.

Finds a picture for every game, in this order:
  1. Your own picture in assets/game_art/  (e.g. "Silver Palace.jpg" or "Silver Palace_hero.png")
  2. Pictures already downloaded to cache/art/
  3. Steam's official art (works for Steam games and any game that's also on Steam)
  4. SteamGridDB, if you add a free API key in games.json (covers Epic-only games like Fortnite)
  5. A generated neon tile with the game's initials, so nothing is ever blank
"""
import base64
import colorsys
import hashlib
import io
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from paths import data, res

FONT_DIR = res("assets", "fonts")
CUSTOM_DIR = data("assets", "game_art")
LOGO_PATH = data("assets", "logo.png")
CACHE_DIR = data("cache", "art")
INDEX_PATH = os.path.join(CACHE_DIR, "index.json")
CONFIG_PATH = data("games.json")

# ---- Theme: purple / black neon -------------------------------------------
BG = (8, 4, 16)
PURPLE = (168, 85, 247)
MAGENTA = (217, 70, 239)
CYAN = (34, 211, 238)
PINK = (244, 114, 182)
WHITE = (255, 255, 255)

SIZES = {"cover": (600, 900), "hero": (1920, 620), "header": (460, 215)}
RETRY_MISSING_AFTER = 3 * 24 * 3600
_lock = threading.Lock()


# ---- Fonts -----------------------------------------------------------------
@lru_cache(maxsize=64)
def font(kind, size):
    """kind: 'display' (Orbitron Black), 'display_mid', 'bold', 'semibold', 'medium'."""
    if kind.startswith("display"):
        f = ImageFont.truetype(os.path.join(FONT_DIR, "Orbitron.ttf"), size)
        f.set_variation_by_axes([900 if kind == "display" else 700])
        return f
    file = {"bold": "Rajdhani-Bold.ttf", "semibold": "Rajdhani-SemiBold.ttf",
            "medium": "Rajdhani-Medium.ttf"}[kind]
    return ImageFont.truetype(os.path.join(FONT_DIR, file), size)


def font_b64(file):
    with open(os.path.join(FONT_DIR, file), "rb") as f:
        return base64.b64encode(f.read()).decode()


# ---- Small image helpers ---------------------------------------------------
def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "game"


def norm_name(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def fit(img, size, centering=(0.5, 0.4)):
    return ImageOps.fit(img.convert("RGB"), size, Image.LANCZOS, centering=centering)


def glow(layer, radius, strength=1.0):
    """Soft glow of an RGBA layer, blurred at quarter size to stay fast."""
    w, h = layer.size
    small = layer.resize((max(1, w // 4), max(1, h // 4)), Image.BILINEAR)
    small = small.filter(ImageFilter.GaussianBlur(max(1, radius / 4)))
    g = small.resize((w, h), Image.BILINEAR)
    if strength != 1.0:
        a = np.asarray(g).copy()
        a[..., 3] = np.clip(a[..., 3].astype(np.float32) * strength, 0, 255).astype(np.uint8)
        g = Image.fromarray(a)
    return g


def neon_text(draw_on, xy, text, fnt, fill=WHITE, glow_color=PURPLE, radius=18,
              strength=1.6, anchor="la"):
    """Draws text with a neon glow onto an RGBA image."""
    layer = Image.new("RGBA", draw_on.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=fnt, fill=glow_color + (255,), anchor=anchor)
    draw_on.alpha_composite(glow(layer, radius, strength))
    ImageDraw.Draw(draw_on).text(xy, text, font=fnt, fill=fill + (255,) if len(fill) == 3 else fill,
                                 anchor=anchor)


def to_data_uri(img, fmt="JPEG", quality=84):
    buf = io.BytesIO()
    if fmt == "JPEG":
        img.convert("RGB").save(buf, "JPEG", quality=quality)
    else:
        img.save(buf, "PNG")
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode()


def name_colors(name):
    """Two stable neon-ish colours per game, used for generated art and accents."""
    h = int(hashlib.md5(name.encode()).hexdigest()[:8], 16)
    hue = 0.52 + (h % 1000) / 1000 * 0.44  # teals, blues, purples, pinks
    c1 = tuple(int(v * 255) for v in colorsys.hsv_to_rgb(hue, 0.75, 0.95))
    c2 = tuple(int(v * 255) for v in colorsys.hsv_to_rgb((hue + 0.12) % 1, 0.85, 0.35))
    return c1, c2


# ---- Generated fallback art ------------------------------------------------
def gradient(size, c1, c2, angle=0.6):
    w, h = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (x / w * np.cos(angle) + y / h * np.sin(angle)) / (abs(np.cos(angle)) + abs(np.sin(angle)))
    t = np.clip(t, 0, 1)[..., None]
    arr = np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def generated_art(name, kind):
    w, h = SIZES[kind]
    c1, c2 = name_colors(name)
    img = gradient((w, h), tuple(int(v * 0.55) for v in c1), BG, angle=1.1).convert("RGBA")

    # Neon perspective grid on the lower part
    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(grid)
    horizon = int(h * 0.62)
    for i in range(-12, 13):
        d.line([(w / 2 + i * w * 0.03, horizon), (w / 2 + i * w * 0.22, h)], fill=c1 + (110,), width=2)
    for k in range(1, 9):
        y = horizon + (h - horizon) * (k / 8) ** 1.8
        d.line([(0, y), (w, y)], fill=c1 + (110,), width=2)
    img.alpha_composite(glow(grid, 10, 1.4))
    img.alpha_composite(grid)

    words = [w_ for w_ in re.findall(r"[A-Za-z0-9]+", name)]
    initials = "".join(x[0] for x in words[:3]).upper() or "?"
    size = int(min(w, h) * (0.42 if kind != "header" else 0.5))
    while size > 20 and font("display", size).getlength(initials) > w * 0.78:
        size -= 4
    neon_text(img, (w / 2, h * (0.42 if kind == "cover" else 0.45)), initials,
              font("display", size), glow_color=c1, radius=max(12, size // 5), anchor="mm")
    if kind == "cover":
        f = font("bold", 54)
        lines = wrap_text(name.upper(), f, w - 80)[:3]
        y = h * 0.72
        for line in lines:
            neon_text(img, (w / 2, y), line, f, glow_color=c1, radius=10, anchor="mm")
            y += 58
    return img.convert("RGB")


def wrap_text(text, fnt, max_w):
    words, lines, line = text.split(), [], ""
    for wd in words:
        test = f"{line} {wd}".strip()
        if fnt.getlength(test) <= max_w or not line:
            line = test
        else:
            lines.append(line)
            line = wd
    if line:
        lines.append(line)
    return lines


# ---- Logo --------------------------------------------------------------------
def make_icon(size=64):
    """The hexagon badge on its own, for the tray icon and the .exe icon."""
    s = 4
    S = size * s
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = S / 2
    r = S * 0.47
    hexagon = [(cx + r * np.cos(np.pi / 6 + k * np.pi / 3), cy + r * np.sin(np.pi / 6 + k * np.pi / 3))
               for k in range(6)]
    d.polygon(hexagon, fill=(28, 10, 52, 255), outline=PURPLE + (255,), width=int(S * 0.08))
    tri = [(cx - r * 0.30, cy - r * 0.42), (cx + r * 0.46, cy), (cx - r * 0.30, cy + r * 0.42)]
    d.polygon(tri, fill=MAGENTA + (255,))
    return img.resize((size, size), Image.LANCZOS)



def make_logo(height=120):
    """Your own assets/logo.png if present, otherwise a neon 'GAME WRAPPED' badge."""
    if os.path.exists(LOGO_PATH):
        img = Image.open(LOGO_PATH).convert("RGBA")
        return img.resize((int(img.width * height / img.height), height), Image.LANCZOS)

    s = 4  # draw big, then shrink for smooth edges
    H = height * s
    pad = int(H * 0.25)
    word = font("display", int(H * 0.36))
    sub = font("display_mid", int(H * 0.2))
    word_w = int(max(word.getlength("GAME"), sub.getlength("WRAPPED") * 1.0))
    W = pad + H + int(H * 0.22) + word_w + pad
    img = Image.new("RGBA", (W, H + 2 * pad), (0, 0, 0, 0))

    # Hexagon badge with a play/controller-like chevron
    cx, cy, r = pad + H / 2, pad + H / 2, H * 0.46
    hexagon = [(cx + r * np.cos(np.pi / 6 + k * np.pi / 3), cy + r * np.sin(np.pi / 6 + k * np.pi / 3))
               for k in range(6)]
    badge = Image.new("RGBA", img.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge)
    bd.polygon(hexagon, fill=(20, 8, 40, 255), outline=PURPLE + (255,), width=int(H * 0.06))
    tri = [(cx - r * 0.28, cy - r * 0.38), (cx + r * 0.42, cy), (cx - r * 0.28, cy + r * 0.38)]
    bd.polygon(tri, fill=MAGENTA + (255,))
    img.alpha_composite(glow(badge, H * 0.18, 1.8))
    img.alpha_composite(badge)

    tx = pad + H + int(H * 0.22)
    neon_text(img, (tx, cy - H * 0.04), "GAME", word, glow_color=PURPLE, radius=H * 0.12, anchor="ls")
    neon_text(img, (tx + 4, cy + H * 0.26), "WRAPPED", sub, fill=(216, 180, 254),
              glow_color=MAGENTA, radius=H * 0.1, anchor="ls")
    img = img.crop(img.getbbox())
    return img.resize((max(1, img.width // s), max(1, img.height // s)), Image.LANCZOS)


# ---- Download cache ----------------------------------------------------------
def _load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _index():
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_index(update_fn):
    with _lock:
        os.makedirs(CACHE_DIR, exist_ok=True)
        idx = _index()
        update_fn(idx)
        tmp = INDEX_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(idx, f, indent=1)
        os.replace(tmp, INDEX_PATH)


def _get(url, headers=None, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "GameWrapped/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def is_blank(img):
    """True for Steam's grey 'no image' placeholders and other near-flat pictures."""
    small = np.asarray(img.convert("L").resize((48, 48)), dtype=np.float32)
    return float(small.std()) < 8.0


def _get_image(url, headers=None):
    try:
        data = _get(url, headers)
        img = Image.open(io.BytesIO(data))
        img.load()
        img = img.convert("RGB")
        return img if img.width > 40 and not is_blank(img) else None
    except Exception:
        return None


def _steam_store_assets(appid):
    """Newer games keep their art at addresses with a code in them; the store API knows it."""
    q = json.dumps({"ids": [{"appid": int(appid)}], "context": {"language": "english", "country_code": "US"},
                    "data_request": {"include_assets": True}})
    try:
        d = json.loads(_get("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json="
                            + urllib.parse.quote(q)))
        item = d["response"]["store_items"][0]
        assets = item.get("assets", {})
        fmt = assets.get("asset_url_format")
        if not fmt:
            return {}
        base = "https://shared.akamai.steamstatic.com/store_item_assets/"
        return {k: base + fmt.replace("${FILENAME}", v) for k, v in assets.items()
                if k != "asset_url_format" and isinstance(v, str)}
    except Exception:
        return {}


@lru_cache(maxsize=1)
def _steam_library_ids():
    try:
        from tracker import steam_games
        return {norm_name(g.name): g.appid for g in steam_games() if g.appid}
    except Exception:
        return {}


def _steam_search(name):
    url = ("https://store.steampowered.com/api/storesearch/?l=english&cc=US&term="
           + urllib.parse.quote(name))
    try:
        items = json.loads(_get(url)).get("items", [])
    except Exception:
        return "error"
    target = norm_name(name)
    for it in items:
        if norm_name(it.get("name", "")) == target:
            return it["id"]
    for it in items[:3]:
        n = norm_name(it.get("name", ""))
        if len(target) >= 6 and (n.startswith(target) or target.startswith(n)) and abs(len(n) - len(target)) <= 6:
            return it["id"]
    return None


def resolve_appid(name):
    for g in _load_config().get("games", []):
        if g.get("name", "").lower() == name.lower() and g.get("steam_appid"):
            return int(g["steam_appid"])
    lib = _steam_library_ids().get(norm_name(name))
    if lib:
        return lib
    entry = _index().get(slug(name), {})
    if "appid" in entry and time.time() - entry.get("checked", 0) < RETRY_MISSING_AFTER * 10:
        return entry["appid"]
    found = _steam_search(name)
    if found == "error":
        return None  # offline: try again next time
    _save_index(lambda idx: idx.setdefault(slug(name), {}).update(appid=found, checked=time.time()))
    return found


STEAM_HOSTS = ["https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{id}/",
               "https://cdn.cloudflare.steamstatic.com/steam/apps/{id}/"]
STEAM_FILES = {"cover": ["library_600x900_2x.jpg", "library_600x900.jpg"],
               "hero": ["library_hero.jpg"], "header": ["header.jpg"]}


STORE_ASSET_KEYS = {"cover": ["library_capsule_2x", "library_capsule"], "hero": ["library_hero"],
                    "header": ["header"]}


def _from_steam(appid, kind):
    assets = _steam_store_assets(appid)
    for key in STORE_ASSET_KEYS[kind]:
        if assets.get(key):
            img = _get_image(assets[key])
            if img:
                return img
    for host in STEAM_HOSTS:
        for file in STEAM_FILES[kind]:
            img = _get_image(host.format(id=appid) + file)
            if img:
                return img
    if kind == "header":  # newer games keep the header at a hashed path
        try:
            data = json.loads(_get(f"https://store.steampowered.com/api/appdetails?appids={appid}&filters=basic"))
            url = data[str(appid)]["data"]["header_image"]
            return _get_image(url)
        except Exception:
            return None
    return None


def _from_steamgriddb(name, kind):
    key = os.environ.get("STEAMGRIDDB_API_KEY") or _load_config().get("steamgriddb_api_key")
    if not key or kind == "header":
        return None
    auth = {"Authorization": f"Bearer {key}"}
    try:
        res = json.loads(_get("https://www.steamgriddb.com/api/v2/search/autocomplete/"
                              + urllib.parse.quote(name), auth))
        if not res.get("data"):
            return None
        gid = res["data"][0]["id"]
        path = f"grids/game/{gid}?dimensions=600x900" if kind == "cover" else f"heroes/game/{gid}"
        items = json.loads(_get("https://www.steamgriddb.com/api/v2/" + path, auth)).get("data", [])
        return _get_image(items[0]["url"], auth) if items else None
    except Exception:
        return None


def _custom(name, kind):
    if not os.path.isdir(CUSTOM_DIR):
        return None
    files = {}
    for f in os.listdir(CUSTOM_DIR):
        stem, ext = os.path.splitext(f)
        if ext.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            files[slug(stem)] = os.path.join(CUSTOM_DIR, f)
    path = files.get(f"{slug(name)}-{kind}") or files.get(slug(name))
    if path:
        try:
            return Image.open(path).convert("RGB")
        except Exception:
            return None
    return None


def _cache_path(name, kind):
    return os.path.join(CACHE_DIR, f"{slug(name)}_{kind}.jpg")


def _download(name, kind):
    """Fetch one picture into the cache. Returns True if it's there afterwards."""
    path = _cache_path(name, kind)
    if os.path.exists(path):
        return True
    entry = _index().get(slug(name), {})
    if time.time() - entry.get("missing", {}).get(kind, 0) < RETRY_MISSING_AFTER:
        return False
    appid = resolve_appid(name)
    img = _from_steam(appid, kind) if appid else None
    img = img or _from_steamgriddb(name, kind)
    if img is None:
        _save_index(lambda idx: idx.setdefault(slug(name), {}).setdefault("missing", {}).update({kind: time.time()}))
        return False
    os.makedirs(CACHE_DIR, exist_ok=True)
    img.save(path, "JPEG", quality=90)
    return True


def _online():
    try:
        _get("https://store.steampowered.com/api/storesearch/?term=portal&cc=US", timeout=4)
        return True
    except Exception:
        return False


def forget_missing():
    """Clears the 'not found' memory so the next fetch tries every game again."""
    def clear(idx):
        for entry in idx.values():
            entry.pop("missing", None)
            if entry.get("appid") is None:
                entry.pop("appid", None)
    _save_index(clear)


def _drop_blank_cache(names, kinds):
    for n in names:
        for k in kinds:
            path = _cache_path(n, k)
            if os.path.exists(path):
                try:
                    with Image.open(path) as im:
                        blank = is_blank(im)
                except Exception:
                    blank = True
                if blank:
                    os.remove(path)


def prefetch(names, kinds=("cover", "hero", "header")):
    """Download missing art for these games in parallel (skips anything cached)."""
    _drop_blank_cache(names, kinds)
    jobs = [(n, k) for n in names for k in kinds
            if not os.path.exists(_cache_path(n, k)) and _custom(n, k) is None]
    if not jobs or not _online():
        return
    # Look up app ids one game at a time first, so each game is searched only once.
    for n in {n for n, _ in jobs}:
        resolve_appid(n)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(lambda job: _download(*job), jobs))


def art(name, kind="cover"):
    """Always returns a picture of the right size for this game."""
    size = SIZES[kind]
    img = _custom(name, kind)
    if img is None and os.path.exists(_cache_path(name, kind)):
        img = Image.open(_cache_path(name, kind)).convert("RGB")
    if img is None:
        # Borrow another shape of the same game's art before falling back
        for other in ("hero", "header", "cover"):
            if other != kind and os.path.exists(_cache_path(name, other)):
                img = Image.open(_cache_path(name, other)).convert("RGB")
                break
    if img is None:
        return generated_art(name, kind)
    return fit(img, size, centering=(0.5, 0.3 if kind == "cover" else 0.4))


def art_uri(name, kind="cover", width=None, quality=82):
    img = art(name, kind)
    if width and img.width > width:
        img = img.resize((width, int(img.height * width / img.width)), Image.LANCZOS)
    return to_data_uri(img, "JPEG", quality)
