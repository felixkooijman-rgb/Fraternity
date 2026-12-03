"""TikTok photo slideshow in the Fraternity style.

Slide 1: retro football photo (e.g. from Pinterest) with white TikTok-style
text + black outline in the middle, ending in ">>".
Slides 2..n: Fraternity posters (output/<slug>-framed/preview.jpg) on a
light background.

Usage: python3 social/slideshow.py social/posts/<date>/plan.json
plan.json: {"posts": [{"time": "16:00", "id": "kerst", "cover": "covers/x.jpg",
            "text": "Voetbalposters voor kerst >>", "posters": ["<slug>", ...],
            "caption": "..."}]}
Cover paths are relative to the plan file. Missing cover -> placeholder slide.
Writes <date>/<time>-<id>/01.jpg, 02.jpg, ... and caption.txt
"""
import json, os, sys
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


def tiktok_text(img, text):
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 64)
    lines = wrap(d, text, font, W - 180)
    lh = 80
    y = H // 2 - len(lines) * lh // 2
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


def cover_slide(path, text, fallback_slug):
    if path and os.path.exists(path):
        img = ImageOps.fit(Image.open(path).convert("RGB"), (W, H), Image.LANCZOS)
    else:  # placeholder until a Pinterest photo is added
        p = Image.open(poster_path(fallback_slug)).convert("RGB")
        img = ImageOps.fit(p, (W, H)).filter(ImageFilter.GaussianBlur(18))
        ImageDraw.Draw(img).text((40, 40), "PLACEHOLDER - zet hier je Pinterest-foto",
                                 font=ImageFont.truetype(FONT, 30), fill="white",
                                 stroke_width=2, stroke_fill="black")
    tiktok_text(img, text)
    return img


def poster_slide(slug):
    img = Image.new("RGB", (W, H), BG)
    p = Image.open(poster_path(slug)).convert("RGB")
    ph = 1170
    pw = int(p.width * ph / p.height)
    p = p.resize((pw, ph), Image.LANCZOS)
    x, y = (W - pw) // 2, (H - ph) // 2
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((x + 10, y + 18, x + pw + 10, y + ph + 18), fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(16))
    img.paste(sh, (0, 0), sh)
    img.paste(p, (x, y))
    return img


def main(plan_path):
    base = os.path.dirname(os.path.abspath(plan_path))
    plan = json.load(open(plan_path))
    for post in plan["posts"]:
        out = os.path.join(base, f"{post['time'].replace(':', '')}-{post['id']}")
        os.makedirs(out, exist_ok=True)
        cover = os.path.join(base, post["cover"]) if post.get("cover") else None
        slides = [cover_slide(cover, post["text"], post["posters"][0])]
        slides += [poster_slide(s) for s in post["posters"]]
        for i, s in enumerate(slides, 1):
            s.save(os.path.join(out, f"{i:02d}.jpg"), quality=92)
        with open(os.path.join(out, "caption.txt"), "w") as f:
            f.write(post["caption"] + "\n")
        has = cover and os.path.exists(cover)
        print(os.path.relpath(out, ROOT), len(slides), "slides", "" if has else "(cover ontbreekt)")


if __name__ == "__main__":
    main(sys.argv[1])
