"""Turns Wrapped slides into a vertical MP4 (1080x1920) for Reels, Shorts and Status."""
import os
import tempfile

from PIL import Image

import cards

W, H = cards.FORMATS["story"]


def _ease_out(t):
    return 1 - (1 - t) ** 3


def _frame(img, scale):
    """Zoom a 1080x1920 card around its centre."""
    if abs(scale - 1) < 1e-3:
        return img
    inv = 1 / scale
    cx, cy = W / 2, H / 2
    return img.transform((W, H), Image.AFFINE, (inv, 0, cx - cx * inv, 0, inv, cy - cy * inv),
                         resample=Image.BILINEAR)


def make_video(slides, ctx, seconds_per_slide=2.6, fps=30, fade=0.35, progress=None):
    """slides: Wrapped slide dicts in play order. Returns MP4 bytes."""
    import imageio_ffmpeg

    cards_img = []
    for i, sl in enumerate(slides):
        cards_img.append(cards.render(sl, "story", ctx))
        if progress:
            progress(0.35 * (i + 1) / len(slides), "Drawing slides…")

    per = int(seconds_per_slide * fps)
    nf = int(fade * fps)
    total = per * len(cards_img)

    def scale_at(k):
        t = k / per
        pop = 1.10 - 0.10 * _ease_out(min(1, t / 0.18))  # quick zoom-in punch
        return pop + 0.03 * t                              # then a slow push

    tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    tmp.close()
    writer = imageio_ffmpeg.write_frames(
        tmp.name, (W, H), fps=fps, codec="libx264", quality=None, macro_block_size=8, pix_fmt_out="yuv420p",
        output_params=["-crf", "21", "-preset", "veryfast", "-movflags", "+faststart"])
    writer.send(None)
    try:
        for i, img in enumerate(cards_img):
            for k in range(per):
                frame = _frame(img, scale_at(k))
                if i + 1 < len(cards_img) and k >= per - nf:
                    a = (k - (per - nf) + 1) / (nf + 1)
                    frame = Image.blend(frame, _frame(cards_img[i + 1], scale_at(0)), a)
                writer.send(frame.tobytes())
                if progress and k % 15 == 0:
                    progress(0.35 + 0.65 * (i * per + k) / total, "Making your video…")
        for _ in range(int(fps * 0.6)):  # hold the last card a moment
            writer.send(_frame(cards_img[-1], scale_at(per - 1)).tobytes())
    finally:
        writer.close()
    with open(tmp.name, "rb") as f:
        out = f.read()
    os.unlink(tmp.name)
    return out
