"""Paste the real poster into the frame of an AI-generated cover so every
word and number is correct.

Usage: python3 social/fix_poster.py <cover.png> <slug> <out.png> x1,y1 x2,y2 x3,y3 x4,y4
Corners (in cover pixels) of the poster area inside the frame, in order:
top-left, top-right, bottom-right, bottom-left.
"""
import os, sys
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def coeffs(dst, src):
    # perspective coefficients mapping output (dst) -> input (src) for PIL
    a = []
    for (x, y), (u, v) in zip(dst, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    b = [c for p in src for c in p]
    return np.linalg.solve(np.array(a, float), np.array(b, float)).tolist()


def main(cover, slug, out, *corners):
    img = Image.open(cover).convert("RGB")
    quad = [tuple(float(v) for v in c.split(",")) for c in corners]
    # poster without the outer black frame of the framed render
    # a file path, a website poster (social/shop-posters/<slug>.png) or a repo render
    shop = os.path.join(ROOT, "social", "shop-posters", slug + ".png")
    src_path = slug if os.path.exists(slug) else shop if os.path.exists(shop) else \
        os.path.join(ROOT, "output", slug + "-frameless", "preview.jpg")
    poster = Image.open(src_path).convert("RGB")
    w, h = poster.size
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    warped = poster.transform(img.size, Image.PERSPECTIVE, coeffs(quad, src), Image.BICUBIC)
    mask = Image.new("L", img.size, 0)
    from PIL import ImageDraw
    ImageDraw.Draw(mask).polygon(quad, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.8))
    img.paste(warped, (0, 0), mask)
    img.save(out)
    print("wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
