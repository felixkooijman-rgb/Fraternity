"""TikTok photo slideshow in the Fraternity style.

Slide 1: retro football photo (e.g. from Pinterest) with white TikTok-style
text + black outline in the middle, ending in ">>".
Slides 2..n: Fraternity posters with a white margin in a light-oak frame,
leaning against a sunny wall (social/mockup/room.png).

Usage: python3 social/slideshow.py social/posts/<date>/plan.json
plan.json: {"posts": [{"time": "16:00", "id": "kerst", "cover": "covers/x.jpg",
            "text": "Voetbalposters voor kerst >>", "posters": ["<slug>", ...],
            "caption": "..."}]}
Cover paths are relative to the plan file. Missing cover -> placeholder slide.
Writes <date>/<time>-<id>/01.jpg, 02.jpg, ... and caption.txt
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1350
FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
BG = (238, 235, 229)


def wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def tiktok_text(img, text, ypos=0.5):
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 64)
    lines = wrap(d, text, font, W - 180)
    lh = 80
    y = int(H * ypos) - len(lines) * lh // 2
    for line in lines:
        x = (W - d.textlength(line, font=font)) / 2
        d.text((x, y), line, font=font, fill="white", stroke_width=5, stroke_fill="black")
        y += lh


def poster_path(slug):
    for v in (f"{slug}-framed", slug):
        p = os.path.join(ROOT, "output", v, "preview.jpg")
        if os.path.exists(p):
            return p
    raise FileNotFoundError(slug)


def cover_slide(path, text, fallback_slug, ypos=0.5):
    if path and os.path.exists(path):
        img = ImageOps.fit(Image.open(path).convert("RGB"), (W, H), Image.LANCZOS)
    else:  # placeholder until a Pinterest photo is added
        p = Image.open(poster_path(fallback_slug)).convert("RGB")
        img = ImageOps.fit(p, (W, H)).filter(ImageFilter.GaussianBlur(18))
        ImageDraw.Draw(img).text((40, 40), "PLACEHOLDER - zet hier je Pinterest-foto",
                                 font=ImageFont.truetype(FONT, 30), fill="white",
                                 stroke_width=2, stroke_fill="black")
    tiktok_text(img, text, ypos)
    return img


ROOM = os.path.join(ROOT, "social", "mockup", "room.png")
# blank paper inside the light-oak frame of room.png (TL, TR, BR, BL), 896x1152 px
ROOM_QUAD = [(234, 281), (655, 279), (665, 930), (224, 930)]
MARGIN = 0.07  # white border around the poster, like the example


def frameless_path(slug):
    for v in (f"{slug}-frameless", slug):
        p = os.path.join(ROOT, "output", v, "preview.jpg")
        if os.path.exists(p):
            return p
    return poster_path(slug)


def poster_slide(slug):
    """Poster with a white margin in the oak frame, leaning against a sunny wall."""
    room = Image.open(ROOM).convert("RGB")
    sc = W / room.width
    room = room.resize((W, round(room.height * sc)), Image.LANCZOS)
    quad = [(x * sc, y * sc) for x, y in ROOM_QUAD]
    # paper: poster centred on white with a margin
    p = Image.open(frameless_path(slug)).convert("RGB")
    pw, ph = 1200, 1800
    paper = Image.new("RGB", (pw, ph), (250, 249, 246))
    inner = ImageOps.contain(p, (int(pw * (1 - 2 * MARGIN)), int(ph - pw * 2 * MARGIN)), Image.LANCZOS)
    paper.paste(inner, ((pw - inner.width) // 2, (ph - inner.height) // 2))
    src = [(0, 0), (pw, 0), (pw, ph), (0, ph)]
    warped = paper.transform(room.size, Image.PERSPECTIVE, _coeffs(quad, src), Image.BICUBIC)
    mask = Image.new("L", room.size, 0)
    ImageDraw.Draw(mask).polygon(quad, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.7))
    # keep the window shadows + warm light: multiply by the blank paper's lighting
    r = np.asarray(room, float)
    m = np.asarray(mask) > 128
    ref = np.percentile(r[m], 97, axis=0)
    light = np.clip(r / ref, 0, 1.03)
    lit = np.clip(np.asarray(warped, float) * light, 0, 255).astype("uint8")
    room.paste(Image.fromarray(lit), (0, 0), mask)
    return ImageOps.fit(room, (W, H), Image.LANCZOS, centering=(0.5, 0.4))


def _coeffs(dst, src):
    a = []
    for (x, y), (u, v) in zip(dst, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    b = [c for pt in src for c in pt]
    return np.linalg.solve(np.array(a, float), np.array(b, float)).tolist()


def main(plan_path):
    base = os.path.dirname(os.path.abspath(plan_path))
    plan = json.load(open(plan_path))
    for post in plan["posts"]:
        out = os.path.join(base, f"{post['time'].replace(':', '')}-{post['id']}")
        os.makedirs(out, exist_ok=True)
        c = post.get("cover") or ""
        if c.startswith("room:"):  # poster-in-room mockup as the cover photo
            cover = None
            first = poster_slide(c[5:])
            tiktok_text(first, post["text"], post.get("text_y", 0.5))
            slides = [first]
        else:
            cover = os.path.join(base, c) if c else None
            slides = [cover_slide(cover, post["text"], post["posters"][0], post.get("text_y", 0.5))]
        slides += [poster_slide(s) for s in post["posters"]]
        for i, s in enumerate(slides, 1):
            s.save(os.path.join(out, f"{i:02d}.jpg"), quality=92)
        with open(os.path.join(out, "caption.txt"), "w") as f:
            f.write(post["caption"] + "\n")
        has = c.startswith("room:") or (cover and os.path.exists(cover))
        print(os.path.relpath(out, ROOT), len(slides), "slides", "" if has else "(cover ontbreekt)")


if __name__ == "__main__":
    main(sys.argv[1])
