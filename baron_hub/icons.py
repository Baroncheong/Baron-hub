"""Baron Hub's logo and page icons, drawn with Pillow so no image files are
needed in the repo.

The logo is a purple rounded tile with a speed-gauge needle. Page icons are
simple coloured line drawings in the style of Windows 11 settings.

Run `python -m baron_hub.icons out.ico` to write the logo as a .ico file
(the build uses it for BaronHub.exe).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

LOGO_BG = "#7c5cff"
LOGO_ARC = "#c9bcff"
ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]

# Colour of each page's icon in the side menu.
PAGE_COLOURS = {
    "home": "#ff8a3d",
    "live": "#2fc6e8",
    "cleaner": "#3ccf7a",
    "launcher": "#ff5d6c",
    "startup": "#f5c13d",
    "settings": "#6aa0ff",
}
# Background of each mode's picture on the home page.
MODE_COLOURS = {"game": "#7c5cff", "study": "#2f8cff", "battery": "#25b36a"}
MODE_ICONS = {"game": "game", "study": "book", "battery": "battery"}

SS = 4  # supersampling factor for smooth edges


def logo(size: int) -> Image.Image:
    """The Baron Hub logo as a square RGBA image."""
    s = size * SS
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    u = s / 64  # design grid is 64x64
    d.rounded_rectangle((2 * u, 2 * u, 62 * u, 62 * u), radius=15 * u, fill=LOGO_BG)
    small = size <= 20
    width = max(1, round((7 if small else 6 if size <= 32 else 4) * u))
    if True:  # gauge arc (kept at 16 px too, so the title bar icon still reads as a gauge)
        box = (12 * u, 20 * u, 52 * u, 60 * u) if not small else (9 * u, 17 * u, 55 * u, 63 * u)
        d.arc(box, start=180, end=360, fill=LOGO_ARC, width=width)
        rad = (box[2] - box[0]) / 2
        for a in (180, 360):  # round caps
            x = 32 * u + rad * math.cos(math.radians(a))
            cy0 = (box[1] + box[3]) / 2
            d.ellipse((x - width / 2, cy0 - width / 2, x + width / 2, cy0 + width / 2), fill=LOGO_ARC)
    cx, cy = 32 * u, 40 * u
    tx, ty = 44 * u, 24 * u
    d.line((cx, cy, tx, ty), fill="white", width=width)
    r = width / 2
    d.ellipse((tx - r, ty - r, tx + r, ty + r), fill="white")
    hub = max(r, 5 * u)
    d.ellipse((cx - hub, cy - hub, cx + hub, cy + hub), fill="white")
    return img.resize((size, size), Image.LANCZOS)


def write_ico(path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    big = logo(256)
    big.save(path, format="ICO", sizes=[(n, n) for n in ICO_SIZES],
             append_images=[logo(n) for n in ICO_SIZES if n != 256])
    return path


# --------------------------------------------------------------------------
# Line icons on a 24x24 grid. Each is a list of strokes: ("line", points),
# ("circle", cx, cy, r) or ("arc", cx, cy, r, start, end).
# --------------------------------------------------------------------------
def _round_rect(x0, y0, x1, y1, r, steps=4):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(steps + 1):
            a = math.radians(a0 + 90 * i / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts + [pts[0]]


SHAPES: dict[str, list[tuple]] = {
    "home": [("line", [(3, 11), (12, 4), (21, 11)]), ("line", [(5.5, 9.5), (5.5, 20), (18.5, 20), (18.5, 9.5)]),
             ("line", [(10, 20), (10, 14), (14, 14), (14, 20)])],
    "live": [("line", [(3, 12), (7, 12), (10, 5), (14, 19), (17, 12), (21, 12)])],
    "cleaner": [("line", [(14, 3), (20, 9)]), ("line", [(17, 6), (10.5, 12.5)]),
                ("line", [(8, 11), (13, 16), (9, 21), (3, 21), (3, 15), (8, 11)]), ("line", [(6, 21), (8.5, 17)])],
    "launcher": [("line", [(13, 4.5), (19.5, 4.5), (19.5, 11), (11.5, 19), (5, 12.5), (13, 4.5)]),
                 ("circle", 15, 9, 1.6), ("line", [(7, 15), (3.5, 18.5)]), ("line", [(9, 17), (5.5, 20.5)])],
    "startup": [("circle", 12, 12, 9), ("line", [(12, 7), (12, 12), (15.5, 14)])],
    "settings": [("circle", 12, 12, 3)] + [
        ("line", [(12 + 6 * math.cos(math.radians(a)), 12 + 6 * math.sin(math.radians(a))),
                  (12 + 9.5 * math.cos(math.radians(a)), 12 + 9.5 * math.sin(math.radians(a)))])
        for a in range(0, 360, 45)] + [("circle", 12, 12, 6.5)],
    "game": [("line", _round_rect(2.5, 7, 21.5, 18, 4)), ("line", [(7.5, 10.5), (7.5, 14.5)]),
             ("line", [(5.5, 12.5), (9.5, 12.5)]), ("circle", 15.5, 11.5, 0.8), ("circle", 17.5, 14, 0.8)],
    "book": [("line", [(12, 6), (12, 20)]), ("line", [(12, 6), (8, 4.5), (3, 4.5), (3, 18.5), (8, 18.5), (12, 20)]),
             ("line", [(12, 6), (16, 4.5), (21, 4.5), (21, 18.5), (16, 18.5), (12, 20)])],
    "battery": [("line", _round_rect(2.5, 7.5, 18.5, 16.5, 2)), ("line", [(21, 10.5), (21, 13.5)]),
                ("line", [(11, 9), (8.5, 12), (12, 12), (9.5, 15)])],
    "folder": [("line", [(3, 6), (9, 6), (11, 8), (21, 8), (21, 19), (3, 19), (3, 6)])],
    "globe": [("circle", 12, 12, 9), ("line", [(3, 12), (21, 12)]), ("arc", 12, 12, 9, 0, 0)],
}


def icon(name: str, size: int, colour: str = "white", stroke: float = 2.0) -> Image.Image:
    """A line icon from SHAPES, `size` px square, in `colour`."""
    s = size * SS
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    u = s / 24
    w = max(1, round(stroke * u))
    r = w / 2

    def dot(x, y):
        d.ellipse((x - r, y - r, x + r, y + r), fill=colour)

    for shape in SHAPES[name]:
        kind = shape[0]
        if kind == "line":
            pts = [(x * u, y * u) for x, y in shape[1]]
            d.line(pts, fill=colour, width=w, joint="curve")
            dot(*pts[0])
            dot(*pts[-1])
        elif kind == "circle":
            _, cx, cy, rad = shape
            if rad < 1.5:  # a filled dot
                d.ellipse(((cx - rad) * u, (cy - rad) * u, (cx + rad) * u, (cy + rad) * u), fill=colour)
            else:
                d.ellipse(((cx - rad) * u, (cy - rad) * u, (cx + rad) * u, (cy + rad) * u), outline=colour, width=w)
        elif kind == "arc":  # meridian of the globe: an ellipse
            _, cx, cy, rad, _a, _b = shape
            d.ellipse(((cx - rad / 2.2) * u, (cy - rad) * u, (cx + rad / 2.2) * u, (cy + rad) * u), outline=colour, width=w)
    return img.resize((size, size), Image.LANCZOS)


def tile(name: str, width: int, height: int, bg: str, icon_size: int | None = None, radius: int = 8) -> Image.Image:
    """An icon centred on a coloured rounded tile (the pictures on mode cards)."""
    img = Image.new("RGBA", (width * SS, height * SS), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, width * SS - 1, height * SS - 1), radius=radius * SS, fill=bg)
    img = img.resize((width, height), Image.LANCZOS)
    n = icon_size or int(min(width, height) * 0.56)
    ic = icon(name, n, "white", stroke=1.7)
    img.alpha_composite(ic, ((width - n) // 2, (height - n) // 2))
    return img


if __name__ == "__main__":
    out = write_ico(sys.argv[1] if len(sys.argv) > 1 else "BaronHub.ico")
    print(out)
