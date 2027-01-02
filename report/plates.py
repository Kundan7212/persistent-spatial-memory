"""The large drawings, as SVG, for the paper and for the report. They draw what they are given.

One unit is one point (1/72 inch) in the paper: 516 across both columns, 252 in one. Colours tell
the parts of the method apart, and in the charts the systems, never both in one drawing.
"""

from math import hypot

from letters import wide_of
from scene import BIN, GONE, INK, KEPT, NOW, RED, YELLOW, Scene, shades, shape, tint

FULL, COLUMN = 516, 252
SOFT, PALE, LINE, PAPER = "#5b6880", "#98a3b8", "#dbe2ec", "#f6f8fc"
A, B, OTHER = "#d62728", "#1e50e6", "#66718a"
SEE, KEEP, LOOK, MATCH, EXPLAIN, ANSWER = (
    "#0f8b8d",
    "#6d4bc4",
    "#d2691e",
    "#0b5cad",
    "#3f4fc9",
    "#15803d",
)
FONT = "'Segoe UI','Open Sans',Arial,sans-serif"


# -- small parts -----------------------------------------------------------------------------


def say(x, y, words, size=7.0, fill=INK, anchor="start", weight=400, more=""):
    heavy = f' font-weight="{weight}"' if weight != 400 else ""
    return (
        f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" '
        f'fill="{fill}"{heavy} {more}>{words}</text>'
    )


def rows(x, y, words, size=7.0, step=None, **more):
    """Text over several lines, parted by |."""
    step = step or size * 1.27
    return "".join(say(x, y + i * step, w, size, **more) for i, w in enumerate(words.split("|")))


def rect(x, y, wide, high, fill="white", stroke="none", r=0.0, more=""):
    return (
        f'<rect x="{x:.2f}" y="{y:.2f}" width="{wide:.2f}" height="{high:.2f}" rx="{r}" '
        f'fill="{fill}" stroke="{stroke}" {more}/>'
    )


def way(points, stroke=SOFT, wide=1.0, more=""):
    path = "L".join(f"{x:.2f} {y:.2f}" for x, y in points)
    return f'<path d="M{path}" stroke="{stroke}" stroke-width="{wide}" fill="none" {more}/>'


def dot(x, y, r, fill, more=""):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{fill}" {more}/>'


def photo(x, y, wide, high, data, more="", stroke="white", r=2.0):
    """A picture with a thin frame."""
    size = f'x="{x:.2f}" y="{y:.2f}" width="{wide:.2f}" height="{high:.2f}"'
    frame = rect(x, y, wide, high, "none", stroke, r, 'stroke-width=".8"') if stroke else ""
    return f'<image {size} href="{data}" preserveAspectRatio="xMidYMid slice" {more}/>{frame}'


def flow(*points, color=SOFT, wide=1.3, size=4.4, turn=4.0, more=""):
    """An arrow along the points, with round corners."""
    path = f"M{points[0][0]:.2f} {points[0][1]:.2f}"
    for (x0, y0), (x1, y1), (x2, y2) in zip(points, points[1:], points[2:], strict=False):
        a, b = hypot(x1 - x0, y1 - y0), hypot(x2 - x1, y2 - y1)
        r = min(turn, a / 2, b / 2)
        path += (
            f"L{x1 - r * (x1 - x0) / a:.2f} {y1 - r * (y1 - y0) / a:.2f}"
            f"Q{x1:.2f} {y1:.2f} {x1 + r * (x2 - x1) / b:.2f} {y1 + r * (y2 - y1) / b:.2f}"
        )
    (x0, y0), (x1, y1) = points[-2:]
    long = hypot(x1 - x0, y1 - y0)
    dx, dy = (x1 - x0) / long, (y1 - y0) / long
    path += f"L{x1 - 0.8 * size * dx:.2f} {y1 - 0.8 * size * dy:.2f}"
    tip = [
        (x1, y1),
        (x1 - size * dx - 0.56 * size * dy, y1 - size * dy + 0.56 * size * dx),
        (x1 - size * dx + 0.56 * size * dy, y1 - size * dy - 0.56 * size * dx),
    ]
    line = f'stroke="{color}" stroke-width="{wide}" fill="none" stroke-linecap="round" {more}'
    return f'<path d="{path}" {line}/>{shape(tip, color)}'


def panel(x, y, wide, high, color, number, title, note=""):
    """One part of the method: a card with its number and name."""
    out = [rect(x + 1.2, y + 1.8, wide, high, "#0f172a", r=6, more='opacity=".07"')]
    out.append(
        rect(x, y, wide, high, tint(color, 0.955), tint(color, 0.45), 6, 'stroke-width=".9"')
    )
    at = x + 8
    if number:
        out += [dot(x + 12.5, y + 12, 6.4, color)]
        out.append(say(x + 12.5, y + 14.9, number, 8.2, "white", "middle", 700))
        at = x + 22.5
    out.append(say(at, y + 15, title, 8.8, INK, weight=700))
    if note:
        out.append(say(at + wide_of(title, 8.8, 700) + 4, y + 15, note, 6.6, SOFT))
    return "".join(out)


def chip(x, y, words, fill, size=7.0, ink="white", pad=4.5, anchor="start"):
    wide = wide_of(words, size, 600) + 2 * pad
    x = {"start": x, "middle": x - wide / 2, "end": x - wide}[anchor]
    high = size * 1.55
    return rect(x, y - high / 2, wide, high, fill, r=high / 2) + say(
        x + wide / 2, y + size * 0.35, words, size, ink, "middle", 600
    )


def meter(x, y, wide, share, limit, color, high=4.2):
    """How sure an answer is, against the least that an answer needs."""
    return (
        rect(x, y, wide, high, "#e3e8f1", r=high / 2)
        + rect(x, y, max(wide * share, high), high, color, r=high / 2)
        + way([(x + wide * limit, y - 2), (x + wide * limit, y + high + 2)], INK, 0.9)
    )


def svg(parts, wide, high, width="100%"):
    body = parts if isinstance(parts, str) else "".join(parts)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide:g} {high:g}" '
        f'width="{width}" font-family="{FONT}">{shades(BIN, RED, YELLOW)}{body}</svg>'
    )


# -- the example room ------------------------------------------------------------------------

ROOM, TURN = (0.62, 0.55, 4.72, 4.75), -24


def middle(p):
    return [(a + b) / 2 for a, b in zip(p["low"], p["high"], strict=True)]


def room_of(moment, left, top, wide, name, letters, size=8.4, high=1.15):
    """The places of one moment as the memory holds them, with what the camera sees."""
    s = Scene(ROOM, left, top, wide, TURN).floor()
    s.view(moment["eye"][:2], moment["ahead"], moment["half_width"], high, name=name)
    places, at = moment["places"], [middle(p) for p in moment["places"]]
    # A thing seen again at its old place is drawn once, as it is now.
    again = {
        i
        for i, a in enumerate(at)
        if any((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 < 0.04 for b in at[i + 1 :])
    }
    order = sorted(
        (i for i in range(len(places)) if i not in again), key=lambda i: -s.far(*at[i][:2])
    )
    drawn = False
    for i in order:
        p = places[i]
        if not drawn and s.far(*at[i][:2]) < s.far(*moment["eye"][:2]):
            s.camera()
            drawn = True
        color = RED if p["is"] == "bin" and p["high"][2] < 0.52 else None
        s.thing(p["is"], p["low"], p["high"], p["state"], color)
    if not drawn:
        s.camera()
    for i in order:
        if i in letters:
            letter, *shift = letters[i]
            p = places[i]
            color = {"A": A, "B": B}.get(letter, OTHER)
            s.badge(p["low"], p["high"], letter, color, size, 0.0, *shift)
    return s


def state_marks(x, y, size=6.8, gap=10.0):
    """The three states of a place, side by side."""
    out = []
    for color, words, dash in (
        (NOW, "in view now", ""),
        (KEPT, "remembered", 'stroke-dasharray="2.2 1.6"'),
        (GONE, "seen empty", 'stroke-dasharray="2.2 1.6"'),
    ):
        mark = f'<ellipse cx="{x + 5:.2f}" cy="{y - 2.3:.2f}" rx="5" ry="3" fill="{color}" '
        out.append(f'{mark}fill-opacity=".22" stroke="{color}" stroke-width=".9" {dash}/>')
        out.append(say(x + 12.5, y, words, size))
        x += 12.5 + wide_of(words, size) + gap
    return "".join(out)


# -- figure 1 --------------------------------------------------------------------------------


def opening(first, moments, pictures, asked, limit, numbers, gap_words):
    """One question asked twice: what the camera sees, what is remembered, what is answered.

    `pictures`: one per moment. `asked`: for the two later moments, rows of (question, answer,
    confidence as a share). `numbers`: rows of (large number, words). `gap_words`: how much later
    the third moment is."""
    wide, gap, high = 166.0, 9.0, 165.0
    heads = (
        ("Visit 1", "A bin, A, stands beside a rack."),
        ("Visit 2", "A bin, B, comes into view."),
        (gap_words, "A bin stands where A stood."),
    )
    letters = (
        {0: ("A",), 2: ("C",), 3: ("E",), 4: ("D",)},
        {0: ("A",), 2: ("C",), 4: ("D",), 6: ("E",), 7: ("B",)},
        {2: ("C",), 4: ("D",), 6: ("E",), 7: ("B",), 8: ("A",)},
    )
    out = []
    for n, moment in enumerate((first, *moments)):
        x = n * (wide + gap)
        out.append(rect(x, 0, wide, high, PAPER, LINE, 6, 'stroke-width=".8"'))
        title, words = heads[n]
        out.append(chip(x + 6, 11.5, title, INK, 7.2))
        out.append(say(x + 6 + wide_of(title, 7.2, 600) + 14, 14.1, words, 7.1))
        s = room_of(moment, x + 3, 37, wide - 10, f"see{n}", letters[n], 8.8)
        out.append(s.drawn())
        out.append(photo(x + wide - 49, 23, 44, 33, pictures[n], stroke=INK, r=1.5))
        out.append(rect(x + wide - 49, 23, 11, 8, INK, r=1.5) + eye_mark(x + wide - 45.5, 27))
        if not n:
            out.append(state_marks(x + 7, 154.5, 6.6, 6.5))
    for n, found in enumerate(asked, 1):
        x = n * (wide + gap)
        for i, (question, answer, sure) in enumerate(found):
            y, known = 141.5 + 13.5 * i, answer != "unknown"
            out.append(say(x + 7, y + 2.5, question, 7.2))
            out.append(meter(x + 62, y - 2.1, 33, sure, limit, MATCH if known else PALE))
            out.append(say(x + 99, y + 2.5, f"{100 * sure:.0f}%", 7.2))
            out.append(chip(x + wide - 5, y, answer, ANSWER if known else SOFT, 7.2, anchor="end"))
    # The numbers of the final test, each as wide as its words need.
    top, tall, x = high + 7, 38, 0.0
    needs = [
        18 + wide_of(big, 17, 700) + max(wide_of(w, 6.6) for w in words.split("|"))
        for big, words in numbers
    ]
    spare = (FULL - 7 * (len(numbers) - 1) - sum(needs)) / len(numbers)
    for (big, words), need in zip(numbers, needs, strict=True):
        out.append(rect(x, top, need + spare, tall, tint(MATCH, 0.93), r=5))
        out.append(rect(x, top, 2.6, tall, MATCH, r=1.3))
        out.append(say(x + 8, top + 25, big, 17, tint(MATCH, -0.15), weight=700))
        out.append(rows(x + 12 + wide_of(big, 17, 700), top + 11.5, words, 6.6, 8.7))
        x += need + spare + 7
    return svg(out, FULL, top + tall + 0.5)


# -- figure 2 --------------------------------------------------------------------------------


def eye_mark(x, y):
    """A small camera."""
    return (
        rect(x - 2.6, y - 2, 5, 4, "white", r=0.8)
        + shape([(x + 2.4, y), (x + 4.6, y - 1.7), (x + 4.6, y + 1.7)], "white")
        + dot(x, y, 1.1, INK)
    )


def film(x, y, pictures, visits, wide=43, high=32):
    """The pictures of all visits in the order of time, and where they stop for a question."""
    out, at, gate = [], x, 0.0
    for title, names, known in visits:
        start = at
        for name in names:
            pale = "" if known else 'opacity=".28"'
            frame = "white" if known else "none"
            out.append(photo(at, y, wide, high, pictures[name], pale, frame))
            at += wide + 2
        out.append(way([(start, y - 3.2), (at - 2, y - 3.2)], PALE, 1.1))
        out.append(say(start, y - 6.4, title, 6.9, SOFT))
        at += 7
        if known:
            gate = at + 1
        if known and title == "visit 2":
            at += 13
    return "".join(out), gate


def lock(x, y, color=INK):
    return (
        f'<path d="M{x - 2.4} {y - 1}v-2.6a2.4 2.4 0 0 1 4.8 0v2.6" fill="none" '
        f'stroke="{color}" stroke-width="1.3"/>' + rect(x - 4, y - 1, 8, 6.6, color, r=1.4)
    )


def surface(x, y, first, scale=44, size=0.95):
    """The real surface points of bin A, in their own colours, a little from the side."""
    low = first["places"][first["a"]]["low"]
    s = Scene((0, 0, 1, 1), 0, 0, 100, turn=66, tilt=14)
    s.k, s.at = scale, (x, y)
    found = sorted(
        zip(first["surface"], first["colors"], strict=True), key=lambda p: -s.far(*p[0][:2])
    )
    out = []
    for p, color in found:
        a, b = s.spot(p[0] - low[0], p[1] - low[1], p[2])
        out.append(dot(a, b, size, tint(color, 0.12)))
    return "".join(out)


def small_bars(x, y, values, colors, wide, high):
    """A histogram without an axis; the root, so that small shares can be seen."""
    step, most = wide / len(values), max(values)
    out = [way([(x, y + high), (x + wide, y + high)], PALE, 0.6)]
    for i, v in enumerate(values):
        tall = high * (v / most) ** 0.5
        if tall > 0.4:
            out.append(rect(x + i * step, y + high - tall, step * 0.86, tall, colors[i]))
    return "".join(out)


def odds_bars(x, y, found, scale=5.6, step=11.5):
    """Log-odds of B with the bins of visit 1."""
    zero, out = x + 14 + 3.7 * scale, []
    for i, (name, value) in enumerate(found):
        at = y + i * step
        out.append(rect(x, at, 8.6, 8.6, A if name == "A" else OTHER, r=2.2))
        out.append(say(x + 4.3, at + 6.8, name, 6.9, "white", "middle", 700))
        long = abs(value) * scale
        color = MATCH if value > 0 else PALE
        out.append(rect(zero if value > 0 else zero - long, at + 0.8, long, 7, color, r=1.2))
        words = f"{value:+.1f}".replace("-", "−")
        out.append(say(max(zero, zero + value * scale) + 3, at + 6.8, words, 6.9, weight=600))
    foot = y + len(found) * step
    out.append(way([(zero, y - 2), (zero, foot - 1)], INK, 0.7))
    return "".join(out)


STORIES = (("C moved", 2), ("D moved", 4), ("A moved", 0))
STAGE = (0.95, 0.66, 4.80, 3.40)  # the part of the room in which the three bins stand


def story(moment, left, top, wide, moved, size=6.6, seen=True):
    """One explanation: which bin of visit 1 is taken to be B now.

    `seen`: a bin has been boxed at A's old place. If it is not A, it needs a story of its own."""
    s, places = Scene(STAGE, left, top, wide, TURN).floor(step=0.95), moment["places"]
    show = {0: "now" if seen and moved else "remembered", 2: "remembered", 4: "remembered"}
    show |= {7: "now", moved: "empty"}
    for i in sorted(show, key=lambda i: -s.far(*middle(places[i])[:2])):
        s.thing("bin", places[i]["low"], places[i]["high"], show[i])
    end = middle(places[7])
    s.arc(middle(places[moved])[:2], (end[0] - 0.12, end[1] + 0.12), MATCH, 0.7, 1.5)
    for i, letter, *shift in ((0, "A"), (2, "C"), (4, "D"), (7, "B", 0.0, 1.35 * size)):
        color = {"A": A, "B": B}.get(letter, OTHER)
        low, high = places[i]["low"], places[i]["high"]
        lift = -1.5 * size if letter == "B" else 0.0
        s.badge(low, high, letter, color, size, lift, shift[1] if shift else 0.0)
    return s


def ray(x, y, wide, high):
    """The line of sight through an old place to the wall behind it, and where to write."""
    floor, wall = y + high, x + wide
    eye = (x + 7, y + 7)
    out = [way([(x, floor), (wall, floor)], PALE, 1.0)]
    out.append(rect(wall - 3, y - 2, 3, high + 2, tint(SOFT, 0.2)))
    at, tall = x + wide * 0.50, high * 0.62
    line = f'fill="white" stroke="{GONE}" stroke-width="1" stroke-dasharray="2.6 1.8"'
    out.append(
        f'<path d="M{at} {floor - tall}v{tall - 1}a8 2.6 0 0 0 16 0v-{tall - 1}a8 2.6 0 0 0 -16 0" '
        f'{line}/><ellipse cx="{at + 8}" cy="{floor - tall}" rx="8" ry="2.6" {line}/>'
    )
    for down in (0.42, 0.62, 0.82):
        end = (wall - 3, y + high * down)
        out.append(way([eye, end], LOOK, 0.9, 'opacity=".85"'))
        out.append(dot(*end, 1.6, LOOK))
    out.append(rect(eye[0] - 6, eye[1] - 4.4, 11, 8.8, INK, r=2))
    out.append(dot(*eye, 2.3, "#f2b632"))
    a, b = at + 17.5, floor + 6
    half = (wall - 3.4 - a) / 2
    out.append(flow((a + half + 14, b), (wall - 3.4, b), color=SOFT, wide=0.8, size=3))
    out.append(flow((a + half - 14, b), (a, b), color=SOFT, wide=0.8, size=3))
    return "".join(out), (a + half, b)


CUES = {"looks": SEE, "size": "#3aa0c9", "place": KEEP, "empty": LOOK}
SUMS = (  # what each of the three sums weighs, as in psm.memory.identity.FEATURES
    ("same visit", ("place",) * 4 + ("looks",)),
    ("still there", ("place",) * 4 + ("looks",) + ("size",) * 2),
    ("moved", ("looks",) + ("size",) * 2 + ("place",) * 2 + ("empty",)),
)


def architecture(pictures, first, moment, found, shares, answers, colors, bins):
    """The whole system in one drawing.

    `found`: (letter, log-odds) for B. `shares`: weights of the three explanations. `answers`:
    (question, answer, confidence). `colors`, `bins`: the 29 colours and their shares in A."""
    out, note = [], {"size": 6.8, "step": 8.7, "fill": SOFT}
    # 1: the stream and the gate.
    out.append(rect(0, 0, FULL, 60, "#eef2f8", r=6))
    out += [dot(12.5, 13, 6.4, INK), say(12.5, 15.9, "1", 8.2, "white", "middle", 700)]
    out.append(say(22.5, 16, "Posed RGB-D", 8.8, INK, weight=700))
    out.append(
        rows(8, 30, "colour, depth, camera|pose, calibration, time,|and a detector’s boxes", **note)
    )
    visits = (
        ("visit 1", ("time_1", "time_2", "time_3"), True),
        ("visit 2", ("time_4", "time_5", "time_6"), True),
        ("later: not yet seen", ("time_7", "time_8"), False),
    )
    strip, gate = film(104, 22, pictures, visits)
    out.append(strip)
    out.append(rect(gate + 0.5, 8, 3.4, 48, INK, r=1.7))
    out.append(chip(gate + 4, 8, "time of the question, t", INK, 6.8, anchor="end"))
    out.append(dot(gate + 57.5, 38, 9, "white", 'opacity=".92"') + lock(gate + 57.5, 37))

    # 2: see.
    y, high = 74, 124
    out.append(panel(0, y, 114, high, SEE, "2", "See", "one picture at a time"))
    out.append(photo(8, y + 22, 43, 34, pictures["see_color"]))
    out.append(photo(8, y + 59, 43, 34, pictures["see_depth"]))
    out.append(rows(8, y + 104, "colour, depth|inside a box", **note))
    out.append(flow((53, y + 57.5), (61, y + 57.5), color=SEE))
    out.append(surface(93, y + 56, first, 55))
    out.append(say(82.5, y + 69, "surface in metres", 6.6, SOFT, "middle"))
    out.append(small_bars(64, y + 74, bins, colors, 40, 17))
    out.append(say(82.5, y + 100, "29 colour shares", 6.6, SOFT, "middle"))
    out.append(say(82.5, y + 112.7, "size, picture ID", 6.6, SOFT, "middle"))

    # 3: remember.
    x = 128
    out.append(panel(x, y, 196, high, KEEP, "3", "Remember places", "over all visits"))
    letters = {0: ("A",), 2: ("C",), 4: ("D",), 6: ("E",), 7: ("B",)}
    s = room_of(moment, x + 5, y + 39, 134, "keep", letters, 7.8)
    out.append(s.drawn())
    cx, cy = x + 142, y + 24
    px, py = s.spot(*middle(moment["places"][7])[:2], 0.40)
    out.append(way([(px + 9, py), (cx + 6, cy + 58)], KEEP, 0.9, 'stroke-dasharray="2 1.6"'))
    out.append(rect(cx, cy, 47, 59, "white", tint(KEEP, 0.55), 4, 'stroke-width=".8"'))
    out.append(say(cx + 23.5, cy + 10, "One place", 6.9, INK, "middle", 700))
    for i, word in enumerate(("surface", "colours", "size", "picture IDs")):
        at = cy + 20.5 + 10.6 * i
        out.append(dot(cx + 5.5, at - 0.2, 1.4, KEEP) + say(cx + 9.5, at + 2.2, word, 6.8))
    out.append(state_marks(x + 9, y + high - 6.5, 6.8, 9))

    # 4: compare.
    x = 338
    out.append(panel(x, y, 178, high, MATCH, "4", "Compare", "in the evidence space"))
    for i, (name, cues) in enumerate(SUMS):
        at = y + 31 + 18.5 * i
        out.append(
            rect(x + 7, at - 6.5, 89, 15.5, "white", tint(MATCH, 0.6), 4, 'stroke-width=".8"')
        )
        out.append(say(x + 11, at + 3.6, name, 6.8, INK, weight=600))
        for k, cue in enumerate(cues):
            out.append(rect(x + 50 + 6.3 * k, at - 2, 5.2, 6.4, CUES[cue], r=1.2))
    at = x + 8
    for cue, color in CUES.items():
        out.append(rect(at, y + 85, 5.2, 5.2, color, r=1.2) + say(at + 7, y + 90, cue, 6.6, SOFT))
        at += 11.5 + wide_of(cue, 6.6)
    out.append(
        rows(
            x + 7,
            y + 102.5,
            "18 cues in three sums: do two places|show one object, and how?",
            **note,
        )
    )
    out.append(flow((x + 98, y + 50), (x + 107, y + 50), color=MATCH))
    out.append(say(x + 112, y + 29, "log-odds of B with", 6.8, SOFT))
    out.append(odds_bars(x + 112, y + 35, found))
    out.append(say(x + 142, y + 90, "C leads: its old", 6.6, SOFT, "middle"))
    out.append(say(x + 142, y + 98, "place is empty", 6.6, SOFT, "middle"))

    # 5: look again.
    y2, high2 = 216, 114
    out.append(panel(0, y2, 146, high2, LOOK, "5", "Look again", "through old places"))
    drawing, (a, b) = ray(9, y2 + 27, 128, 42)
    out.append(drawing)
    out.append(say(a, b + 2.4, "≥ 10 cm", 6.6, SOFT, "middle"))
    out.append(
        rows(
            8,
            y2 + 88.5,
            "Empty only if two pictures look through it.|Hidden, out of view or not boxed: the|"
            "place stays remembered.",
            **note,
        )
    )

    # 6: explain.
    x = 160
    out.append(panel(x, y2, 202, high2, EXPLAIN, "6", "Explain", "up to 100 stories at once"))
    for i, ((title, moved), share) in enumerate(zip(STORIES, shares, strict=True)):
        left = x + 6 + 64.5 * i
        out.append(rect(left, y2 + 22, 61, 70, "white", tint(EXPLAIN, 0.7), 4, 'stroke-width=".7"'))
        out.append(story(moment, left + 1.5, y2 + 39, 58, moved, 6.6).drawn())
        out.append(say(left + 5, y2 + 87, title, 6.8, SOFT))
        out.append(say(left + 57, y2 + 87, share, 7.6, INK, "end", 700))
    words = "Each sorts places into objects; the weights add up to 1."
    out.append(say(x + 101, y2 + 105, words, 6.8, SOFT, "middle"))

    # 7: answer.
    x = 376
    out.append(panel(x, y2, 140, high2, ANSWER, "7", "Answer", "or “unknown”"))
    for i, (question, answer, sure) in enumerate(answers):
        at = y2 + 32 + 17 * i
        out.append(say(x + 8, at + 2.4, question, 7))
        out.append(chip(x + 134, at, f"{answer}, {100 * sure:.0f}%", ANSWER, 6.9, anchor="end"))
    out.append(
        rows(
            x + 8,
            y2 + 88.5,
            "with the pictures that prove it, a reason,|and for places also their state;|"
            "not sure enough: “unknown”",
            **note,
        )
    )

    # How the parts hang together.
    out.append(flow((57, 60), (57, 74), color=INK))
    out.append(flow((114, 136), (128, 136), color=INK))
    out.append(flow((324, 136), (338, 136), color=INK))
    out.append(flow((137, 198), (137, 216), color=INK))
    out.append(flow((146, 229), (153, 229), (153, 208.5), (345, 208.5), (345, 198), color=LOOK))
    words = "seen empty: “still there” is ruled out, “moved” gets likelier"
    out.append(say(249, 205.6, words, 6.8, tint(LOOK, -0.25), "middle"))
    out.append(flow((355, 198), (355, 216), color=INK))
    out.append(flow((362, 273), (376, 273), color=INK))

    # Below: what was learned, and who reads the truth.
    y3, dash = 341, 'stroke-width=".9" stroke-dasharray="3 2"'
    out.append(rect(0, y3, 338, 20, "white", PALE, 5, dash))
    words = "Learned once in development rooms, then frozen:"
    out.append(say(8, y3 + 12.8, words, 7, weight=600))
    at = 11 + wide_of(words, 7, 600)
    out.append(say(at, y3 + 12.8, "25 matching numbers, confidence curves, threshold", 7, SOFT))
    out.append(rect(350, y3, 166, 20, "white", PALE, 5, dash))
    out.append(say(358, y3 + 12.8, "Scorer:", 7, weight=600))
    out.append(say(385, y3 + 12.8, "reads the truth after all answers", 7, SOFT))
    return svg(out, FULL, y3 + 21)
