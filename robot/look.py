"""How the pictures and clips of showcase/ look: fonts, colours, header, cards, chips.

Only drawing. Nothing here knows a question or an answer; what is written on a page comes from the
scripts that use it (show.py, decide.py, matching.py, report/film.py, report/animate.py).
"""

from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

FINE = 2  # drawn this much larger, then made smaller
INK, SOFT, FAINT, RED = (17, 31, 53), (88, 103, 126), (226, 233, 242), (214, 39, 40)
NAVY, BLUE, SKY = (9, 32, 66), (23, 88, 166), (150, 196, 246)  # header from left to right; its text
WASH, CARD, EDGE, LINE = (236, 242, 249), (255, 255, 255), (214, 224, 237), (232, 238, 245)
GREEN, AMBER, GREY = (22, 128, 90), (190, 110, 0), (138, 149, 166)
ROUND, HEAD = 12, 56  # the corners of a card; the height of the header
FACES = {  # the first one that is installed
    "plain": ("segoeui.ttf", "DejaVuSans.ttf"),
    "half": ("seguisb.ttf", "DejaVuSans-Bold.ttf"),
    "bold": ("segoeuib.ttf", "DejaVuSans-Bold.ttf"),
}


@lru_cache(512)
def font(size, face="plain"):
    for name in FACES[face]:
        try:
            return ImageFont.truetype(name, round(FINE * size))
        except OSError:
            continue
    return ImageFont.load_default(FINE * size)


def mix(a, b, share):
    """A colour between two: 0 is the first, 1 the second."""
    return tuple(round(x + (y - x) * share) for x, y in zip(a, b, strict=True))


@lru_cache(64)
def corners(wide, high, radius):
    """A mask with round corners, for a picture of this size."""
    mask = Image.new("L", (4 * wide, 4 * high), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 4 * wide - 1, 4 * high - 1], 4 * radius, fill=255)
    return mask.resize((wide, high), Image.Resampling.LANCZOS)


@lru_cache(8)
def slope(wide, high, left=NAVY, right=BLUE):
    """The header: from dark to light, with a few pale rings that run off to the right."""
    band = Image.new("RGB", (256, 1))
    for x in range(256):
        band.putpixel((x, 0), mix(left, right, (x / 255) ** 1.15))
    band = band.resize((wide, high), Image.Resampling.BICUBIC)
    rings = Image.new("L", (wide, high), 0)
    pen, middle = ImageDraw.Draw(rings), (wide - 0.9 * high, 1.1 * high)
    for k in range(1, 9):
        r = 0.55 * high * k
        pen.ellipse(
            [middle[0] - r, middle[1] - r, middle[0] + r, middle[1] + r],
            outline=max(4, 30 - 3 * k),
            width=max(1, min(4, high // 46)),
        )
    return Image.composite(Image.new("RGB", (wide, high), "white"), band, rings)


@lru_cache(32)
def plain(wide, high, head, cards, wash=WASH):
    """An empty page: header and cards with a soft shadow. `cards`: left, top, width, height."""
    page = Image.new("RGB", (FINE * wide, FINE * high), wash)
    if cards:
        shade = Image.new("L", page.size, 0)
        pen = ImageDraw.Draw(shade)
        for x, y, w, h in cards:
            pen.rounded_rectangle(
                [FINE * v for v in (x, y + 3, x + w, y + h + 3)], FINE * ROUND, fill=46
            )
        shade = shade.filter(ImageFilter.GaussianBlur(FINE * 6))
        page = Image.composite(Image.new("RGB", page.size, NAVY), page, shade)
        pen = ImageDraw.Draw(page)
        for x, y, w, h in cards:
            at = [FINE * v for v in (x, y, x + w, y + h)]
            pen.rounded_rectangle(at, FINE * ROUND, fill=CARD, outline=EDGE, width=FINE)
    if head:
        page.paste(slope(FINE * wide, FINE * head), (0, 0))
    return page


class Page:
    """A page to draw on. Sizes are those of the finished picture, whatever FINE is."""

    def __init__(self, wide, high, cards=(), head=HEAD):
        self.size = round(wide), round(high)
        cards = tuple(tuple(round(v, 1) for v in c) for c in cards)
        self.image = plain(*self.size, head, cards).copy()
        self.pen = ImageDraw.Draw(self.image)

    def title(self, words, note="", size=23, x=24):
        """What the page is about, in the header; `note` in a smaller size behind it."""
        y = HEAD / 2
        self.text(x, y, words, size, "white", "lm", "half")
        if note:
            self.text(x + self.long(words, size, "half") + 16, y + 2, note, 15, SKY, "lm")

    def long(self, words, size=15, face="plain"):
        """How wide these words get."""
        return font(size, face).getlength(words) / FINE

    def text(self, x, y, words, size=15, fill=INK, anchor="la", face="plain"):
        at = (FINE * x, FINE * y)
        self.pen.text(at, words, fill=fill, font=font(size, face), anchor=anchor)

    def head(self, x, y, words, fill=SOFT, anchor="la"):
        """The small heading of a card."""
        self.text(x, y, words, 13, fill, anchor, "half")

    def line(self, points, fill, width=2):
        points = [(FINE * x, FINE * y) for x, y in points]
        self.pen.line(points, fill=fill, width=max(1, round(FINE * width)), joint="curve")

    def box(self, at, radius=0, fill=None, outline=None, width=0):
        at = [FINE * v for v in at]
        if at[2] <= at[0] or at[3] <= at[1]:
            return
        style = {"fill": fill, "outline": outline, "width": round(FINE * width)}
        if radius:
            self.pen.rounded_rectangle(at, FINE * radius, **style)
        else:
            self.pen.rectangle(at, **style)

    def ring(self, x, y, radius, fill=None, outline=None, width=0):
        at = [FINE * v for v in (x - radius, y - radius, x + radius, y + radius)]
        self.pen.ellipse(at, fill=fill, outline=outline, width=round(FINE * width))

    def paste(self, picture, x, y, wide, high, radius=0):
        size = (round(FINE * wide), round(FINE * high))
        small = picture.convert("RGB").resize(size, Image.Resampling.LANCZOS)
        mask = corners(*size, round(FINE * radius)) if radius else None
        self.image.paste(small, (round(FINE * x), round(FINE * y)), mask)

    def veil(self, shape, fill, share, within=None):
        """A see-through polygon; `within`: left, top, right, bottom that it may not leave."""
        mask = Image.new("L", self.image.size, 0)
        points = [(FINE * x, FINE * y) for x, y in shape]
        ImageDraw.Draw(mask).polygon(points, fill=round(255 * share))
        if within:
            inside = Image.new("L", self.image.size, 0)
            ImageDraw.Draw(inside).rectangle([FINE * v for v in within], fill=255)
            mask = ImageChops.darker(mask, inside)
        self.image.paste(fill, (0, 0), mask)
        self.pen = ImageDraw.Draw(self.image)

    def glass(self, x, y, words, size=14, fill=NAVY, share=0.72, anchor="l"):
        """Words on a dark pill through which the picture can be seen."""
        wide, high = self.long(words, size, "half") + 1.3 * size, 1.75 * size
        x = x - wide if anchor == "r" else x
        at = (round(FINE * x), round(FINE * y))
        area = (round(FINE * wide), round(FINE * high))
        mask = corners(*area, round(FINE * high / 2)).point(lambda v: round(share * v))
        self.image.paste(fill, (*at, at[0] + area[0], at[1] + area[1]), mask)
        self.text(x + wide / 2, y + high / 2 - 0.04 * size, words, size, "white", "mm", "half")

    def tag(self, x, y, name, fill, high=20):
        """A name on the corner of a box."""
        wide = max(high, 10 + self.long(str(name), 0.68 * high, "bold"))
        self.box([x, y, x + wide, y + high], 0.25 * high, fill=fill)
        middle = (x + wide / 2, y + high / 2 - 0.02 * high)
        self.text(*middle, str(name), 0.68 * high, "white", "mm", "bold")

    def chip(self, x, y, words, fill, size=14, ink="white", anchor="l", high=None, edge=None):
        """Words on a coloured pill; returns how wide it is. `anchor` r: it ends at x."""
        high = high or 1.75 * size
        wide = self.long(words, size, "half") + 1.3 * size
        x = x - wide if anchor == "r" else x
        self.box([x, y, x + wide, y + high], high / 2, fill=fill, outline=edge, width=1)
        self.text(x + wide / 2, y + high / 2 - 0.04 * size, words, size, ink, "mm", "half")
        return wide

    def meter(self, x, y, wide, share, fill, high=10, mark=None):
        """A bar that is filled to `share`; `mark`: where a limit lies."""
        self.box([x, y, x + wide, y + high], high / 2, fill=FAINT)
        if share > 0:
            self.box([x, y, x + max(high, wide * share), y + high], high / 2, fill=fill)
        if mark is not None:
            at = x + wide * mark
            self.line([(at, y - 5), (at, y + high + 5)], INK, 2)

    def sign(self, x, y, good, size=18):
        """A tick or a cross on a coloured disc; x and y are its middle."""
        r, color = size / 2, GREEN if good else RED
        self.ring(x, y, r, fill=color)
        if good:
            points = [(-0.42, 0.04), (-0.12, 0.34), (0.44, -0.30)]
            self.line([(x + r * a, y + r * b) for a, b in points], "white", 0.13 * size)
        else:
            for s in (1, -1):
                self.line(
                    [(x - 0.34 * r, y - 0.34 * s * r), (x + 0.34 * r, y + 0.34 * s * r)],
                    "white",
                    0.13 * size,
                )

    def done(self, size=None):
        return self.image.resize(size or self.size, Image.Resampling.LANCZOS)
