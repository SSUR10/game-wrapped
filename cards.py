"""
Share cards: turns Wrapped slides into PNGs sized for
  - Instagram / WhatsApp Stories  (1080 x 1920)
  - Instagram posts               (1080 x 1080)
"""
import io
import random
import zipfile

import numpy as np
from PIL import Image, ImageDraw

from art import (BG, CYAN, MAGENTA, PINK, PURPLE, WHITE, art, font, glow, make_logo,
                 neon_text, wrap_text)

FORMATS = {"story": (1080, 1920), "post": (1080, 1080)}
LILAC = (216, 180, 254)
SOFT = (226, 214, 245)


# ---- Background --------------------------------------------------------------
def _vignette(w, h, strength=0.75):
    y, x = np.ogrid[0:h, 0:w]
    d = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2)
    return np.clip(1 - strength * (d / 1.42) ** 2.2, 0, 1).astype(np.float32)


def background(w, h, game=None, seed=0):
    """Dark neon gaming backdrop: blurred game art, synthwave grid, sparks, scanlines."""
    if game:
        src = art(game, "cover" if h > w else "hero")
        small = src.resize((max(1, w // 6), max(1, h // 6)), Image.BILINEAR)
        from PIL import ImageFilter
        small = small.resize((w // 4, h // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(10))
        base = np.asarray(small.resize((w, h), Image.BILINEAR)).astype(np.float32)
        tint = np.array([60, 20, 110], np.float32)
        base = base * 0.38 + tint * 0.22
    else:
        y, x = np.ogrid[0:h, 0:w]
        r = np.sqrt(((x - w * 0.5) / w) ** 2 + ((y - h * 0.32) / h) ** 2)
        t = np.clip(1 - r * 1.8, 0, 1)[..., None]
        base = np.array(BG, np.float32) * (1 - t) + np.array([70, 20, 120], np.float32) * t
        base = np.broadcast_to(base, (h, w, 3)).copy()

    base *= _vignette(w, h)[..., None]
    base[::4] *= 0.9  # scanlines
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # Synthwave floor grid
    grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(grid)
    horizon = int(h * (0.80 if h > w else 0.78))
    for i in range(-16, 17):
        d.line([(w / 2 + i * w * 0.035, horizon), (w / 2 + i * w * 0.30, h)], fill=MAGENTA + (90,), width=2)
    for k in range(1, 10):
        yy = horizon + (h - horizon) * (k / 9) ** 1.9
        d.line([(0, yy), (w, yy)], fill=MAGENTA + (90,), width=2)
    d.line([(0, horizon), (w, horizon)], fill=PINK + (200,), width=3)
    img.alpha_composite(glow(grid, 14, 1.5))
    img.alpha_composite(grid)

    # Floating sparks
    rnd = random.Random(seed)
    sparks = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sparks)
    for _ in range(int(w * h / 26000)):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, horizon), rnd.choice([1.5, 2, 2.5, 3.5])
        c = rnd.choice([PURPLE, MAGENTA, CYAN, LILAC]) + (rnd.randint(120, 230),)
        sd.ellipse([x - r, y - r, x + r, y + r], fill=c)
    img.alpha_composite(glow(sparks, 8, 2.0))
    img.alpha_composite(sparks)
    return img


# ---- Drawing helpers -----------------------------------------------------------
def rounded(img, radius):
    s = 3
    mask = Image.new("L", (img.width * s, img.height * s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, mask.width - 1, mask.height - 1], radius * s, fill=255)
    out = img.convert("RGBA")
    out.putalpha(mask.resize(img.size, Image.LANCZOS))
    return out


def paste_framed(canvas, pic, xy, radius=22, color=PURPLE, glow_r=34):
    """Pastes a picture with rounded corners, neon edge and glow."""
    x, y = int(xy[0]), int(xy[1])
    pic = rounded(pic, radius)
    halo = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(halo).rounded_rectangle([x - 4, y - 4, x + pic.width + 4, y + pic.height + 4],
                                           radius + 4, fill=color + (255,))
    canvas.alpha_composite(glow(halo, glow_r, 1.3))
    canvas.alpha_composite(pic, (x, y))
    ImageDraw.Draw(canvas).rounded_rectangle([x, y, x + pic.width - 1, y + pic.height - 1], radius,
                                             outline=color + (255,), width=3)


def spaced(draw, xy, text, fnt, fill, spacing, anchor="center"):
    """Letter-spaced text. anchor: 'center' or 'left' (x is the centre or left edge)."""
    widths = [fnt.getlength(ch) for ch in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x = xy[0] - total / 2 if anchor == "center" else xy[0]
    for ch, cw in zip(text, widths):
        draw.text((x, xy[1]), ch, font=fnt, fill=fill)
        x += cw + spacing
    return total


def fit_font(text, kind, max_w, start, minimum=24):
    size = start
    while size > minimum and font(kind, size).getlength(text) > max_w:
        size -= 4
    return font(kind, size)


# ---- Layout blocks -------------------------------------------------------------
# Each block is (height, draw(canvas, x_left, y_top, width, align)).
def kicker_block(text, size):
    f = font("bold", size)

    def draw(c, x, y, w, align):
        d = ImageDraw.Draw(c)
        pos = (x + w / 2, y) if align == "center" else (x, y)
        spaced(d, pos, text.upper(), f, LILAC + (255,), size * 0.16, align if align == "left" else "center")
    return int(size * 1.25), draw


def big_block(text, max_w, start, color=PURPLE):
    f = fit_font(text, "display", max_w, start)
    h = f.getbbox(text)[3]

    def draw(c, x, y, w, align):
        if align == "center":
            neon_text(c, (x + w / 2, y), text, f, glow_color=color, radius=f.size * 0.22, anchor="ma")
        else:
            neon_text(c, (x, y), text, f, glow_color=color, radius=f.size * 0.22, anchor="la")
    return int(h * 1.12), draw


def sub_block(text, max_w, size, color=SOFT, max_lines=4):
    f = font("semibold", size)
    lines = wrap_text(text, f, max_w)[:max_lines]
    lh = int(size * 1.28)

    def draw(c, x, y, w, align):
        d = ImageDraw.Draw(c)
        for i, line in enumerate(lines):
            if align == "center":
                d.text((x + w / 2, y + i * lh), line, font=f, fill=color + (255,), anchor="ma")
            else:
                d.text((x, y + i * lh), line, font=f, fill=color + (255,))
    return lh * len(lines), draw


def art_block(game, size, color=PURPLE):
    pic = art(game, "cover").resize(size, Image.LANCZOS)

    def draw(c, x, y, w, align):
        px = x + (w - size[0]) / 2 if align == "center" else x
        paste_framed(c, pic, (px, y), radius=int(size[0] * 0.05), color=color)
    return size[1] + 24, draw


def list_block(items, width, thumb_w, name_size):
    thumb_h = int(thumb_w * 215 / 460)
    row_h = thumb_h + int(name_size * 0.55)
    accents = [MAGENTA, PURPLE, CYAN, PINK, LILAC]

    rank_w = int(name_size * 1.4)
    name_w = max(max(font("bold", name_size).getlength(n) for n, _ in items),
                 max(font("semibold", int(name_size * 0.82)).getlength(v) for _, v in items))
    content_w = min(width, rank_w + thumb_w + 26 + name_w + 20)

    def draw(c, x, y, w, align):
        d = ImageDraw.Draw(c)
        x = x + (w - content_w) / 2
        w = content_w
        for i, (name, value) in enumerate(items):
            ry = y + i * row_h
            rank_f = font("display", int(name_size * 1.05))
            neon_text(c, (x + 10, ry + thumb_h / 2), str(i + 1), rank_f,
                      glow_color=accents[i % 5], radius=12, anchor="lm")
            tx = x + int(name_size * 1.4)
            paste_framed(c, art(name, "header").resize((thumb_w, thumb_h), Image.LANCZOS),
                         (tx, ry), radius=12, color=accents[i % 5], glow_r=16)
            nx = tx + thumb_w + 26
            nf = fit_font(name, "bold", x + w - nx - 10, name_size, 26)
            d.text((nx, ry + thumb_h / 2 - 4), name, font=nf, fill=WHITE + (255,), anchor="ls")
            d.text((nx, ry + thumb_h / 2 + 6), value, font=font("semibold", int(name_size * 0.82)),
                   fill=LILAC + (255,), anchor="la")
    return row_h * len(items), draw


def stats_block(pairs, width, size):
    cols = 2
    rows = (len(pairs) + 1) // cols
    gap = 22
    cell_w = (width - gap * (cols - 1)) / cols
    cell_h = int(size * 2.6)

    def draw(c, x, y, w, align):
        ov = Image.new("RGBA", c.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        for i, (label, value) in enumerate(pairs):
            cx = x + (i % cols) * (cell_w + gap)
            cy = y + (i // cols) * (cell_h + gap)
            od.rounded_rectangle([cx, cy, cx + cell_w, cy + cell_h], 22, fill=(20, 8, 40, 190),
                                 outline=PURPLE + (200,), width=2)
        c.alpha_composite(ov)
        d = ImageDraw.Draw(c)
        for i, (label, value) in enumerate(pairs):
            cx = x + (i % cols) * (cell_w + gap) + cell_w / 2
            cy = y + (i // cols) * (cell_h + gap)
            vf = fit_font(value, "display", cell_w - 30, int(size * 1.1), 22)
            neon_text(c, (cx, cy + cell_h * 0.42), value, vf, glow_color=MAGENTA, radius=12, anchor="mm")
            d.text((cx, cy + cell_h * 0.78), label.upper(), font=font("bold", int(size * 0.62)),
                   fill=LILAC + (255,), anchor="mm")
    return rows * cell_h + (rows - 1) * gap, draw


def fan_block(games, cover_w):
    cover_h = int(cover_w * 1.5)
    angles = {0: 0, 1: 12, 2: -12}
    order = [1, 2, 0] if len(games) == 3 else list(range(len(games)))  # #1 game on top
    h = int(cover_h * 1.12)

    def draw(c, x, y, w, align):
        cx = x + w / 2
        offsets = {0: 0, 1: -cover_w * 0.62, 2: cover_w * 0.62}
        for i in order:
            pic = rounded(art(games[i], "cover").resize((cover_w, cover_h), Image.LANCZOS), 18)
            frame = Image.new("RGBA", (cover_w + 60, cover_h + 60), (0, 0, 0, 0))
            fd = ImageDraw.Draw(frame)
            fd.rounded_rectangle([26, 26, cover_w + 33, cover_h + 33], 22,
                                 fill=(MAGENTA if i == 0 else PURPLE) + (255,))
            frame = glow(frame, 26, 1.2)
            frame.alpha_composite(pic, (30, 30))
            rot = frame.rotate(angles.get(i, 0), resample=Image.BICUBIC, expand=True)
            px = cx + offsets.get(i, 0) - rot.width / 2
            py = y + (h - rot.height) / 2 + (0 if i == 0 else cover_h * 0.05)
            c.alpha_composite(rot, (int(px), int(py)))
    return h, draw


def bars_block(values, labels, width, height):
    peak = max(values) or 1
    top_i = values.index(max(values))
    n = len(values)
    gap = width * 0.025
    bw = (width - gap * (n - 1)) / n
    label_h = int(height * 0.14)

    def draw(c, x, y, w, align):
        x0 = x + (w - width) / 2
        layer = Image.new("RGBA", c.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        for i, v in enumerate(values):
            bh = max(6, (height - label_h - 10) * v / peak)
            bx = x0 + i * (bw + gap)
            by = y + height - label_h - bh
            col = MAGENTA + (255,) if i == top_i else PURPLE + (150,)
            ld.rounded_rectangle([bx, by, bx + bw, y + height - label_h], int(bw * 0.25), fill=col)
        c.alpha_composite(glow(layer, 18, 1.4))
        c.alpha_composite(layer)
        d = ImageDraw.Draw(c)
        lf = font("bold", int(label_h * 0.8))
        for i, lab in enumerate(labels):
            d.text((x0 + i * (bw + gap) + bw / 2, y + height - label_h / 2), lab, font=lf,
                   fill=(WHITE if i == top_i else LILAC) + (255,), anchor="mm")
    return height, draw


def moon_block(size):
    def draw(c, x, y, w, align):
        cx, cy, r = x + w / 2, y + size / 2, size * 0.36
        layer = Image.new("RGBA", c.size, (0, 0, 0, 0))
        mask = Image.new("L", c.size, 0)
        md = ImageDraw.Draw(mask)
        md.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
        md.ellipse([cx - r * 0.45, cy - r * 1.15, cx + r * 1.45, cy + r * 0.75], fill=0)
        layer.paste(Image.new("RGBA", c.size, (240, 200, 255, 255)), (0, 0), mask)
        c.alpha_composite(glow(layer.copy(), size * 0.25, 1.6))
        c.alpha_composite(layer)
        d = ImageDraw.Draw(c)
        for dx, dy, s in [(0.42, -0.30, 9), (0.30, 0.18, 6), (-0.48, 0.34, 7), (0.55, 0.05, 4)]:
            sx, sy = cx + dx * size, cy + dy * size
            d.polygon([(sx, sy - s * 2), (sx + s * 0.5, sy), (sx, sy + s * 2), (sx - s * 0.5, sy)], fill=WHITE + (230,))
            d.polygon([(sx - s * 2, sy), (sx, sy - s * 0.5), (sx + s * 2, sy), (sx, sy + s * 0.5)], fill=WHITE + (230,))
    return size, draw


def streak_block(days, width, dot):
    n = max(1, min(days, 40))
    per_row = 10
    gap = dot * 0.45
    rows = (n + per_row - 1) // per_row
    h = int(rows * dot + (rows - 1) * gap)

    def draw(c, x, y, w, align):
        cols = min(n, per_row)
        x0 = x + (w - (cols * dot + (cols - 1) * gap)) / 2
        layer = Image.new("RGBA", c.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        for i in range(n):
            px = x0 + (i % per_row) * (dot + gap)
            py = y + (i // per_row) * (dot + gap)
            ld.rounded_rectangle([px, py, px + dot, py + dot], int(dot * 0.3), fill=CYAN + (255,))
        c.alpha_composite(glow(layer, dot * 0.6, 1.5))
        c.alpha_composite(layer)
    return h, draw


def visual_block(v, story, width):
    if not v:
        return None
    if v["type"] == "fan":
        return fan_block(v["games"], 300 if story else 190)
    if v["type"] == "bars":
        return bars_block(v["values"], v["labels"], min(width, 860 if story else 700), 420 if story else 230)
    if v["type"] == "moon":
        return moon_block(380 if story else 220)
    if v["type"] == "streak":
        return streak_block(v["days"], width, 62 if story else 38)
    return None


def stack(canvas, blocks, x, y_top, y_bottom, width, align, gap):
    total = sum(h for h, _ in blocks) + gap * (len(blocks) - 1)
    y = y_top + max(0, (y_bottom - y_top - total) / 2)
    for h, draw in blocks:
        draw(canvas, x, int(y), width, align)
        y += h + gap


# ---- Cards -----------------------------------------------------------------------
def _header_footer(c, fmt, ctx):
    w, h = c.size
    logo = make_logo(96 if fmt == "story" else 64)
    if fmt == "story":
        c.alpha_composite(logo, ((w - logo.width) // 2, 90))
        top = 90 + logo.height + 40
    else:
        c.alpha_composite(logo, (56, 50))
        tag = f"{ctx.get('label', ctx['year'])} WRAPPED".upper()
        d = ImageDraw.Draw(c)
        d.text((w - 56, 50 + logo.height / 2), tag, font=font("display_mid", 30),
               fill=LILAC + (255,), anchor="rm")
        top = 50 + logo.height + 20
    who = (ctx.get("player") or "").strip()
    label = str(ctx.get("label", ctx["year"])).upper()
    foot = f"{who.upper()}'S {label} GAMING WRAPPED" if who else f"MY {label} GAMING WRAPPED"
    fy = h - (90 if fmt == "story" else 52)
    d = ImageDraw.Draw(c)
    spaced(d, (w / 2, fy - 18), foot, font("bold", 30 if fmt == "story" else 24), WHITE + (215,), 5)
    return top, fy - 40


def render(slide, fmt, ctx):
    """slide: dict with kicker, big, sub, game, list, stats. Returns an RGB image."""
    w, h = FORMATS[fmt]
    color = slide.get("color", PURPLE)
    c = background(w, h, slide.get("bg_game") or slide.get("game"), seed=hash(slide.get("id", "")) & 0xFFFF)
    top, bottom = _header_footer(c, fmt, ctx)
    story = fmt == "story"
    game, items, stats = slide.get("game"), slide.get("list"), slide.get("stats")

    if not story and game and not items:
        # Post with art: picture on the left, text on the right
        pw = 380
        ph = int(pw * 1.5)
        pic_block = art_block(game, (pw, ph), color)
        pic_block[1](c, 70, int((top + bottom - ph) / 2), pw, "left")
        tx, tw = 70 + pw + 50, w - (70 + pw + 50) - 60
        blocks = [kicker_block(slide["kicker"], 30)]
        if slide.get("big"):
            blocks.append(big_block(slide["big"], tw, 96, color))
        if slide.get("sub"):
            blocks.append(sub_block(slide["sub"], tw, 34, max_lines=6))
        if stats:
            blocks.append(stats_block(stats, tw, 30))
        stack(c, blocks, tx, top, bottom, tw, "left", 22)
        return c.convert("RGB")

    width = w - (150 if story else 140)
    x = (w - width) // 2
    blocks = [kicker_block(slide["kicker"], 44 if story else 32)]
    if game and not items:
        size = (500, 750) if not stats else (380, 570)
        blocks.append(art_block(game, size, color))
    vb = visual_block(slide.get("visual"), story, width)
    if vb:
        blocks.append(vb)
    if slide.get("big"):
        blocks.append(big_block(slide["big"], width, 170 if story else 110, color))
    if slide.get("sub"):
        blocks.append(sub_block(slide["sub"], width, 46 if story else 34, max_lines=4 if story else 3))
    if items:
        blocks.append(list_block(items, width, 300 if story else 190, 46 if story else 32))
    if stats:
        blocks.append(stats_block(stats, width, 48 if story else 34))
    stack(c, blocks, x, top, bottom, width, "center", 34 if story else 18)
    return c.convert("RGB")


def to_png(img):
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def zip_cards(images):
    """images: list of (filename, PIL image) -> zip bytes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, img in images:
            z.writestr(name, to_png(img))
    return buf.getvalue()


def zip_bytes(files):
    """files: list of (filename, png bytes) -> zip bytes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for name, data in files:
            z.writestr(name, data)
    return buf.getvalue()
