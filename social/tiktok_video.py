"""Render a 9:16 TikTok video (1080x1920) from a rendered poster.

Usage: python3 social/tiktok_video.py <slug-variant> "<HOOK LINE 1|LINE 2>" <out.mp4> [seconds]
The poster is taken from output/<slug-variant>/preview.jpg.
Timeline: hook text on top from frame 1, poster zooms in slowly,
last 3 s a call to action (fraternitysport.eu).
"""
import os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "poster/fonts/Anton-Regular.ttf")
SUB = os.path.join(ROOT, "poster/fonts/Oswald-Variable.ttf")
W, H, FPS = 1080, 1920, 30
BG = (14, 14, 14)


def text_block(draw, lines, font, y, fill=(255, 255, 255)):
    for line in lines:
        w = draw.textlength(line, font=font)
        draw.text(((W - w) / 2, y), line, font=font, fill=fill)
        y += font.size * 1.12
    return y


def fit_font(path, lines, max_w, start):
    size = start
    while size > 40:
        f = ImageFont.truetype(path, size)
        if all(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(l, font=f) <= max_w for l in lines):
            return f
        size -= 4
    return ImageFont.truetype(path, size)


def main(variant, hook, out, seconds=12):
    poster = Image.open(os.path.join(ROOT, "output", variant, "preview.jpg")).convert("RGB")
    lines = [l.strip().upper() for l in hook.split("|")]
    tmp = tempfile.mkdtemp()
    hook_font = fit_font(FONT, lines, W - 120, 96)

    # overlay layer (text) – same for every frame except CTA at the end
    def frame(t):
        img = Image.new("RGB", (W, H), BG)
        # poster: slow zoom 1.00 -> 1.08, centred in lower part
        z = 1.0 + 0.08 * (t / seconds)
        pw = int(820 * z)
        ph = int(pw * poster.height / poster.width)
        p = poster.resize((pw, ph), Image.LANCZOS)
        img.paste(p, ((W - pw) // 2, 520 + (int(820 * 1.5) - ph) // 2))
        d = ImageDraw.Draw(img)
        text_block(d, lines, hook_font, 120)
        if t >= seconds - 3:
            band = Image.new("RGB", (W, 260), (0, 0, 0))
            img.paste(band, (0, H - 260))
            f1 = ImageFont.truetype(FONT, 78)
            f2 = ImageFont.truetype(SUB, 44)
            text_block(d, ["NU TE KOOP"], f1, H - 240)
            text_block(d, ["fraternitysport.eu · link in bio"], f2, H - 140, (210, 210, 210))
        return img

    n = int(seconds * FPS)
    for i in range(n):
        frame(i / FPS).save(os.path.join(tmp, f"f{i:04d}.jpg"), quality=92)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i",
                    os.path.join(tmp, "f%04d.jpg"), "-f", "lavfi", "-i",
                    "anullsrc=channel_layout=stereo:sample_rate=44100", "-shortest",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                    "-c:a", "aac", "-movflags", "+faststart", out], check=True)
    subprocess.run(["rm", "-rf", tmp])
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 12)
