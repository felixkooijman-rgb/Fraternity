"""TikTok photo slideshow in the Fraternity style.

Slide 1: retro football photo (e.g. from Pinterest) with white TikTok-style
text + black outline in the middle, ending in ">>".
Slides 2..n: the website posters pasted into the oak frame of the room photo
(social/mockup/kamer.webp).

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


ROOM = os.path.join(ROOT, "social", "mockup", "kamer.webp")
# paper area inside the oak frame of kamer.webp (TL, TR, BR, BL), 1333x2000 px
ROOM_QUAD = [(343, 628), (1028, 614), (993, 1619), (306, 1539)]
ROOM_CROP = 250  # top of the 4:5 crop (1333x1666) so all slides match the covers
TINT = np.array([238, 232, 222]) / 255.0  # warm light on the paper
SHOP = os.path.join(ROOT, "social", "shop-posters")


def flat_path(slug):
    """Poster exactly as on the website (social/shop-posters/<slug>.png),
    else the repo render."""
    p = os.path.join(SHOP, slug + ".png")
    if os.path.exists(p):
        return p
    for v in (f"{slug}-frameless", slug):
        p = os.path.join(ROOT, "output", v, "preview.jpg")
        if os.path.exists(p):
            return p
    return poster_path(slug)


def poster_slide(slug):
    """Website poster pasted into the frame of the user's room photo."""
    room = Image.open(ROOM).convert("RGB")
    p = Image.open(flat_path(slug)).convert("RGB")
    if p.width / p.height < 0.70:  # narrower poster: small white paper edge, no stretching
        p = ImageOps.pad(p, (round(p.height * 0.70), p.height), color=(246, 245, 242))
    src = [(0, 0), (p.width, 0), (p.width, p.height), (0, p.height)]
    warped = p.transform(room.size, Image.PERSPECTIVE, _coeffs(ROOM_QUAD, src), Image.BICUBIC)
    mask = Image.new("L", room.size, 0)
    ImageDraw.Draw(mask).polygon(ROOM_QUAD, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.8))
    warped = warped.filter(ImageFilter.GaussianBlur(0.6))  # match the photo's softness
    w = np.asarray(warped, float) * TINT
    xs = np.linspace(0.93, 1.0, room.width)[None, :, None]  # left side a bit darker
    lit = Image.fromarray(np.clip(w * xs, 0, 255).astype("uint8"))
    room.paste(lit, (0, 0), mask)
    room = room.crop((0, ROOM_CROP, room.width, ROOM_CROP + room.width * 5 // 4))
    return room.resize((W, H), Image.LANCZOS)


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
        for old in os.listdir(out):  # no stale slides from an earlier run
            if old.endswith(".jpg"):
                os.remove(os.path.join(out, old))
        c = post.get("cover") or ""
        if c.startswith("room:"):  # poster-in-room mockup as the cover photo
            cover = None
            first = poster_slide(c[5:])
            tiktok_text(first, post["text"], post.get("text_y", 0.5))
            slides = [first]
        else:
            cover = os.path.join(base, c) if c else None
            slides = [cover_slide(cover, post["text"], post["posters"][0], post.get("text_y", 0.5))]
        for n, slug in enumerate(post["posters"], 1):
            sl = poster_slide(slug)
            if post.get("numbered", True):  # number on each poster so people can vote in the comments
                tiktok_text(sl, str(n), 0.1)
            slides.append(sl)
        for i, s in enumerate(slides, 1):
            s.save(os.path.join(out, f"{i:02d}.jpg"), quality=92)
        with open(os.path.join(out, "caption.txt"), "w") as f:
            f.write(post["caption"] + "\n")
        has = c.startswith("room:") or (cover and os.path.exists(cover))
        print(os.path.relpath(out, ROOT), len(slides), "slides", "" if has else "(cover ontbreekt)")


if __name__ == "__main__":
    main(sys.argv[1])
