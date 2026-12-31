"""Rooms in three dimensions, as SVG: bins, boxes, racks and cameras at their real places.

Everything is given in metres and drawn from one fixed direction without perspective, so sizes and
distances can be compared all over a drawing. The state of a place is told by how it is drawn:
solid on green is in view now, pale on blue is remembered, a dashed outline was seen empty.
"""

from colorsys import hls_to_rgb, rgb_to_hls
from itertools import product
from math import cos, hypot, radians, sin

INK = "#17233c"
NOW, KEPT, GONE = "#1f9d63", "#5b83e8", "#d9730d"
BIN, RED, YELLOW = "#2f5fe0", "#d83a3a", "#dcc52c"
SLAB, TILE = "#f3f6fb", "#dfe6f1"
LAMP = "#f2b632"


def tint(color, light):
    """The same hue, lighter (above 0, towards white) or darker (below 0, towards black)."""
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    h, v, s = rgb_to_hls(r, g, b)
    v = v + (1 - v) * light if light > 0 else v * (1 + light)
    return "#" + "".join(f"{round(255 * c):02x}" for c in hls_to_rgb(h, v, s))


def shape(points, fill, more=""):
    way = "L".join(f"{x:.2f} {y:.2f}" for x, y in points)
    return f'<path d="M{way}z" fill="{fill}" {more}/>'


def shades(*colors):
    """The colour runs that round things need. Once per drawing, before everything else."""
    out = []
    for color in colors:
        stops = ((0, 0.18), (0.28, 0.34), (0.62, 0.0), (1, -0.38))
        parts = "".join(
            f'<stop offset="{at}" stop-color="{tint(color, light)}"/>' for at, light in stops
        )
        out.append(f'<linearGradient id="round{color[1:]}">{parts}</linearGradient>')
    return f"<defs>{''.join(out)}</defs>"


class Scene:
    """A room seen from above and from the side. `room`: low x, low y, high x, high y."""

    def __init__(self, room, left, top, wide, turn=-24, tilt=36):
        self.room, a, b = room, radians(turn), radians(tilt)
        self.right, self.away = (cos(a), -sin(a)), (sin(a), cos(a))
        self.up, self.deep = cos(b), sin(b)
        self.k, self.at = 1.0, (0.0, 0.0)
        spots = [self.spot(x, y) for x, y in product(room[::2], room[1::2])]
        self.k = wide / (max(p[0] for p in spots) - min(p[0] for p in spots))
        spots = [self.spot(x, y) for x, y in product(room[::2], room[1::2])]
        self.at = (left - min(p[0] for p in spots), top - min(p[1] for p in spots))
        self.foot = top + max(p[1] for p in spots) - min(p[1] for p in spots)
        self.out = []

    def spot(self, x, y, z=0.0):
        """Where a point of the room is on the page."""
        far = x * self.away[0] + y * self.away[1]
        across = x * self.right[0] + y * self.right[1]
        return (
            self.at[0] + self.k * across,
            self.at[1] - self.k * (far * self.deep + z * self.up),
        )

    def far(self, x, y):
        return x * self.away[0] + y * self.away[1]

    # -- the room ------------------------------------------------------------------------------

    def floor(self, thick=0.09, step=0.5, slab=SLAB, tile=TILE):
        """A slab with tiles."""
        x0, y0, x1, y1 = self.room
        out = [self.block((x0, y0, -thick), (x1, y1, 0), slab, sides=("#cdd7e6", "#e2e8f2", slab))]
        for way in (0, 1):
            low, high = (x0, x1) if way == 0 else (y0, y1)
            n = round((high - low) / step)
            for i in range(1, n):
                v = low + (high - low) * i / n
                ends = ((v, y0), (v, y1)) if way == 0 else ((x0, v), (x1, v))
                (a, b), (c, d) = (self.spot(*e) for e in ends)
                out.append(
                    f'<path d="M{a:.2f} {b:.2f}L{c:.2f} {d:.2f}" stroke="{tile}" '
                    'stroke-width=".5"/>'
                )
        self.out += out
        return self

    def view(self, eye, ahead, half, high=1.15, color=LAMP, name="view"):
        """What a camera sees on the floor, and the camera on its stand."""
        (ex, ey), (ax, ay) = eye, ahead
        sides = [(ax - s * half * ay, ay + s * half * ax) for s in (1, -1)]
        x0, y0, x1, y1 = self.room
        reach = []
        for dx, dy in sides:
            most = [((x1 if dx > 0 else x0) - ex) / dx if dx else 99.0]
            most.append(((y1 if dy > 0 else y0) - ey) / dy if dy else 99.0)
            reach.append((ex + min(most) * dx, ey + min(most) * dy))
        corners = [
            c
            for c in product((x0, x1), (y0, y1))
            if all(
                s * ((c[0] - ex) * d[1] - (c[1] - ey) * d[0]) > 0
                for s, d in zip((1, -1), sides, strict=True)
            )
            and (c[0] - ex) * ax + (c[1] - ey) * ay > 0
        ]
        ground = [self.spot(*p) for p in (eye, reach[0], *corners, reach[1])]
        (a, b), (c, d) = (
            self.spot(ex, ey),
            self.spot(*(sum(v) / 2 for v in zip(*reach, strict=True))),
        )
        self.out.append(
            f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{a:.1f}" '
            f'y1="{b:.1f}" x2="{c:.1f}" y2="{d:.1f}"><stop offset="0" stop-color="{color}" '
            f'stop-opacity=".55"/><stop offset="1" stop-color="{color}" stop-opacity=".12"/>'
            "</linearGradient>"
        )
        self.out.append(shape(ground, f"url(#{name})"))
        self.camera_at = (eye, ahead, high)
        return self

    def camera(self):
        """The camera itself, drawn after the things behind it."""
        (ex, ey), (ax, ay), high = self.camera_at
        x, y = self.spot(ex, ey)
        px, py = self.spot(ex, ey, high)
        lens = self.spot(ex + 0.3 * ax, ey + 0.3 * ay, high)
        dx, dy = lens[0] - px, lens[1] - py
        long = hypot(dx, dy)
        dx, dy = dx / long, dy / long
        s = self.k
        cone = [
            (px + dx * 0.10 * s, py + dy * 0.10 * s),
            (px + dx * 0.24 * s - dy * 0.11 * s, py + dy * 0.24 * s + dx * 0.11 * s),
            (px + dx * 0.24 * s + dy * 0.11 * s, py + dy * 0.24 * s - dx * 0.11 * s),
        ]
        body = 0.15 * s
        self.out += [
            f'<ellipse cx="{x:.2f}" cy="{y:.2f}" rx="{0.13 * s:.2f}" '
            f'ry="{0.13 * s * self.deep:.2f}" fill="{INK}" opacity=".18"/>',
            f'<path d="M{x:.2f} {y:.2f}V{py:.2f}" stroke="{INK}" stroke-width="1.1"/>',
            shape(cone, tint(LAMP, -0.25)),
            f'<rect x="{px - body:.2f}" y="{py - 0.72 * body:.2f}" width="{2 * body:.2f}" '
            f'height="{1.44 * body:.2f}" rx="{0.35 * body:.2f}" fill="{INK}"/>',
            f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{0.42 * body:.2f}" fill="{LAMP}"/>',
        ]
        return self

    # -- the things ----------------------------------------------------------------------------

    def block(self, low, high, color, sides=None):
        """A box: the two sides that can be seen, and its top."""
        (x0, y0, z0), (x1, y1, z1) = low, high
        side_x = x0 if self.away[0] > 0 else x1
        side_y = y0 if self.away[1] > 0 else y1
        faces = (
            [(side_x, y0, z0), (side_x, y1, z0), (side_x, y1, z1), (side_x, y0, z1)],
            [(x0, side_y, z0), (x1, side_y, z0), (x1, side_y, z1), (x0, side_y, z1)],
            [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        )
        sides = sides or (tint(color, -0.22), color, tint(color, 0.30))
        return "".join(
            shape([self.spot(*p) for p in face], fill)
            for face, fill in zip(faces, sides, strict=True)
        )

    def ground(self, low, high, state, grow=0.10):
        """The mark on the floor that tells the state of a place."""
        x, y = (low[0] + high[0]) / 2, (low[1] + high[1]) / 2
        r = max(high[0] - low[0], high[1] - low[1]) / 2 + grow
        a, b = self.spot(x, y)
        color = {"now": NOW, "remembered": KEPT, "empty": GONE}[state]
        dash = "" if state == "now" else 'stroke-dasharray="2.6 1.8"'
        return (
            f'<ellipse cx="{a:.2f}" cy="{b:.2f}" rx="{self.k * r:.2f}" '
            f'ry="{self.k * r * self.deep:.2f}" fill="{color}" fill-opacity=".20" '
            f'stroke="{color}" stroke-width=".9" {dash}/>'
        )

    def bin(self, low, high, color=BIN, state="now", bands=True):
        """A round bin with dark rings, as in the rendered rooms."""
        x, y = (low[0] + high[0]) / 2, (low[1] + high[1]) / 2
        r = (high[0] - low[0] + high[1] - low[1]) / 4 * self.k
        flat = r * self.deep
        (a, foot), (_, top) = self.spot(x, y, max(low[2], 0)), self.spot(x, y, high[2])

        def ring(y0, y1):
            return (
                f"M{a - r:.2f} {y0:.2f}V{y1:.2f}A{r:.2f} {flat:.2f} 0 0 0 {a + r:.2f} {y1:.2f}"
                f"V{y0:.2f}A{r:.2f} {flat:.2f} 0 0 1 {a - r:.2f} {y0:.2f}z"
            )

        if state == "empty":
            line = f'fill="white" fill-opacity=".55" stroke="{GONE}" stroke-width="1"'
            line += ' stroke-dasharray="2.6 1.8"'
            return (
                f'<path d="{ring(top, foot)}" {line}/><ellipse cx="{a:.2f}" cy="{top:.2f}" '
                f'rx="{r:.2f}" ry="{flat:.2f}" {line}/>'
            )
        parts = [f'<path d="{ring(top, foot)}" fill="url(#round{color[1:]})"/>']
        if bands:
            high_ = (foot - top) / 5
            parts += [
                f'<path d="{ring(top + i * high_, top + (i + 1) * high_)}" '
                f'fill="{tint(color, -0.62)}" opacity=".82"/>'
                for i in (1, 3)
            ]
        parts.append(
            f'<ellipse cx="{a:.2f}" cy="{top:.2f}" rx="{r:.2f}" ry="{flat:.2f}" '
            f'fill="{tint(color, 0.42)}"/>'
        )
        pale = "" if state == "now" else ' opacity=".42"'
        return f"<g{pale}>{''.join(parts)}</g>"

    def rack(self, low, high, color=BIN, state="now", post=0.07):
        """Four posts and four shelves."""
        (x0, y0, _), (x1, y1, top) = low, high
        out = []
        posts = sorted(
            product((x0, x1 - post), (y0, y1 - post)), key=lambda p: -self.far(p[0], p[1])
        )
        dark = tint(color, -0.45)
        pillar = [self.block((x, y, 0), (x + post, y + post, top), dark) for x, y in posts]
        out += pillar[:3]
        for i in range(4):
            z = 0.10 + i * (top - 0.16) / 3
            out.append(self.block((x0, y0, z), (x1, y1, z + 0.05), color))
        out.append(pillar[3])
        pale = "" if state == "now" else ' opacity=".42"'
        return f"<g{pale}>{''.join(out)}</g>"

    def thing(self, kind, low, high, state="now", color=None):
        """One place with the mark of its state. Things further away must be drawn first."""
        base = self.ground(low, high, state, 0.06 if kind == "rack" else 0.10)
        if kind == "rack":
            drawn = self.rack(low, high, color or BIN, state)
        elif kind == "box":
            pale = "" if state == "now" else 'opacity=".42"'
            low = (low[0], low[1], 0)
            drawn = f"<g {pale}>{self.block(low, high, color or YELLOW)}</g>"
        else:
            drawn = self.bin(low, high, color or BIN, state)
        self.out.append(base + drawn)
        return self

    def arc(self, start, end, color, high=0.9, wide=1.6, more=""):
        """A curved arrow over the floor: this thing is taken to have moved there."""
        (a, b), (c, d) = self.spot(*start, 0.62), self.spot(*end, 0.62)
        x, y = (a + c) / 2, min(b, d) - self.k * high * self.up
        dx, dy = c - x, d - y
        long = hypot(dx, dy)
        dx, dy = dx / long, dy / long
        size = 4.6
        tip = [
            (c, d),
            (c - size * dx - 0.55 * size * dy, d - size * dy + 0.55 * size * dx),
            (c - size * dx + 0.55 * size * dy, d - size * dy - 0.55 * size * dx),
        ]
        stop = (c - 0.8 * size * dx, d - 0.8 * size * dy)
        self.out.append(
            f'<path d="M{a:.2f} {b:.2f}Q{x:.2f} {y:.2f} {stop[0]:.2f} {stop[1]:.2f}" '
            f'fill="none" stroke="{color}" stroke-width="{wide}" stroke-linecap="round" {more}/>'
            + shape(tip, color)
        )
        return self

    def badge(self, low, high, letter, color, size=8.4, lift=0.0, shift=0.0):
        """The name of a thing above it."""
        x, y = self.spot((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, high[2])
        x, y = x + shift, y - size * 0.95 - lift
        self.out.append(
            f'<rect x="{x - size / 2:.2f}" y="{y - size / 2:.2f}" width="{size}" '
            f'height="{size}" rx="{size * 0.26:.2f}" fill="{color}" stroke="white" '
            f'stroke-width=".7"/><text x="{x:.2f}" y="{y + size * 0.29:.2f}" '
            f'font-size="{size * 0.80:.2f}" font-weight="700" text-anchor="middle" '
            f'fill="white">{letter}</text>'
        )
        return self

    def drawn(self):
        return "".join(self.out)
