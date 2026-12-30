"""The drawings that explain the method, as SVG. Like charts.py they read no file.

Blue is about who an object is, violet about where it is. The letters A and B have the colours of
their boxes in the pictures. None of these colours stands for a system here.
"""

from colorsys import hsv_to_rgb

from charts import GRID, INK, SOFT, WIDE, bold, svg, text_at

WHO, WHERE = ("#0b5cad", "#eef4fb"), ("#6d4bb8", "#f4f0fb")
RED, BLUE, OTHER = "#d62728", "#1e50e6", "#6b7280"  # the boxes A and B, and everything else
NOW, SEES, CAMERA, PALE = "#c7d9f2", "#fdf3d7", "#b45309", "#9ca3af"
HUES, SATS, GREYS = 12, 2, 5  # the 29 colour bins, as in psm.perception
STATES = {"now": "in view now", "remembered": "remembered", "empty": "seen empty since"}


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
    lines = enumerate(words.split("|"))
    return out + [text_at(x + 9, y + 35 + 12.5 * i, w, 9.5, "start") for i, w in lines]


def timeline():
    """The frames of three visits, the time of the question, and what comes later."""
    out, x, door = [bold(0, 11, "Frames of all visits, in the order of time")], 0, 0
    for visit, frames in enumerate((6, 5, 5)):
        x += 9 if visit else 0
        out.append(text_at(x, 49, f"visit {visit + 1}", 9.5, "start", SOFT))
        for i in range(frames):
            known = visit == 0 or (visit == 1 and i < 3)
            fill, stroke = (WHO[1], WHO[0]) if known else ("white", GRID)
            out.append(rect(x, 19, 17, 17, fill, stroke, 'rx="2"'))
            x += 21
            if visit == 1 and i == 2:
                door, x = x + 4, x + 12
    out.append(line([(door, 13), (door, 56)], INK, 3))
    out.append(bold(door + 7, 67, "Door: only frames up to the time of the question", 10))
    for y, words in (
        (31, "Later frames are on disk, but are never passed on."),
        (44, "Frame = colour, depth, calibration, pose, nameless boxes"),
    ):
        out.append(text_at(x + 6, y, words, 9.5, "start", SOFT))
    return out, door


def architecture():
    """From the frames to the answer: what is kept, and what is worked out for each question."""
    wide, step, top, low = 150, 170, 100, 212
    out, door = timeline()
    for i, words in enumerate(
        ("One frame at a time", "Kept over all visits", "Worked out anew for every question")
    ):
        out.append(text_at(step * i, 90, words, 9.5, "start", SOFT, 'font-style="italic"'))
    who = (
        (
            "See",
            "the depth layer in the middle|of the box is the object:|its surface in metres, size,",
        ),
        (
            "Places",
            "one object, at one spot, in|one visit, seen from many|frames: surface, colours,",
        ),
        (
            "Matching space",
            "odds for every two places:|same object, still there|same object, moved",
        ),
        (
            "Explanations",
            "the 100 best ways to sort|places into objects; their|weights add up to 1.",
        ),
    )
    rest = (
        "colours in 29 bins|(no learned weights)",
        "frame IDs, and what was|boxed beside it",
        "or two different objects",
        "New frames may turn|the order round",
    )
    for i, ((title, words), more) in enumerate(zip(who, rest, strict=True)):
        out += box(step * i, top, wide, 92, WHO, title, f"{words}|{more}", i + 1)
    where = (
        ("Look again", "every 4th depth reading|is kept, to look once more|at places seen earlier"),
        ("Seen empty?", "did the depth of two later|frames pass through the|spot where it stood?"),
        ("State of a place", "in view now|remembered, not looked at|seen empty since"),
    )
    for i, (title, words) in enumerate(where):
        out += box(step * i, low, wide, 71, WHERE, title, words, i + 5)
    answer = (
        "same? weight of the expla-|nations that say so|left or right? chance from|"
        "both places, with their error|last seen? place, time, state|not sure enough: “unknown”"
    )
    out += box(3 * step, low, wide, 105, (INK, "#f9fafb"), "Answer", answer, 8)
    out.append(arrow((door, 56), (door, 74), (112, 74), (112, 98)))
    for i in range(3):
        out.append(arrow((step * i + wide, top + 46), (step * (i + 1) - 1, top + 46)))
        out.append(arrow((step * i + wide, low + 36), (step * (i + 1) - 1, low + 36)))
    out.append(arrow((75, top + 92), (75, low - 1)))
    out.append(arrow((step + 60, top + 92), (step + 60, low - 1)))
    side, up = step + 100, 2 * step + 60
    out.append(arrow((side, low), (side, low - 10), (up, low - 10), (up, top + 93)))
    out.append(arrow((3 * step + 75, top + 92), (3 * step + 75, low - 1)))
    note, dash = (PALE, "white"), 'stroke-dasharray="4 3"'
    fitted = (
        "25 matching weights for 3, 4 and 8, the confidence curves|"
        "and the threshold for 8. Later rooms cannot change them"
    )
    out += box(0, 299, 320, 58, note, "Fitted on development rooms, then frozen", fitted, more=dash)
    scorer = "reads the true state of|the room; nothing flows back"
    out += box(340, 299, 150, 58, note, "Scorer, afterwards", scorer, more=dash)
    out.append(arrow((510, low + 98), (500, low + 98), (500, 340), (491, 340)))
    return svg(out, WIDE, 360)


def tag(x, y, letter):
    """The name of a thing on a small square, as in the pictures."""
    fill = {"A": RED, "B": BLUE}.get(letter, OTHER)
    white = 'font-weight="600"'
    square = rect(x - 6.5, y - 6.5, 13, 13, fill, more='rx="2"')
    return [square, text_at(x, y + 3.7, letter, 10, fill="white", extra=white)]


def place(x0, y0, x1, y1, state):
    """A place seen from above. Filled: in view now. Outline: remembered. Crossed: seen empty."""
    dash = 'stroke-width="1.2"' + (' stroke-dasharray="3 2"' if state == "empty" else "")
    out = [rect(x0, y0, x1 - x0, y1 - y0, NOW if state == "now" else "white", INK, dash)]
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
    out.append(text_at(x(ex), y(ey) + 14, "camera", 9, fill=SOFT))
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
            out.append(rect(x + 112, 34, 24, 32, NOW, INK))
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
