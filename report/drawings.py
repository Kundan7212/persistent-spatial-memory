"""The drawings that explain the task and the method, as SVG. Like charts.py they read no file.

Blue is about who an object is, violet about where it is. The letters A and B have the colours of
their boxes in the pictures. None of these colours stands for a system here.
"""

from colorsys import hsv_to_rgb
from math import cos, exp, sin

from charts import GRID, INK, SOFT, WIDE, bold, svg, text_at

WHO, WHERE = ("#0b5cad", "#eef4fb"), ("#6d4bb8", "#f4f0fb")
RED, BLUE, OTHER = "#d62728", "#1e50e6", "#6b7280"  # the boxes A and B, and everything else
SEES, CAMERA, PALE, PAPER = "#fdf3d7", "#b45309", "#9ca3af", "#f5f7fa"
GOOD, BAD, WARM = ("#15803d", "#e9f6ec"), ("#c02626", "#fdecec"), ("#b45309", "#fdf5e6")
HUES, SATS, GREYS = 12, 2, 5  # the 29 colour bins, as in psm.perception
STATES = {"now": "in view now", "remembered": "remembered", "empty": "seen empty since"}
FILL = {"now": "#cfead6", "remembered": "#dbe6fa", "empty": "#fce8c8"}  # as in the robot's clips


def lines(x, y, words, size=9.5, anchor="start", fill=INK, step=12.5):
    """Text over several lines, parted by |."""
    parts = enumerate(words.split("|"))
    return [text_at(x, y + step * i, part, size, anchor, fill) for i, part in parts]


def picture(x, y, wide, high, data, more=""):
    """A photograph inside a drawing. build.py passes its content."""
    size = f'x="{x:.1f}" y="{y:.1f}" width="{wide:.1f}" height="{high:.1f}"'
    return f'<image {size} href="{data}" preserveAspectRatio="xMidYMid slice" {more}/>'


def rect(x, y, wide, high, fill="white", stroke="none", more=""):
    size = f'width="{wide:.1f}" height="{high:.1f}"'
    return f'<rect x="{x:.1f}" y="{y:.1f}" {size} fill="{fill}" stroke="{stroke}" {more}/>'


def line(points, stroke=SOFT, wide=1.4, more=""):
    way = "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    return f'<path d="M{way}" stroke="{stroke}" stroke-width="{wide}" fill="none" {more}/>'


def dot(x, y, r, fill):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}"/>'


def arrow(*points):
    """A line through the points with a head at the last one."""
    (x0, y0), (x1, y1) = points[-2:]
    long = max(abs(x1 - x0), abs(y1 - y0))
    dx, dy = 6 * (x1 - x0) / long, 6 * (y1 - y0) / long
    ends = [(x1 - dx + s * dy * 2 / 3, y1 - dy + s * dx * 2 / 3) for s in (1, -1)]
    return line(points) + line([ends[0], (x1, y1), ends[1]])


def signed(value):
    """'+1.2', '−0.3', and '0' for what counts for nothing."""
    return f"{value:+.1f}".replace("-", "−") if abs(value) >= 0.05 else "0"


def box(x, y, wide, high, colors, title, words, number=None, more=""):
    stroke, fill = colors
    out, at = [rect(x, y, wide, high, fill, stroke, f'rx="6" {more}')], x + 9
    if number:
        white = 'font-weight="600"'
        out += [dot(x + 16, y + 15, 8, stroke)]
        out += [text_at(x + 16, y + 18.6, number, 10, fill="white", extra=white)]
        at = x + 29
    out.append(bold(at, y + 19, title, 11.5))
    return out + lines(x + 9, y + 35, words)


def bin_at(x, y, wide=24, high=32, gone=False):
    """A blue bin as in the rendered rooms, or only its outline."""
    side = f"M{x} {y + 4}v{high - 8}a{wide / 2} 4 0 0 0 {wide} 0v-{high - 8}"
    lid = f'<ellipse cx="{x + wide / 2}" cy="{y + 4}" rx="{wide / 2}" ry="4"'
    if gone:
        look = f'fill="white" stroke="{SOFT}" stroke-dasharray="3 2"'
        return [f'<path d="{side}" {look}/>', f"{lid} {look}/>"]
    out = [f'<path d="{side}" fill="#2450c8"/>']
    for k in (1, 3):
        band = y + 4 + k * (high - 8) / 5
        down = (high - 8) / 5
        curve = (
            f"M{x} {band}v{down}a{wide / 2} 4 0 0 0 {wide} 0v-{down}a{wide / 2} 4 0 0 1 -{wide} 0"
        )
        out.append(f'<path d="{curve}" fill="#0f1f66"/>')
    return [*out, f'{lid} fill="#3f6be0"/>']


def camera(x, y):
    return f'<path d="M{x} {y - 6}l11 6l-11 6z" fill="{CAMERA}"/>'


def hard():
    """What makes the task hard, in five small pictures."""
    step, wide, parts = 134, 124, []
    for n, (title, words) in enumerate(
        (
            ("Look-alikes", "Two identical bins: which|one was here before?"),
            ("Out of sight", "Not in the picture does|not mean that it is gone."),
            ("Moved or removed", "The last known place|may be out of date."),
            ("Missed by the detector", "It stands in the picture,|but no box says so."),
            ("No look into the future", "An answer may use only|what was seen by then."),
        )
    ):
        x = step * n
        parts.append(rect(x, 0, wide, 62, PAPER, more='rx="6"'))
        parts += [bold(x, 77, title, 10.5), *lines(x, 90, words, 9.2, step=12)]
    parts += [*bin_at(32, 20), *bin_at(70, 20)]
    parts += [bold(x, 15, "A?", 11, "middle") for x in (44, 82)]
    x = step
    parts.append(f'<path d="M{x + 14} 46L{x + 66} 8V56z" fill="{SEES}"/>')
    parts += [
        camera(x + 9, 46),
        *bin_at(x + 88, 18, gone=True),
        bold(x + 100, 40, "?", 12, "middle"),
    ]
    x = 2 * step
    parts += [
        *bin_at(x + 16, 18, gone=True),
        *bin_at(x + 84, 18),
        arrow((x + 47, 36), (x + 77, 36)),
    ]
    x = 3 * step
    parts.append(rect(x + 22, 7, 80, 48, "white", SOFT))
    parts += [*bin_at(x + 32, 15), *bin_at(x + 68, 15)]
    parts.append(rect(x + 29, 11, 30, 39, "none", RED, 'stroke-width="2"'))
    x = 4 * step
    for i in range(6):
        known = i < 4
        at = x + 12 + 16 * i + (8 if not known else 0)
        fill, edge = (WHO[1], WHO[0]) if known else ("white", PALE)
        parts.append(rect(at, 22, 12, 18, fill, edge, 'rx="2"'))
        if not known:
            parts.append(line([(at + 2, 25), (at + 10, 37)], PALE, 1.2))
    parts.append(line([(x + 78, 12), (x + 78, 50)], INK, 3))
    return svg(parts, WIDE, 104)


def asked(questions):
    """Real questions with their pictures, and what the system gives back.

    `questions`: (question, two pictures, words under each, answer, how sure, rows of the card)."""
    step, wide, out = 223.5, 213, []
    for n, (question, pictures, below, answer, sure, rows) in enumerate(questions):
        x = step * n
        out.append(bold(x, 11, question, 11))
        for k, (data, words) in enumerate(zip(pictures, below, strict=True)):
            at = x + 108.5 * k
            out += [picture(at, 18, 104.5, 78, data), text_at(at, 107, words, 9, "start", SOFT)]
        out.append(arrow((x + wide / 2, 111), (x + wide / 2, 121)))
        out.append(rect(x, 123, wide, 60, WHO[1], WHO[0], 'rx="6"'))
        out.append(bold(x + 10, 142, answer, 14.5))
        out.append(text_at(x + wide - 10, 142, sure, 10, "end", SOFT))
        for k, (name, words) in enumerate(rows):
            out.append(text_at(x + 10, 158 + 13.5 * k, name, 9.2, "start", SOFT))
            out.append(text_at(x + 62, 158 + 13.5 * k, words, 9.2, "start"))
    return svg(out, WIDE, 184)


def road(stations):
    """The project in the order in which it was done: (title, words, section)."""
    wide, high, step, down, out = 150, 66, 170, 92, []
    for n, (title, words, section) in enumerate(stations):
        x, y = step * (n % 4), down * (n // 4)
        test = "test" in title
        edge, fill = WHO if test else (PALE, "white")
        out.append(rect(x, y, wide, high, fill, edge, 'rx="6"'))
        out += [dot(x + 15, y + 15, 8, WHO[0]), number(x + 15, y + 15, n + 1)]
        out.append(bold(x + 28, y + 19, title, 10.5))
        out.append(text_at(x + wide - 7, y + 18.5, section, 8.8, "end", SOFT))
        out += lines(x + 9, y + 35, words, 9.2, step=12)
        if n % 4 < 3 and n + 1 < len(stations):
            out.append(arrow((x + wide, y + high / 2), (x + step - 1, y + high / 2)))
    middle = high + (down - high) / 2
    way = [(3 * step + wide / 2, high), (3 * step + wide / 2, middle), (wide / 2, middle)]
    out.append(arrow(*way, (wide / 2, down - 1)))
    return svg(out, WIDE, down + high + 1)


def number(x, y, n):
    return text_at(x, y + 3.6, n, 10, fill="white", extra='font-weight="600"')


def rules(rows):
    """From what was found on real rooms to a rule, to a part of the method, to what it is worth.

    `rows`: four cells each, as (first line in bold, the rest)."""
    columns = ((0, 176, WARM), (190, 140, (INK, "#f9fafb")), (344, 156, WHO), (514, 146, GOOD))
    heads = ("Found on real rooms", "Rule for the design", "Part of the method", "What it is worth")
    out, high, step = [], 58, 66
    for (x, _, _), head in zip(columns, heads, strict=True):
        out.append(text_at(x, 9, head, 9.5, "start", SOFT))
    for n, cells in enumerate(rows):
        y = 15 + step * n
        for k, ((x, wide, (edge, fill)), (first, rest)) in enumerate(
            zip(columns, cells, strict=True)
        ):
            out.append(rect(x, y, wide, high, fill, edge, 'rx="6"'))
            out.append(bold(x + 9, y + 18, first, 11 if k in (0, 3) else 10.2))
            out += lines(x + 9, y + 32, rest, 9.2, step=12)
            if k:
                out.append(arrow((x - 13, y + high / 2), (x - 2, y + high / 2)))
    return svg(out, WIDE, 15 + step * len(rows) - 6)


def rooms(rows, heads):
    """Every room as a square: what it was used for. `rows`: (name, words, rooms per column)."""
    wide, left, step, size, gap = 330, 74, 88, 9.4, 2.2
    out, y = [], 24
    for k, (head, words) in enumerate(heads):
        x = left + step * k
        out += [bold(x, 9, head, 10), text_at(x, 20, words, 8.6, "start", SOFT)]
    for name, words, counts in rows:
        tall = 0
        for k, n in enumerate(counts):
            for i in range(n):
                x, at = left + step * k + (size + gap) * (i % 7), y + 6 + (size + gap) * (i // 7)
                fill, edge = ("white", SOFT) if k == 0 else (WHO[0], WHO[0])
                out.append(rect(x, at, size, size, fill, edge, 'rx="1.5"'))
            tall = max(tall, (n + 6) // 7)
            if n:
                x = left + step * k + (size + gap) * (n % 7 or 7) + 1
                at = y + 6 + (size + gap) * ((n + 6) // 7 - 1)
                if n % 7:
                    out.append(text_at(x, at + 8, n, 9, "start"))
        out += [bold(0, y + 14, name, 10), text_at(0, y + 26, words, 8.8, "start", SOFT)]
        y += max(30, 6 + (size + gap) * tall) + 4
        out.append(line([(0, y), (wide, y)], GRID, 1))
    return svg(out, wide, y + 2)


def outcomes():
    """The four things that can happen to a question. Only two of them are what one wants."""
    left, wide, out = 62, 130, []
    heads = ("The frames can settle it", "Nobody could know")
    cells = (
        (("Right", "or wrong"), "counts for accuracy", GOOD),
        (("Right by luck", "or wrong"), "an answer without proof", BAD),
        (("Needless “unknown”",), "too cautious", BAD),
        (("Correct “unknown”",), "the only honest reply", GOOD),
    )
    for k, head in enumerate(heads):
        out.append(bold(left + (wide + 8) * k, 10, head, 10))
    for i, name in enumerate(("It gives|an answer", "It says|“unknown”")):
        out += lines(0, 37 + 50 * i, name, 9.8, step=13)
    for i, (first, words, (edge, fill)) in enumerate(cells):
        x, y = left + (wide + 8) * (i % 2), 17 + 50 * (i // 2)
        out.append(rect(x, y, wide, 44, fill, edge, 'rx="6"'))
        out.append(bold(x + 10, y + 19, " ".join(first), 10.5))
        out.append(text_at(x + 10, y + 34, words, 9.2, "start", SOFT))
    return svg(out, 330, 113)


def film(pictures, visits, known):
    """The frames of all visits, the time of the question, and what comes later. Returns where the
    door stands. `visits`: the visit of every picture. `known`: how many come before the door."""
    out, x, door = [bold(0, 10, "Frames of all visits, in the order of time")], 0, 0
    for i, (data, visit) in enumerate(zip(pictures, visits, strict=True)):
        if i and visit != visits[i - 1]:
            x += 8
        if i == known:
            door, x = x + 5, x + 14
        if not i or visit != visits[i - 1]:
            out.append(text_at(x, 70, f"visit {visit}", 9.2, "start", SOFT))
        out.append(picture(x, 17, 56, 42, data, "" if i < known else 'opacity=".32"'))
        x += 60
    out.append(line([(door, 11), (door, 78)], INK, 3))
    out.append(bold(door + 7, 83, "Door: only frames up to the time of the question", 10))
    out += lines(
        x + 4, 28, "Later frames are on disk,|but never passed on", 9.2, fill=SOFT, step=12
    )
    out += lines(
        x + 4, 58, "Frame: colour, depth, pose,|calibration, boxes", 9.2, fill=SOFT, step=12
    )
    return out, door


def small_places(x, y):
    """A place as it is kept: some surface points, the shares of its colours, the frames."""
    out = [rect(x, y, 132, 46, "white", GRID, 'rx="3"')]
    for i in range(26):
        turn = i * 2.399963
        far = 14 * ((i + 0.5) / 26) ** 0.5
        out.append(
            dot(x + 21 + far * cos(turn) * 0.8, y + 23 + far * sin(turn) * 1.15, 1.3, WHO[0])
        )
    for i, high in enumerate((3, 20, 5, 2, 8, 4)):
        fill = ("#7d93d8", "#2450c8", "#7d93d8", "#777", "#555", "#999")[i]
        out.append(rect(x + 46 + 6 * i, y + 34 - high, 5, high, fill))
    out.append(text_at(x + 46, y + 43, "colours", 8, "start", SOFT))
    out += lines(x + 88, y + 14, "size|visit|frames", 8.4, fill=SOFT, step=12)
    return out


def small_odds(x, y, rows):
    """A few comparisons as bars: (letter, log-odds)."""
    out = [rect(x, y, 132, 46, "white", GRID, 'rx="3"')]
    zero, scale = x + 82, 11
    for i, (letter, odds) in enumerate(rows):
        at = y + 5 + 10 * i
        out.append(text_at(x + 7, at + 7, f"B = {letter}?", 8.4, "start"))
        long = scale * abs(odds)
        out.append(
            rect(zero if odds > 0 else zero - long, at, long, 7, WHO[0] if odds > 0 else PALE)
        )
        out.append(
            text_at(zero + max(long if odds > 0 else 0, 0) + 4, at + 7, signed(odds), 8.4, "start")
        )
    out.append(line([(zero, y + 3), (zero, y + 43)], SOFT, 1))
    return out


def small_links(x, y, shares):
    """Three explanations as links from earlier places (left) to later ones (right)."""
    out = [rect(x, y, 132, 46, "white", GRID, 'rx="3"')]
    for i, (share, links) in enumerate(shares):
        at = x + 9 + 42 * i
        for a, b in links:
            out.append(line([(at + 3, y + 8 + 10 * a), (at + 24, y + 8 + 10 * b)], WHO[0], 1.6))
        out += [dot(at + 3, y + 8 + 10 * k, 2.8, INK) for k in range(3)]
        out += [dot(at + 24, y + 8 + 10 * k, 2.8, INK) for k in (0, 1)]
        out.append(text_at(at + 13, y + 41, share, 8.4))
    return out


def small_ray(x, y):
    """A later picture whose depth ends behind the old place."""
    out = [rect(x, y, 132, 46, "white", GRID, 'rx="3"'), line([(x + 6, y + 38), (x + 126, y + 38)])]
    out.append(rect(x + 78, y + 14, 18, 24, FILL["empty"], INK, 'stroke-dasharray="3 2"'))
    hit = (x + 121, y + 30)
    out += [line([(x + 18, y + 12), hit], WHERE[0], 1.6), dot(*hit, 2.6, WHERE[0])]
    return [*out, line([(x + 122, y + 6), (x + 122, y + 38)], INK, 2), camera(x + 8, y + 12)]


def small_states(x, y):
    out = []
    for i, (state, name) in enumerate(STATES.items()):
        out += place(x, y + 16 * i, x + 15, y + 11 + 16 * i, state)
        out.append(text_at(x + 22, y + 9 + 16 * i, name, 9.2, "start"))
    return out


def architecture(pictures, odds, shares):
    """From the frames to the answer: what is kept, and what is worked out for each question.

    `pictures`: name -> content. `odds`: comparisons shown in the matching space. `shares`: three
    explanations with their weights."""
    wide, step, top, high, low, deep = 150, 170, 116, 122, 262, 108
    out, door = film([pictures[f"time_{i}"] for i in range(1, 9)], (1, 1, 1, 2, 2, 2, 2, 3), 6)
    for i, words in enumerate(
        ("One frame at a time", "Kept over all visits", "Worked out anew for every question")
    ):
        out.append(text_at(step * i, top - 7, words, 9.2, "start", SOFT, 'font-style="italic"'))
    who = (
        ("See", "the depth inside the box|gives the surface in metres|and 29 colour shares"),
        (
            "Places",
            "one object, at one spot, in|one visit: surface, colours,|size, and the frame IDs",
        ),
        (
            "Matching space",
            "log-odds for any two places:|still there, moved, or two|different things",
        ),
        (
            "Explanations",
            "up to 100 ways to sort all|places into objects; their|weights add up to 1",
        ),
    )
    for i, (title, words) in enumerate(who):
        out += box(step * i, top, wide, high, WHO, title, "", i + 1)
        out += lines(step * i + 9, top + 90, words, 9.2, step=12)
    out.append(picture(9, top + 29, 64, 46, pictures["see_color"]))
    out.append(picture(77, top + 29, 64, 46, pictures["see_depth"]))
    out += small_places(step + 9, top + 29)
    out += small_odds(2 * step + 9, top + 29, odds)
    out += small_links(3 * step + 9, top + 29, shares)
    for i, title in enumerate(("Look again", "Seen empty?", "State of a place")):
        out += box(step * i, low, wide, deep, WHERE, title, "", i + 5)
    out.append(picture(9, low + 29, 61, 46, pictures["kept_depth"]))
    out += lines(77, low + 39, "every 4th row|and column of|the depth", 9.2, step=12)
    out += lines(9, low + 89, "to look once more at|places seen earlier", 9.2, step=12)
    out += small_ray(step + 9, low + 29)
    out += lines(
        step + 9,
        low + 89,
        "did later depth pass through|the old place, in two frames?",
        9.2,
        step=12,
    )
    out += small_states(2 * step + 9, low + 31)
    out += lines(2 * step + 9, low + 89, "is told with every answer|about a location", 9.2, step=12)
    answer = (
        "same? the weight of the|explanations that say so|left or right? both places|"
        "with their errors|last seen? place and time|not sure enough: “unknown”"
    )
    out += box(3 * step, low, wide, deep, (INK, "#f9fafb"), "Answer", "", 8)
    out += lines(3 * step + 9, low + 36, answer, 9.2, step=13)
    out.append(arrow((door, 78), (door, 94), (112, 94), (112, top - 2)))
    for i in range(3):
        out.append(arrow((step * i + wide, top + 52), (step * (i + 1) - 1, top + 52)))
        out.append(arrow((step * i + wide, low + 52), (step * (i + 1) - 1, low + 52)))
    out.append(arrow((75, top + high), (75, low - 1)))
    out.append(arrow((step + 60, top + high), (step + 60, low - 1)))
    side, up = step + 100, 2 * step + 60
    out.append(arrow((side, low), (side, low - 12), (up, low - 12), (up, top + high + 1)))
    out.append(arrow((3 * step + 75, top + high), (3 * step + 75, low - 1)))
    foot, note, dash = low + deep + 14, (PALE, "white"), 'stroke-dasharray="4 3"'
    fitted = "the 25 matching weights, the confidence curves, the threshold"
    out += box(
        0, foot, 320, 42, note, "Fitted on development rooms, then frozen", fitted, more=dash
    )
    scorer = "reads the truth, gives nothing back"
    out += box(340, foot, 170, 42, note, "Scorer, afterwards", scorer, more=dash)
    out.append(arrow((585, low + deep), (585, foot + 21), (511, foot + 21)))
    return svg(out, WIDE, foot + 43)


def scaled(parts, x, y, k):
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({k})">{"".join(parts)}</g>'


def idea(photos, odds, shares):
    """The whole idea in one line, for the first page."""
    step, k, out = 137, 0.85, []
    unknown = [rect(0, 0, 132, 46, "white", GRID, 'rx="3"')]
    for x, wide, words, color in ((8, 50, "same", WHO[0]), (64, 60, "different", WHO[0])):
        unknown += [rect(x, 6, wide, 15, color, more='rx="7"')]
        unknown += [text_at(x + wide / 2, 17, words, 10, fill="white")]
    unknown += [rect(8, 26, 116, 15, OTHER, more='rx="7"')]
    unknown += [text_at(66, 37, "unknown", 10, fill="white")]
    seen = [picture(67 * k, 0, 64, 46, data) for k, data in enumerate(photos)]
    steps = (
        ("See", "a box and its depth|become a surface", seen),
        ("Remember", "one place per object|and visit", small_places(0, 0)),
        ("Compare", "odds that two places|show one object", small_odds(0, 0, odds)),
        ("Weigh", "up to 100 accounts of|what happened", small_links(0, 0, shares)),
        ("Answer", "with proof, or say|“unknown”", unknown),
    )
    for n, (title, words, parts) in enumerate(steps):
        x = step * n
        out += [scaled(parts, x, 0, k), bold(x, 54, title, 11), *lines(x, 67, words, 9.2, step=12)]
        if n:
            out.append(arrow((x - 21, 20), (x - 4, 20)))
    return svg(out, WIDE, 82)


def explanations(rows):
    """What an explanation is: earlier places on the left, later ones on the right, and a link
    where both show one object. `rows`: (title, links, weight before the look, weight after)."""
    step, out = 112, []
    high = {"A": 38, "C": 62, "D": 86}
    for n, (title, links, before, after) in enumerate(rows):
        x = step * n
        out.append(bold(x, 10, title, 10))
        out += [text_at(x, 23, "visit 1", 8.6, "start", SOFT)]
        out += [text_at(x + 86, 23, "visit 2", 8.6, "end", SOFT)]
        for a, b, kind in links:
            color = GOOD[0] if kind == "stayed" else WHO[0]
            y = 38 if b == "?" else 74
            out.append(line([(x + 15, high[a]), (x + 65, y)], color, 2))
        for letter, y in high.items():
            out += tag(x + 8, y, letter)
        out += [*tag(x + 72, 38, "?"), *tag(x + 72, 74, "B")]
        out.append(text_at(x, 111, "weight", 9, "start", SOFT))
        out.append(text_at(x + 34, 111, before, 10, "start", SOFT))
        out.append(text_at(x + 58, 111, "→", 10, "start", SOFT))
        out.append(bold(x + 71, 111, after, 11))
    out += [line([(0, 128), (16, 128)], WHO[0], 2), text_at(21, 131.5, "moved", 9, "start")]
    out += [line([(62, 128), (78, 128)], GOOD[0], 2), text_at(83, 131.5, "stayed", 9, "start")]
    out += [
        *tag(136, 128, "?"),
        text_at(147, 131.5, "the bin now standing where A stood", 9, "start"),
    ]
    return svg(out, 330, 136)


def side(gap, first, second, chance):
    """Left or right: two places along the x-axis of the room, each with its error, in metres."""
    foot, scale, middle, out = 64, 330, 112, [arrow((0, 64), (268, 64))]
    out.append(text_at(330, 67, "room’s x-axis", 9, "end", SOFT))
    for at, error, color, letter in ((0, first, RED, "A"), (gap, second, BLUE, "B")):
        x, way = middle + scale * at, []
        for i in range(-28, 29):
            v = i / 10
            way.append((x + scale * error * v, foot - 40 * exp(-v * v / 2)))
        area = "L".join(f"{a:.1f} {b:.1f}" for a, b in way)
        out.append(f'<path d="M{area}z" fill="{color}" fill-opacity=".16" stroke="{color}"/>')
        out += [line([(x, foot), (x, foot - 40)], color, 1, 'stroke-dasharray="2 2"')]
        out += tag(x, foot - 50, letter)
    sizes = f"{100 * gap:.0f} cm apart, errors {100 * first:.0f} and {100 * second:.0f} cm"
    strong = f'<tspan font-weight="600" font-size="10.5" fill="{INK}">{chance}</tspan>'
    out.append(text_at(0, 82, f"{sizes}: A is left of B with {strong}", 9.2, "start", SOFT))
    return svg(out, 330, 87)


def states(rows):
    """The three states of a place, what changes them, and how often the object was there.

    `rows`: (state, title, share there on real rooms, on synthetic ones), each (words, value)."""
    step, wide, out = 247, 166, []
    for n, (state, title, *shares) in enumerate(rows):
        x = step * n
        out.append(rect(x, 0, wide, 62, FILL[state], INK, 'rx="6" stroke-width="1"'))
        out.append(bold(x + 10, 17, title, 11.5))
        for k, (name, (words, value)) in enumerate(zip(("real", "synthetic"), shares, strict=True)):
            y = 26 + 16 * k
            out.append(text_at(x + 10, y + 9, name, 9.2, "start"))
            out.append(rect(x + 56, y, 60, 11, "white", more='rx="2"'))
            if value:
                out.append(rect(x + 56, y, 60 * value, 11, INK, more='rx="2"'))
            out.append(bold(x + 121, y + 9, words, 10))
    x = wide
    out += [
        arrow((x + 3, 22), (x + 78, 22)),
        *lines(x + 40, 9, "camera|looks away", 8.6, "middle", SOFT, 8.8),
    ]
    out += [
        arrow((x + 78, 44), (x + 3, 44)),
        *lines(x + 40, 55, "seen there|again", 8.6, "middle", SOFT, 9.5),
    ]
    x += step
    out += [arrow((x + 3, 32), (x + 78, 32))]
    out += lines(x + 40, 9, "two pictures|look through it", 8.6, "middle", SOFT, 9.5)
    return svg(out, WIDE, 68)


def chance(rows, way, limit):
    """From the weight of the explanations to an answer, for one question at two moments.

    `rows`: (when, share, box, doubt, together, calibrated, answer). `way`: points of the curve.
    `limit`: the threshold."""
    out, at = [], (150, 212, 268, 330, 398)
    heads = (
        "explanations|that agree",
        "box is in|its place",
        "doubt about|the place",
        "together",
        "after the|curve",
    )
    for x, head in zip(at, heads, strict=True):
        out += lines(x, 10, head, 8.8, "middle", SOFT, 10.5)
    for n, (when, *values, answer, given) in enumerate(rows):
        y = 32 + 40 * n
        out.append(rect(0, y, 488, 34, PAPER, more='rx="6"'))
        out += lines(9, y + 15, when, 9.4, step=12)
        for x, words, sign in zip(at, values, ("", "×", "×", "=", "→"), strict=True):
            strong = sign in ("=", "→")
            out.append((bold if strong else text_at)(x, y + 22, words, 11, "middle"))
            if sign:
                out.append(text_at(x - 31, y + 22, sign, 11, "middle", SOFT))
        color = WHO[0] if given else OTHER
        out.append(rect(425, y + 8, 58, 20, color, more='rx="10"'))
        out.append(text_at(454, y + 21.6, answer, 9.6, fill="white", extra='font-weight="600"'))
    left, top, size = 530, 5, 94
    x = lambda v: left + size * v  # noqa: E731
    y = lambda v: top + size * (1 - v)  # noqa: E731
    out.append(rect(left, top, size, size, "white", GRID))
    out.append(rect(left, top, size, size * (1 - limit), WHO[1]))
    out.append(line([(x(0), y(limit)), (x(1), y(limit))], WHO[0], 1, 'stroke-dasharray="3 2"'))
    out.append(line([(x(a), y(b)) for a, b in way], INK, 1.6))
    for _, _, _, _, together, calibrated, _, _ in rows:
        a, b = (int(v.rstrip("%")) / 100 for v in (together, calibrated))
        out.append(dot(x(a), y(b), 3.4, CAMERA))
    out.append(text_at(left + 5, top + 11, "answer", 8.6, "start", WHO[0]))
    out.append(text_at(left + size - 4, top + size - 5, "unknown", 8.6, "end", SOFT))
    out.append(text_at(left + size / 2, top + size + 11, "together", 8.6, fill=SOFT))
    out.append(text_at(left - 4, y(limit) + 3, f"{100 * limit:.0f}%", 8.6, "end", WHO[0]))
    out += lines(left + size + 5, top + 9, "after|the|curve", 8.6, "start", SOFT, 10)
    return svg(out, WIDE, 113)


def plan():
    """A real room from above, scanned in two visits. Drawn, as its pictures may not be shown."""
    out = [rect(0, 0, 216, 106, PAPER), rect(10, 7, 196, 92, "white", INK, 'stroke-width="2"')]
    for x, y, wide, high, words in ((18, 13, 64, 23, "bed"), (150, 13, 48, 16, "desk")):
        out += [rect(x, y, wide, high, FILL["now"], INK)]
        out += [text_at(x + wide / 2, y + high / 2 + 3, words, 9)]
    out += place(112, 66, 138, 87, "empty")
    out += [rect(164, 40, 26, 20, FILL["now"], INK), text_at(177, 53, "chair", 8.8)]
    out.append(arrow((139, 77), (177, 77), (177, 62)))
    way = "M24 78C58 84 78 76 88 60S106 33 132 31"
    out.append(f'<path d="{way}" fill="none" stroke="{CAMERA}" stroke-dasharray="4 3"/>')
    out += [camera(132, 31), text_at(18, 93, "path of the camera", 8.8, "start", CAMERA)]
    return svg(out, 216, 106)


def future(cases):
    """The same question, while everything after it is changed: (words, marks of later frames)."""
    step, out = 167, []
    for n, (words, marks) in enumerate(cases):
        x = step * n
        out.append(text_at(x, 10, words, 9.4, "start"))
        for i in range(4):
            out.append(rect(x + 15 * i, 17, 12, 17, WHO[1], WHO[0], 'rx="2"'))
        out.append(line([(x + 62, 13), (x + 62, 38)], INK, 2.6))
        for i, mark in enumerate(marks):
            dash = 'rx="2" stroke-dasharray="2 2"' if mark == "" else 'rx="2"'
            fill = {"": "white", "!": BAD[1]}.get(mark, "white")
            out.append(rect(x + 68 + 15 * i, 17, 12, 17, fill, PALE, dash))
            out.append(text_at(x + 74 + 15 * i, 29.5, mark, 9, fill=SOFT))
        out.append(rect(x, 42, 126, 17, GOOD[1], more='rx="8"'))
        out.append(text_at(x + 63, 54, "same answer, byte for byte", 9, fill=GOOD[0]))
    return svg(out, WIDE, 61)


def tag(x, y, letter):
    """The name of a thing on a small square, as in the pictures."""
    fill = {"A": RED, "B": BLUE}.get(letter, OTHER)
    white = 'font-weight="600"'
    square = rect(x - 6.5, y - 6.5, 13, 13, fill, more='rx="2"')
    return [square, text_at(x, y + 3.7, letter, 10, fill="white", extra=white)]


def place(x0, y0, x1, y1, state):
    """A place seen from above. Green: in view now. Blue: remembered. Crossed: seen empty."""
    dash = 'stroke-width="1.2"' + (' stroke-dasharray="3 2"' if state == "empty" else "")
    out = [rect(x0, y0, x1 - x0, y1 - y0, FILL[state], INK, dash)]
    if state == "empty":
        out += [line([(x0, y0), (x1, y1)], INK, 0.8), line([(x0, y1), (x1, y0)], INK, 0.8)]
    return out


def from_above(moment, letters, left, top, scale, room):
    """The places and what the camera sees, from above. `room`: low x, low y, high x, high y."""
    x = lambda v: left + scale * (v - room[0])  # noqa: E731
    y = lambda v: top + scale * (room[3] - v)  # noqa: E731
    wide, high, name = scale * (room[2] - room[0]), scale * (room[3] - room[1]), f"map{left:.0f}"
    (ex, ey), (ax, ay), half = moment["eye"], moment["ahead"], moment["half_width"]
    sides = [(ex + 9 * (ax - s * half * ay), ey + 9 * (ay + s * half * ax)) for s in (1, -1)]
    cone = "L".join(f"{x(p):.1f} {y(q):.1f}" for p, q in [(ex, ey), *sides])
    out = [f'<clipPath id="{name}">{rect(left, top, wide, high)}</clipPath>']
    out.append(f'<path clip-path="url(#{name})" d="M{cone}z" fill="{SEES}"/>')
    out += [rect(left, top, wide, high, "none", GRID), dot(x(ex), y(ey), 4, CAMERA)]
    out.append(text_at(max(x(ex), left + 18), y(ey) + 14, "camera", 9, fill=SOFT))
    places = moment["places"]
    middle = [[(a + b) / 2 for a, b in zip(p["low"], p["high"], strict=True)] for p in places]

    def covered(i):
        """Whether a later place stands at the same spot. Then only that one is drawn."""
        (a, b, _), later = middle[i], middle[i + 1 :]
        return any((a - c) ** 2 + (b - d) ** 2 < 0.04 for c, d, _ in later)

    for i, p in enumerate(places):
        if covered(i):
            continue
        (x0, y0), (x1, y1), centre = p["low"][:2], p["high"][:2], middle[i]
        out += place(x(x0), y(y1), x(x1), y(y0), p["state"])
        word, side = letters.get(i, ("", 0))
        if side:
            out += tag(x(x1) + 9 if side > 0 else x(x0) - 9, y(centre[1]), word)
        else:
            out.append(text_at(x(centre[0]), y(centre[1]) + 3, word, 9, fill=SOFT))
    foot = top + high + 9
    out.append(arrow((left, foot), (left + wide, foot)))
    out.append(text_at(left + wide, foot + 12, "room’s x-axis", 9, "end", SOFT))
    for i, color in ((moment["a"], RED), (moment["b"], BLUE)):
        at, spread = x(middle[i][0]), scale * places[i]["blur"]
        down = [(at, y(places[i]["low"][1])), (at, foot)]
        out.append(line(down, color, 1, 'stroke-dasharray="2 2"'))
        out.append(line([(at - spread, foot), (at + spread, foot)], color, 4))
    return out


def inside(moments, letters, titles, words, names, answers):
    """The same questions at two moments: the places from above, what B can be, the answers.

    `letters`: per moment, place number -> (name on the map, side it stands on).
    `titles`, `words`: two lines above each map. `names`: what B can be -> letter or word.
    `answers`: per moment, rows of (question, answer, confidence)."""
    room, scale, column, out = (0.72, 0.62, 4.72, 4.72), 46, 338, []
    for n, moment in enumerate(moments):
        left = column * n
        at = left + scale * 4.0 + 12
        out.append(bold(left, 11, titles[n], 11))
        out.append(text_at(left, 25, words[n], 9.5, "start", SOFT))
        out += from_above(moment, letters[n], left, 33, scale, room)
        out.append(bold(at, 44, "Which one is B?", 10.5))
        for i, (key, name) in enumerate(names.items()):
            share, y = moment["b_is"].get(key, 0.0), 52 + 19 * i
            is_letter = len(name) == 1
            out += (
                tag(at + 7, y + 7, name)
                if is_letter
                else [text_at(at, y + 10.5, name, 9.5, "start")]
            )
            color = RED if name == "A" else PALE
            out.append(rect(at + 24, y + 1, max(74 * share, 0.8), 12, color, more='rx="2"'))
            percent = f"{100 * share:.0f}%" if share >= 0.005 else f"{100 * share:.1f}%"
            out.append(text_at(at + 28 + 74 * share, y + 11, percent, 10, "start"))
        out.append(bold(at, 163, "Answers", 10.5))
        for i, (question, answer, sure) in enumerate(answers[n]):
            out.append(text_at(at, 178 + 27 * i, question, 9.5, "start", SOFT))
            out.append(bold(at, 190 + 27 * i, f"{answer} ({sure})", 10))
    at, foot = 0, 33 + scale * 4.1 + 40
    for state, name in STATES.items():
        out += place(at, foot - 9, at + 14, foot + 1, state)
        out.append(text_at(at + 19, foot, name, 9.5, "start"))
        at += 36 + 5.1 * len(name)
    out.append(rect(at, foot - 9, 14, 10, SEES, GRID))
    out.append(text_at(at + 19, foot, "what the camera sees now", 9.5, "start"))
    out.append(line([(at + 158, foot - 4), (at + 172, foot - 4)], SOFT, 4))
    out.append(text_at(at + 177, foot, "position along x, with its error", 9.5, "start"))
    return svg(out, WIDE, foot + 6)


def bin_colors():
    """What each of the 29 colour bins stands for."""
    hues = [(h + 0.5) / HUES for h in range(HUES)]
    found = [hsv_to_rgb(h, s, 0.8) for h in hues for s in (0.4, 0.8)[:SATS]]
    found += [((g + 0.5) / GREYS,) * 3 for g in range(GREYS)]
    return ["#" + "".join(f"{round(255 * v):02x}" for v in c) for c in found]


def compared(moment, rows, terms):
    """One place against the places of an earlier visit: what counts for and against "the same".

    `rows`: (place number, letter or word); the first is the place asked about.
    `terms`: head of a column -> the inputs it sums."""
    looks, unit, sizes, first, step, zero, scale = 34, 5.2, 196, 302, 47, 606, 11
    out, colors, places = [], bin_colors(), moment["places"]
    heads = [(looks, "Colours, 29 bins", "start"), (sizes, "Size in m", "start")]
    heads += [(first + step * i + 30, h, "end") for i, h in enumerate(terms)]
    heads += [(zero - 46, "Log-odds that it|is the same object", "start")]
    for at, words, anchor in heads:
        for k, part in enumerate(words.split("|")):
            out.append(text_at(at, 10 + 11 * k, part, 9, anchor, SOFT))
    most = max(max(places[i]["look"]) for i, _ in rows)
    for n, (i, name) in enumerate(rows):
        p, y = places[i], 32 + 25 * n + (6 if n else 0)
        out += tag(8, y + 9, name) if len(name) == 1 else [text_at(0, y + 13, name, 9.5, "start")]
        out.append(line([(looks, y + 18.5), (looks + 29 * unit, y + 18.5)], GRID, 1))
        for k, share in enumerate(p["look"]):
            high = 18 * (share / most) ** 0.5  # the root, so that small shares can be seen
            if high >= 0.5:
                out.append(rect(looks + unit * k, y + 18 - high, unit - 0.8, high, colors[k]))
        size = [b - a for a, b in zip(p["low"], p["high"], strict=True)]
        out.append(text_at(sizes, y + 13, " × ".join(f"{v:.2f}" for v in size), 9.5, "start"))
        if not n:
            words = "the place asked about, in visit 2"
            out.append(text_at(first + 4, y + 13, words, 9.5, "start", SOFT))
            out.append(line([(0, y + 25), (WIDE, y + 25)], GRID, 1))
            continue
        for k, inputs in enumerate(terms.values()):
            value = signed(sum(p["to_b"][f] for f in inputs))
            out.append(text_at(first + step * k + 30, y + 13, value, 9.5, "end"))
        odds = p["to_b"]["odds"]
        long = scale * abs(odds)
        color, start = (WHO[0], zero) if odds > 0 else (PALE, zero - long)
        out.append(rect(start, y + 4, long, 11, color))
        out.append(bold(max(zero, start + long) + 4, y + 13, signed(odds), 10))
    foot = 36 + 25 * len(rows)
    out.append(line([(zero, 58), (zero, foot)], SOFT, 1))
    return svg(out, WIDE, foot + 2)


def through():
    """What one later depth picture can say about an old place: four cases from the side."""
    cases = (
        ("Out of the picture", "says nothing", None),
        ("Hidden", "says nothing", 88),
        ("Depth ends at the old surface", "still there", 112),
        ("Depth ends 10 cm or more behind it", "empty, if 2 frames agree", 155),
    )
    out, eye = [], (18, 29)
    for n, (title, meaning, end) in enumerate(cases):
        x = 165 * n
        out.append(line([(x + 8, 66), (x + 158, 66)]))
        out.append(rect(x + 112, 34, 24, 32, "white", INK, 'stroke-dasharray="3 2"'))
        if n == 1:
            out.append(rect(x + 88, 24, 14, 42, "#d1d5db", INK))
        if n == 2:
            out.append(rect(x + 112, 34, 24, 32, FILL["now"], INK))
        if n == 3:
            out.append(line([(x + 157, 8), (x + 157, 66)], INK, 2))
        if end is None:
            for far in ((60, 6), (84, 20)):
                out.append(line([(x + eye[0], eye[1]), (x + far[0], far[1])], WHERE[0]))
        else:
            hit = (x + end, eye[1] + 0.21 * (end - eye[0]))
            out += [line([(x + eye[0], eye[1]), hit], WHERE[0], 1.6), dot(*hit, 3, WHERE[0])]
        out.append(f'<path d="M{x + 6} 22l12 7l-12 7z" fill="{CAMERA}"/>')
        out.append(text_at(x + 6, 81, title, 9.5, "start"))
        out.append(bold(x + 6, 94, meaning, 10))
    return svg(out, WIDE, 98)


def space(panels):
    """How alike two places are by one measure: the same object, a look-alike, anything else.

    `panels`: (title, second title, values of report/space.py, (position, words) of the ticks).
    More alike is always to the right. Each curve has the same area."""
    wide, gap, top, high = 206, 21, 34, 74
    curves = (
        ("other", "#e5e7eb", PALE, 1),
        ("one", "#c7d9f2", WHO[0], 2),
        ("alike", "none", INK, 1.6),
    )
    out = []
    for n, (title, below, v, ticks) in enumerate(panels):
        left, edges = n * (wide + gap), v["edges"]
        out += [bold(left, 11, title, 11), text_at(left, 24, below, 9.5, "start", SOFT)]
        most = max(max(v[name]) for name, *_ in curves)
        x = lambda e, left=left, edges=edges: (  # noqa: E731
            left + wide * (e - edges[0]) / (edges[-1] - edges[0])
        )
        foot = top + high
        for name, fill, stroke, thick in curves:
            steps = []
            for i, share in enumerate(v[name]):
                y = foot - high * share / most
                steps += [(x(edges[i]), y), (x(edges[i + 1]), y)]
            if fill != "none":
                area = "L".join(f"{a:.1f} {b:.1f}" for a, b in steps)
                area = f"M{left} {foot}L{area}L{left + wide} {foot}z"
                out.append(f'<path d="{area}" fill="{fill}" fill-opacity=".75"/>')
            out.append(line(steps, stroke, thick))
        out.append(line([(left, foot), (left + wide, foot)], SOFT, 1))
        for at, words in ticks:
            anchor = "start" if at <= edges[0] else "end" if at >= edges[-1] else "middle"
            out.append(text_at(x(at), foot + 11, words, 9, anchor, SOFT))
        rows = (
            ("told from a look-alike", f"{v['auc'][1]:.2f}"),
            ("told from any other object", f"{v['auc'][0]:.2f}"),
            ("best earlier place is right", f"{100 * v['right']:.0f}%"),
        )
        for i, (words, value) in enumerate(rows):
            out.append(text_at(left, foot + 27 + 13 * i, words, 9.5, "start"))
            out.append(bold(left + wide, foot + 27 + 13 * i, value, 10.5, "end"))
    return svg(out, WIDE, top + high + 58)
