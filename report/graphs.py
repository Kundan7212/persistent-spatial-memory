"""The charts of the paper and of the report, as SVG in points. They draw what they are given.

Same size and style as plates.py: 516 units across the page, 252 in one column. One colour per
system everywhere, checked for colour-blind readers; words keep the ink colours, a mark beside them
carries the colour.
"""

from letters import wide_of
from plates import (
    COLUMN,
    FULL,
    LINE,
    LOOK,
    MATCH,
    PALE,
    PAPER,
    SOFT,
    A,
    B,
    chip,
    dot,
    flow,
    middle,
    photo,
    rect,
    rows,
    say,
    story,
    svg,
    way,
)
from scene import GONE, INK, KEPT, NOW, Scene, shape, tint

WHO = {
    "ours": "#0b5cad",
    "single_hypothesis": "#9cc3ea",
    "persistence_map": "#d9730d",
    "greedy_map": "#1a9a6c",
    "last_sighting": "#8b929c",
    "latest_view": "#c9cfd8",
}
GRID = "#e4e9f2"
GOOD, LUCK, BAD, NONE = "#15803d", "#e3a63b", "#c62828", "#d3dae5"


# -- small parts -----------------------------------------------------------------------------


def scale(low, high, left, wide):
    return lambda v: left + wide * (v - low) / (high - low)


def bar(x, y, long, high, color):
    """Square where it starts, rounded where it ends."""
    r = min(2.2, long, high / 2)
    return (
        f'<path d="M{x:.2f} {y:.2f}h{long - r:.2f}q{r} 0 {r} {r}v{high - 2 * r:.2f}q0 {r} -{r} {r}'
        f'h-{long - r:.2f}z" fill="{color}"/>'
    )


def ringed(x, y, r, color):
    """A mark that stays readable where marks lie on each other."""
    return dot(x, y, r, color, 'stroke="white" stroke-width="1"')


def soft(color, share):
    """The colour mixed with white, for large and secondary areas."""
    parts_ = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(v + (255 - v) * share):02x}" for v in parts_)


def signed(value, digits=1):
    words = f"{value:+.{digits}f}".replace("-", "−")
    return words if float(f"{value:.{digits}f}") else "0"


def key(names, x, y, size=6.8, gap=9, only=None):
    """The colours of the systems, side by side."""
    out = []
    for system, name in names.items():
        if only and system not in only:
            continue
        out.append(rect(x, y - 5, 5.6, 5.6, WHO[system], r=1.4))
        out.append(say(x + 8, y, name, size))
        x += 8 + wide_of(name, size) + gap
    return "".join(out)


def grid(x, y0, y1, ticks, words=None, size=6.4):
    """Upright lines with their values below."""
    out = []
    for i, v in enumerate(ticks):
        out.append(way([(x(v), y0), (x(v), y1)], GRID, 0.6))
        out.append(say(x(v), y1 + 7.6, words[i] if words else f"{v}", size, SOFT, "middle"))
    return "".join(out)


# -- the main result -------------------------------------------------------------------------


def result(panels, curves, trust, names):
    """Accuracy and lead in both tests, accuracy over coverage, and confidence against truth."""
    above, foot = leads_of(panels, names)
    below, high = lines_of(curves, trust, foot + 20)
    return svg(above + below, FULL, high)


def ranking(panels, names):
    """The upper half of `result` alone."""
    drawn, foot = leads_of(panels, names)
    return svg(drawn, FULL, foot)


def curves(found, trust, tall=72):
    """The lower half of `result` alone."""
    drawn, high = lines_of(found, trust, 14, tall)
    return svg(drawn, FULL, high)


def leads_of(panels, names):
    """Accuracy at 80% coverage, and how far ours is ahead.

    `panels`: (title, note, {system: share or words}, {system: (middle, low, high)})."""
    out, left, step, top = [], 92, 13.2, 27
    for i, (system, name) in enumerate(names.items()):
        y = top + step * i
        if system == "ours":
            out.append(rect(0, y - 2.1, FULL, step - 0.6, tint(MATCH, 0.93), r=2.5))
        out.append(rect(3, y + 1.4, 5.8, 5.8, WHO[system], r=1.5))
        out.append(say(12, y + 6.9, name, 7.2, weight=700 if system == "ours" else 400))
    foot = top + step * len(names)
    for p, (title, note, shares, leads) in enumerate(panels):
        x = left + p * 216
        out.append(say(x, 9, title, 8.4, weight=700))
        out.append(say(x + wide_of(title, 8.4, 700) + 5, 9, note, 6.8, SOFT))
        out.append(say(x, 20.5, "right at 80% coverage", 6.6, SOFT))
        out.append(say(x + 126, 20.5, "lead of ours, points", 6.6, SOFT))
        at = scale(0, 35, x + 128, 80)
        out += [way([(at(v), top - 2), (at(v), foot - 3)], GRID, 0.6) for v in (10, 20, 30)]
        out.append(way([(x, top - 3), (x, foot - 2)], SOFT, 0.8))
        out.append(way([(at(0), top - 3), (at(0), foot - 2)], SOFT, 0.8))
        for i, system in enumerate(names):
            y, share = top + step * i, shares[system]
            if isinstance(share, str):
                out.append(say(x + 4, y + 6.9, share, 6.6, SOFT))
                continue
            out.append(bar(x, y, 88 * share, 8.6, WHO[system]))
            heavy = 700 if system == "ours" else 400
            out.append(say(x + 88 * share + 3, y + 6.9, f"{100 * share:.1f}%", 7.2, weight=heavy))
            if system in leads:
                mid, low, high = leads[system]
                out.append(way([(at(low), y + 4.4), (at(high), y + 4.4)], MATCH, 2.2))
                out.append(dot(at(mid), y + 4.4, 2.7, MATCH, 'stroke="white" stroke-width=".7"'))
                words, wide = signed(mid), wide_of(signed(mid), 7, 600)
                place = at(high) + 3 if at(high) + 3 + wide < x + 212 else at(low) - 3 - wide
                out.append(say(place, y + 6.8, words, 7, weight=600))
    return out, foot


def lines_of(curves, trust, y0, high=72):
    """Accuracy over coverage, and confidence against truth.

    `curves`: (title, {system: (coverage, share right)}). `trust`: (name, dash, sure, right)."""
    out = [
        curve_plot(20 + 172 * n, y0, 136, high, title, found)
        for n, (title, found) in enumerate(curves)
    ]
    out.append(trust_plot(20 + 344, y0, 136, high, trust))
    return out, y0 + high + 20


def curve_plot(x0, y0, wide, high, title, found):
    """Share of right answers when the surest guesses are given first."""
    x, y = scale(0, 100, x0, wide), scale(50, 100, y0 + high, -high)
    out = [say(x0 - 16, y0 - 7, title, 7.6, weight=700)]
    for v in (50, 60, 70, 80, 90, 100):
        out.append(way([(x0, y(v)), (x0 + wide, y(v))], GRID, 0.6))
        if v % 20 == 0:
            out.append(say(x0 - 3, y(v) + 2.3, f"{v}", 6.4, SOFT, "end"))
    out += [say(x(v), y0 + high + 8, f"{v}", 6.4, SOFT, "middle") for v in (0, 20, 40, 60, 80, 100)]
    out.append(way([(x(80), y0), (x(80), y0 + high)], SOFT, 0.8, 'stroke-dasharray="2 2"'))
    out.append(say(x0 + wide / 2, y0 + high + 17, "% of questions answered", 6.6, SOFT, "middle"))
    for system in reversed(found):
        coverage, right = found[system]
        points = [
            (x(100 * c), y(100 * r))
            for c, r in zip(coverage, right, strict=True)
            if c >= 0.03 and r >= 0.5
        ]
        out.append(way(points, WHO[system], 2.0 if system == "ours" else 1.4))
    coverage, right = found["ours"]
    at = min(range(len(coverage)), key=lambda i: abs(coverage[i] - 0.8))
    out.append(ringed(x(80), y(100 * right[at]), 2.8, WHO["ours"]))
    out.append(say(x(80) + 4, y(100 * right[at]) - 3.4, f"{100 * right[at]:.0f}%", 7, weight=700))
    return "".join(out)


def trust_plot(x0, y0, wide, high, trust):
    """Is a confidence of 90% right in 90% of the cases?"""
    x, y = scale(20, 100, x0, wide), scale(20, 100, y0 + high, -high)
    out = [say(x0 - 16, y0 - 7, "Is the confidence of ours true?", 7.6, weight=700)]
    for v in (20, 40, 60, 80, 100):
        out.append(way([(x0, y(v)), (x0 + wide, y(v))], GRID, 0.6))
        out.append(say(x0 - 3, y(v) + 2.3, f"{v}", 6.4, SOFT, "end"))
        out.append(say(x(v), y0 + high + 8, f"{v}", 6.4, SOFT, "middle"))
    out.append(way([(x(20), y(20)), (x(100), y(100))], PALE, 0.9, 'stroke-dasharray="2 2"'))
    out.append(say(x0 + wide / 2, y0 + high + 17, "confidence, %", 6.6, SOFT, "middle"))
    out.append(say(x0 + 5, y0 + 8, "% right", 6.6, SOFT))
    for i, (name, dash, sure, right) in enumerate(trust):
        points = [(x(100 * a), y(100 * b)) for a, b in zip(sure, right, strict=True)]
        out.append(way(points, WHO["ours"], 1.5, dash))
        out += [ringed(*p, 2.5, WHO["ours"] if not dash else "#6fa5dd") for p in points]
        at = y0 + high - 14 + 9 * i
        out.append(
            way([(x0 + wide - 53, at - 2.3), (x0 + wide - 40, at - 2.3)], WHO["ours"], 1.5, dash)
        )
        out.append(say(x0 + wide - 36, at, name, 6.6, SOFT))
    return "".join(out)


# -- by kind of question and by what happened ------------------------------------------------


def cases(panels, names, low=10, high=100):
    """All systems at 80% coverage, question by question and case by case.

    `panels`: (title, [(heading, [(name, {system: share}, lead in words, certain)])])."""
    left, room, long, step = 95, 212, 132, 11.4
    out = [key(names, 0, 7, only=("ours", "persistence_map", "greedy_map", "last_sighting"))]
    for p, (title, groups) in enumerate(panels):
        x0, y = left + p * room, 28
        x = scale(low, high, x0, long)
        out.append(say(x0, 20, title, 7.8, weight=700))
        out.append(say(x0 + long + 8, 20, "lead over HiPer-style", 6.4, SOFT))
        start = y
        body = []
        for heading, found in groups:
            if not p:
                body.append(say(0, y + 5, heading, 6.8, SOFT, weight=600))
            y += 10
            for name, shares, words, certain in found:
                if not p:
                    body.append(say(4, y + 6.4, name, 7))
                values = [100 * v for v in shares.values()]
                body.append(way([(x(min(values)), y + 4), (x(max(values)), y + 4)], GRID, 2.2))
                for system in sorted(shares, key=shares.get):  # who leads is drawn on top
                    size, just = 3.6 if system == "ours" else 2.7, shares[system] - shares["ours"]
                    if 0 < just < 0.02:
                        size = 1.9  # and leaves the mark of ours in sight
                    body.append(ringed(x(100 * shares[system]), y + 4, size, WHO[system]))
                fill = INK if certain else SOFT
                body.append(
                    say(x0 + long + 8, y + 6.4, words, 6.8, fill, weight=600 if certain else 400)
                )
                y += step
            y += 1.5
        out.append(grid(x, start, y - 2, (20, 40, 60, 80, 100), ("20", "40", "60", "80", "100%")))
        out += body
    return svg(out, FULL, y + 8)


# -- the evidence space ----------------------------------------------------------------------

FOR, AGAINST = "#1f6fc4", "#d9730d"


def cell(x, y, wide, high, value, most, digits=1, size=6.8):
    """A number on a tint: blue speaks for one object, orange against it."""
    share = min(abs(value) / most, 1) ** 0.75
    color = soft(FOR if value > 0 else AGAINST, 1 - 0.62 * share)
    text = signed(value, digits)
    return rect(x, y, wide, high, color, r=1.8) + say(
        x + wide / 2, y + high / 2 + 2.4, text, size, INK, "middle"
    )


def evidence(looks, colors, cues, weights, candidates, heads):
    """Two places, what is measured, what was learned, and how it adds up for one question.

    `looks`: colour shares of A and B. `cues`: (name, unit). `weights`: per cue six numbers or
    None: real and synthetic for each of the three sums. `candidates`: (letter, terms, sum)."""
    out = []
    # What is compared.
    out.append(
        say(0, 8, "a", 9, MATCH, weight=700)
        + say(9, 8, "Two places, ten comparisons", 8, weight=700)
    )
    out.append(rect(0, 15, 130, 150, PAPER, LINE, 5, 'stroke-width=".8"'))
    s = Scene((0, 0, 4.3, 3.0), 4, 70, 122, -24).floor(step=0.6)
    old, new = ((0.75, 1.85, 0), (1.2, 2.3, 0.62)), ((3.0, 0.62, 0), (3.45, 1.07, 0.62))
    s.thing("bin", *old, "remembered").thing("bin", *new, "now")
    s.badge(*old, "A", A, 8.4)
    s.badge(*new, "B", B, 8.4)
    out.append(s.drawn())
    (ax, ay), (bx, by) = s.spot(1.32, 1.78, 0), s.spot(2.86, 1.05, 0)
    out.append(
        flow(
            (ax + 3, ay + 1.2),
            (bx, by),
            color=INK,
            wide=0.9,
            size=3.4,
            more='stroke-dasharray="2.4 1.6"',
        )
    )
    out.append(
        rows((ax + bx) / 2 - 9, (ay + by) / 2 + 9, "distance,|overlap", 6.6, 7.6, anchor="end")
    )
    for (low, high), look, side in ((old, looks[0], -1), (new, looks[1], 1)):
        x, y = s.spot(*middle({"low": low, "high": high})[:2], high[2])
        x += -14 if side < 0 else -20
        y0 = y - 36
        out.append(rect(x - 3, y0 - 3, 41, 20, "white", tint(MATCH, 0.7), 3, 'stroke-width=".6"'))
        out.append(columns(x, y0, look, colors, 35, 14))
    bx, foot = s.spot(3.5, 0.62, 0)
    top = s.spot(3.5, 0.62, 0.62)[1]
    out.append(way([(bx + 4, foot), (bx + 4, top)], INK, 0.8))
    out += [way([(bx + 2.4, v), (bx + 5.6, v)], INK, 0.8) for v in (foot, top)]
    out.append(rows(bx + 8, (foot + top) / 2 - 1.5, "size,|height", 6.6, 7.6))
    out.append(say(7, 26, "colours: 29 shares each", 6.6, INK))
    out.append(say(7, 158, "and: was A’s old place seen empty?", 6.6, tint(GONE, -0.2)))

    # What was learned.
    x0, wide, high, top = 141, 21.3, 10.4, 34
    out.append(say(x0, 8, "b", 9, MATCH, weight=700))
    out.append(say(x0 + 9, 8, "Three sums, and all their weights", 8, weight=700))
    first = x0 + 68
    for i, head in enumerate(("same visit", "still there", "moved")):
        x = first + i * (2 * wide + 5)
        out.append(chip(x + wide, 18.5, head, tint(MATCH, -0.1), 6.8, anchor="middle"))
        for k, word in enumerate(("real", "synth.")):
            out.append(say(x + wide * (k + 0.5), 31, word, 6.4, SOFT, "middle"))
    for r, (name, _) in enumerate(cues):
        y = top + r * (high + 1.4)
        out.append(say(first - 5, y + 7.4, name, 6.8, INK, "end"))
        for c, value in enumerate(weights[r]):
            x = first + (c // 2) * (2 * wide + 5) + (c % 2) * wide
            if value is None:
                out.append(way([(x + wide / 2 - 2, y + 5.2), (x + wide / 2 + 2, y + 5.2)], GRID, 1))
            else:
                out.append(cell(x + 0.5, y, wide - 1, high, value, 5))

    # What it says about B.
    x0, wide = 367, 18.8
    out.append(say(x0, 8, "c", 9, MATCH, weight=700))
    out.append(say(x0 + 9, 8, "Which place of visit 1 is B?", 8, weight=700))
    first = x0 + 15
    for k, words in enumerate(heads):
        out.append(
            rows(first + wide * (k + 0.5), 23.5, words, 6.4, 7.4, fill=SOFT, anchor="middle")
        )
    zero, k = first + wide * len(heads) + 17, 4.0
    out.append(rows(FULL, 23.5, "log-|odds", 6.4, 7.4, fill=SOFT, anchor="end"))
    for r, (letter, terms, total) in enumerate(candidates):
        y = 38 + 17.5 * r
        if letter == "C":
            out.append(rect(x0 - 3, y - 2.6, FULL - x0 + 3, 16.6, tint(MATCH, 0.93), r=2.5))
        if len(letter) == 1:
            color = A if letter == "A" else "#66718a"
            out.append(rect(x0, y + 0.8, 10, 10, color, r=2.5))
            out.append(say(x0 + 5, y + 8.6, letter, 7.6, "white", "middle", 700))
        else:
            out.append(say(x0 - 1, y + 8, letter, 6.6))
        for i, value in enumerate(terms):
            out.append(cell(first + wide * i + 0.5, y, wide - 1, 11.6, value, 5))
        long = k * abs(total)
        color = MATCH if total > 0 else PALE
        out.append(rect(zero if total > 0 else zero - long, y + 1.6, long, 8.4, color, r=1))
        out.append(say(FULL, y + 8.3, signed(total), 7, INK, "end", 700))
    foot = 38 + 17.5 * len(candidates)
    out.append(way([(zero, 35), (zero, foot - 2)], INK, 0.7))
    words = (
        "A, C, D: bins that look like B. E: a red bin.|"
        "C leads, not by its looks: its old place|has been seen empty."
    )
    out.append(rows(x0, foot + 11, words, 6.8, 8.8, fill=SOFT))
    return svg(out, FULL, 166)


def columns(x, y, look, colors, wide, high):
    """The 29 colour shares; the root, so that small ones can be seen."""
    step, most = wide / len(look), max(look)
    out = [way([(x, y + high), (x + wide, y + high)], PALE, 0.6)]
    for i, share in enumerate(look):
        tall = high * (share / most) ** 0.5
        if tall > 0.4:
            out.append(rect(x + i * step, y + high - tall, step * 0.88, tall, colors[i]))
    return "".join(out)


# -- the study -------------------------------------------------------------------------------


def living(x, y, wide, name="home"):
    """A drawn living room in which an armchair has been moved. 3RScan’s own pictures stay out."""
    s = Scene((0, 0, 4.9, 3.6), x, y, wide, -24).floor(step=0.7)
    wood, cloth, green = "#b98a5a", "#5f7fa8", "#5f9e6e"

    def add(*blocks):
        for low, high, color in sorted(blocks, key=lambda b: -s.far(*b[0][:2])):
            s.out.append(s.block(low, high, color))

    # A rug, a shelf at the wall, a sofa, a table.
    s.out.append(
        shape([s.spot(*p) for p in ((1.0, 0.8), (3.5, 0.8), (3.5, 2.6), (1.0, 2.6))], "#e9dfd2")
    )
    add(((3.9, 3.0, 0), (4.8, 3.4, 1.35), wood))
    for z in (0.35, 0.72, 1.09):
        face = [
            s.spot(a, 3.0, b) for a, b in ((3.98, z - 0.24), (4.72, z - 0.24), (4.72, z), (3.98, z))
        ]
        s.out.append(shape(face, tint(wood, -0.35)))
    s.out.append(s.block((0.9, 2.95, 0), (2.9, 3.45, 0.72), tint(cloth, -0.08)))
    s.out.append(s.block((0.9, 2.55, 0), (2.9, 3.0, 0.38), cloth))
    s.out.append(s.block((0.72, 2.5, 0), (0.9, 3.45, 0.54), tint(cloth, -0.12)))
    s.out.append(s.block((2.9, 2.5, 0), (3.08, 3.45, 0.54), tint(cloth, -0.12)))
    s.out.append(s.block((1.55, 1.35, 0.34), (2.75, 1.95, 0.42), wood))
    # The armchair: where it stood, and where it stands now.
    gone, now = ((0.35, 0.75, 0), (1.05, 1.45, 0.4)), ((3.75, 0.55, 0), (4.45, 1.25, 0.4))
    s.out.append(s.ground(*gone, "empty", 0.05))
    s.arc((0.75, 1.05), (3.95, 0.98), INK, 0.55, 1.1, 'stroke-dasharray="2.6 1.8"')
    s.out.append(s.ground(*now, "now", 0.08))
    s.out.append(s.block((3.75, 1.05, 0), (4.45, 1.25, 0.78), tint(green, -0.10)))
    s.out.append(s.block((3.75, 0.55, 0), (4.45, 1.08, 0.36), green))
    return s


def study(cards, tests, matrix):
    """Three kinds of rooms, how many rooms each test had, and what an answer can be.

    `cards`: (title, note, picture or None, words). `tests`: (name, colour, rooms per card).
    `matrix`: (heads of the two columns, rows of (answer, (words, kind), (words, kind)))."""
    out, wide, gap, high = [], 118, 6, 142
    for n, (title, note, picture, words) in enumerate(cards):
        x = n * (wide + gap)
        out.append(rect(x, 0, wide, high, "white", LINE, 5, 'stroke-width=".8"'))
        if picture:
            name = f"card{n}"
            out.append(
                f'<clipPath id="{name}"><path d="M{x} 60V5a5 5 0 0 1 5 -5h{wide - 10}'
                f'a5 5 0 0 1 5 5V60z"/></clipPath>'
            )
            out.append(photo(x, 0, wide, 60, picture, f'clip-path="url(#{name})"', ""))
        else:
            out.append(rect(x + 0.4, 0.4, wide - 0.8, 59.6, PAPER, r=5))
            out.append(living(x + 13, 9, wide - 26).drawn())
        out.append(say(x + 6, 71, title, 7.8, weight=700))
        out.append(say(x + 6 + wide_of(title, 7.8, 700) + 4, 71, note, 6.6, SOFT))
        out.append(rows(x + 6, 80.5, words, 6.6, 8.2, fill=SOFT))
        y = 108.5
        for name, color, many in tests:
            if many[n]:
                out.append(say(x + 6, y + 4.4, name, 6.6))
                for i in range(many[n]):
                    out.append(rect(x + 38 + 3.2 * i, y, 2.5, 5, color, r=0.6))
                out.append(say(x + 41 + 3.2 * many[n], y + 4.8, f"{many[n]}", 6.6, SOFT))
            y += 10.6
    # What an answer can be.
    x0 = 3 * (wide + gap) + 4
    heads, found = matrix
    first, step = x0 + 34, (FULL - x0 - 34) / 2
    out.append(say(x0, 8, "What an answer counts as", 7.8, weight=700))
    for k, words in enumerate(heads):
        out.append(rows(first + step * (k + 0.5), 20.5, words, 6.6, 8, anchor="middle"))
    looks = {
        "good": (soft(GOOD, 0.78), tint(GOOD, -0.25)),
        "luck": (soft(LUCK, 0.70), "#7a5410"),
        "bad": (soft(BAD, 0.84), tint(BAD, -0.15)),
        "none": ("#edf0f5", SOFT),
    }
    for r, (answer, *cells_) in enumerate(found):
        y = 36 + 35.7 * r
        out.append(rows(x0, y + 14, answer, 6.8, 8.2))
        for k, (words, kind) in enumerate(cells_):
            fill, ink = looks[kind]
            out.append(rect(first + step * k + 1, y, step - 2, 33.6, fill, r=4))
            many = words.count("|")
            out.append(
                rows(
                    first + step * (k + 0.5),
                    y + 19.2 - 4 * many,
                    words,
                    6.7,
                    8,
                    fill=ink,
                    anchor="middle",
                    weight=600,
                )
            )
    return svg(out, FULL, high + 0.5)


# -- the robot -------------------------------------------------------------------------------


def robot(visits, answers, limit, steps, panels, names):
    """One question over five visits of a robot, and best guesses with other weights and looks.

    `visits`: (picture, its size, box or None, words, kind). `answers`: per visit (confidence,
    kind) for every picture. `panels`: (title, {system: values})."""
    out, wide, gap, high = [], 65.5, 4, 49
    colors = {"right": GOOD, "wrong": BAD, "unknown": "#aab4c4"}
    out.append(say(0, 8, "a", 9, MATCH, weight=700))
    out.append(
        say(9, 8, "“Where is the mug?”, asked after every picture of five visits", 8, weight=700)
    )
    whole = 5 * wide + 4 * gap
    base, tall = 128, 34
    y = scale(0.5, 1, base, -tall)
    for n, (picture, size, box, words, kind) in enumerate(visits):
        x = n * (wide + gap)
        out.append(photo(x, 14, wide, high, picture, stroke=""))
        if box:
            k = wide / size[0]
            a, b, c, d = (v * k for v in box)
            out.append(rect(x + a, 14 + b, c - a, d - b, "none", "white", 1, 'stroke-width="2.6"'))
            out.append(
                rect(x + a, 14 + b, c - a, d - b, "none", colors[kind], 1, 'stroke-width="1.5"')
            )
        out.append(chip(x + 3, 21, f"visit {n + 1}", INK, 6.4, pad=3.4))
        out.append(say(x + wide / 2, 72.5, words, 7, INK, "middle", 600))
        # All answers of this visit: how sure, and what became of them.
        found = answers[n]
        long = wide / len(found)
        start = 0
        while start < len(found):
            end = start
            while end < len(found) and found[end][1] == found[start][1]:
                end += 1
            points = [(x + long * start, base)]
            for i in range(start, end):
                points += [(x + long * i, y(found[i][0])), (x + long * (i + 1), y(found[i][0]))]
            points.append((x + long * end, base))
            color = colors[found[start][1]]
            out.append(shape(points, color, 'opacity=".28"'))
            out.append(way(points[1:-1], color, 1.3))
            start = end
        out.append(way([(x, base), (x + wide, base)], SOFT, 0.7))
        out.append(way([(x, y(limit)), (x + wide, y(limit))], INK, 0.7, 'stroke-dasharray="2 1.6"'))
    out.append(say(0, 87, "confidence", 6.6, SOFT))
    out.append(say(whole + 2.5, y(limit) + 2.2, "", 6.6, SOFT))
    at = 0
    for kind, words in (
        ("right", "right answer"),
        ("wrong", "wrong answer"),
        ("unknown", "says “unknown”"),
    ):
        out.append(
            rect(at, base + 6.6, 5.6, 5.6, colors[kind], r=1.3)
            + say(at + 8, base + 11.8, words, 6.8)
        )
        at += 8 + wide_of(words, 6.8) + 10
    out.append(way([(at, base + 9.4), (at + 11, base + 9.4)], INK, 0.8, 'stroke-dasharray="2 1.6"'))
    out.append(say(at + 14, base + 11.8, "least confidence for an answer", 6.8))
    # Other weights, and a learned look.
    x0 = whole + 20
    out.append(say(x0, 8, "b", 9, MATCH, weight=700))
    out.append(say(x0 + 9, 8, "Best guesses right, of 120", 8, weight=700))
    room = (FULL - x0 - 12) / 2
    top, tall = 28, 72
    y = scale(50, 100, top + tall, -tall)
    for p, (title, found) in enumerate(panels):
        x = x0 + 12 + p * room
        out.append(say(x, 20, title, 6.9, SOFT, weight=600))
        at = x + wide_of(title, 6.9, 600) + 4
        change = f"{found['ours'][0]} → {found['ours'][-1]}"
        out.append(
            rect(at, 15.2, 5, 5, WHO["ours"], r=1.3) + say(at + 7, 20, change, 6.9, weight=700)
        )
        for v in (50, 60, 70, 80, 90, 100):
            out.append(way([(x, y(v)), (x + room - 8, y(v))], GRID, 0.6))
            if not p and v % 20 == 0:
                out.append(say(x - 3, y(v) + 2.2, f"{v}", 6.4, SOFT, "end"))
        spots = [x + 10 + (room - 28) * i / 2 for i in range(3)]
        for system in reversed(found):
            points = [(a, y(v)) for a, v in zip(spots, found[system], strict=True)]
            out.append(way(points, WHO[system], 2.2 if system == "ours" else 1.4))
            out += [ringed(*q, 3 if system == "ours" else 2.4, WHO[system]) for q in points]
        for i, words in enumerate(steps):
            out.append(say(spots[i], top + tall + 9, words, 6.4, SOFT, "middle"))
    for i, system in enumerate(("ours", "persistence_map", "greedy_map", "last_sighting")):
        at, down = x0 + 12 + 74 * (i % 2), base - 3 + 9.6 * (i // 2)
        out.append(rect(at, down - 5, 5.6, 5.6, WHO[system], r=1.4))
        out.append(say(at + 8, down, names[system], 6.8))
    return svg(out, FULL, base + 14)


# -- one column ------------------------------------------------------------------------------


def explain(found, heads):
    """Three explanations of the same places, before and after one more bin is seen.

    `found`: (chip, note, moment, shares, seen). `heads`: (title, place that moved)."""
    out, first, room = [], 44, (COLUMN - 44) / 3
    for i, (title, _) in enumerate(heads):
        out.append(say(first + room * (i + 0.5), 8, title, 7.4, INK, "middle", 700))
    for r, (name, note, moment, shares, seen) in enumerate(found):
        y = 14 + 58 * r
        out.append(
            rect(
                0,
                y,
                COLUMN,
                54,
                PAPER if not r else tint(MATCH, 0.95),
                LINE,
                5,
                'stroke-width=".7"',
            )
        )
        out.append(chip(4, y + 12, name, INK, 6.6, pad=3.6))
        out.append(rows(5, y + 27, note, 6.5, 7.8, fill=SOFT))
        for i, ((_, moved), share) in enumerate(zip(heads, shares, strict=True)):
            x = first + room * i
            out.append(story(moment, x + 4, y + 13, room - 9, moved, 6.6, seen).drawn())
            share_ = float(share.rstrip("%"))
            strong = share_ == max(float(s.rstrip("%")) for s in shares)
            out.append(
                say(
                    x + room - 6,
                    y + 50,
                    share,
                    9 if strong else 8,
                    INK,
                    "end",
                    700 if strong else 600,
                )
            )
    return svg(out, COLUMN, 128)


def apart(panels):
    """How alike two places are by one measure: one object, two look-alikes, anything else.

    `panels`: (title, note, values of report/space.py)."""
    wide, gap, top, high = 78, 9, 22, 38
    out = []
    for n, (title, note, v) in enumerate(panels):
        x0, edges = n * (wide + gap), v["edges"]
        last = n == len(panels) - 1
        out.append(say(x0, 8, title, 7.4, weight=700) + say(x0, 16.5, note, 6.5, SOFT))
        most = max(max(v[k]) for k in ("other", "one", "alike"))
        x, foot = scale(edges[0], edges[-1], x0, wide), top + high
        for name, fill, stroke, thick in (
            ("other", "#dfe4ec", "none", 0),
            ("one", tint(MATCH, 0.62), MATCH, 1.4),
            ("alike", "none", INK, 1.2),
        ):
            steps = []
            for i, share in enumerate(v[name]):
                level = foot - high * share / most
                steps += [(x(edges[i]), level), (x(edges[i + 1]), level)]
            if fill != "none":
                out.append(
                    shape([(x0, foot), *steps, (x0 + wide, foot)], fill, 'fill-opacity=".8"')
                )
            if thick:
                out.append(way(steps, stroke, thick))
        out.append(way([(x0, foot), (x0 + wide, foot)], SOFT, 0.7))
        out.append(say(x0, foot + 7.5, "different", 6.4, SOFT))
        out.append(say(x0 + wide, foot + 7.5, "alike", 6.4, SOFT, "end"))
        out.append(rect(x0, foot + 11, wide, 28, tint(MATCH, 0.90) if last else "#f1f4f9", r=4))
        big = f"{100 * v['auc'][1]:.0f}%"
        out.append(say(x0 + 5, foot + 24, big, 12, tint(MATCH, -0.15) if last else INK, weight=700))
        out.append(
            rows(x0 + 9 + wide_of(big, 12, 700), foot + 19, "told from a|look-alike", 6.4, 7)
        )
        right = f"best match right: {100 * v['right']:.0f}%"
        out.append(say(x0 + 5, foot + 35, right, 6.5, INK))
    y, at = foot + 50, 0
    for color, words, line in (
        (MATCH, "one object", False),
        (INK, "two look-alikes", True),
        ("#c7ced9", "two other objects", False),
    ):
        if line:
            out.append(way([(at, y - 2.4), (at + 7, y - 2.4)], color, 1.3))
        else:
            out.append(rect(at, y - 5, 6, 5.6, tint(color, 0.45) if color == MATCH else color, r=1))
        out.append(say(at + 9.5, y, words, 6.6))
        at += 9.5 + wide_of(words, 6.6) + 12
    return svg(out, COLUMN, y + 3)


def again(shares):
    """What one later depth picture says about an old place, and what the states are worth.

    `shares`: (state, words, share in real rooms, share in synthetic rooms)."""
    out, wide = [], COLUMN / 4
    cases_ = (
        ("looks through it", "empty", "seen empty"),
        ("something in front", "remembered", "hidden: no evidence"),
        ("outside the picture", "remembered", "no evidence"),
        ("no depth reading", "remembered", "no evidence"),
    )
    for n, (title, state, words) in enumerate(cases_):
        x, foot, tall = n * wide, 50, 21
        color = GONE if state == "empty" else KEPT
        out.append(rect(x + 1, 0, wide - 2, 67, PAPER, LINE, 4, 'stroke-width=".7"'))
        out.append(say(x + wide / 2, 9.4, title, 6.5, INK, "middle", 600))
        out.append(way([(x + 5, foot), (x + wide - 5, foot)], PALE, 0.9))
        out.append(rect(x + wide - 7.5, 15, 2.5, foot - 15, tint(SOFT, 0.2)))
        at = x + wide * 0.50
        line = f'fill="{color}" fill-opacity=".14" stroke="{color}" stroke-width=".9" '
        line += 'stroke-dasharray="2.2 1.5"'
        down, round_ = tall - 1, "a5.5 1.8 0 0 0"
        out.append(
            f'<path d="M{at:.2f} {foot - tall}v{down}{round_} 11 0v-{down}{round_} -11 0" {line}/>'
            f'<ellipse cx="{at + 5.5:.2f}" cy="{foot - tall}" rx="5.5" ry="1.8" {line}/>'
        )
        eye = (x + 9, 20)
        ends = {
            0: [(x + wide - 7.5, v) for v in (30, 36, 42)],
            1: [(x + wide * 0.34, v) for v in (30, 36, 42)],
            2: [(x + wide * 0.62, v) for v in (14.5, 17.5, 20.5)],
            3: [(x + wide * 0.40, v) for v in (28, 32.5, 37)],
        }[n]
        if n == 1:
            out.append(rect(x + wide * 0.34, 26, 6.5, foot - 26, "#dcc52c", r=0.8))
        for end in ends:
            dash = 'stroke-dasharray="1.6 1.5"' if n == 3 else ""
            out.append(way([eye, end], LOOK, 0.8, dash))
            if n < 2:
                out.append(dot(*end, 1.3, LOOK))
        if n == 3:
            out.append(say(x + wide * 0.40 + 1, 35, "?", 8, LOOK, weight=700))
        out.append(rect(eye[0] - 4.6, eye[1] - 3.4, 8.4, 6.8, INK, r=1.6))
        out.append(dot(*eye, 1.7, "#f2b632"))
        fill = tint(GONE, -0.15) if state == "empty" else SOFT
        out.append(say(x + wide / 2, 62, words, 6.4, fill, "middle", 600))
    # What the three states are worth.
    y0, first = 80, 92
    out.append(say(0, y0 + 1, "The object really is there:", 6.8, INK, weight=600))
    out += [
        say(first + 80 * i, y0 + 1, w, 6.6, SOFT)
        for i, w in enumerate(("real rooms", "synthetic rooms"))
    ]
    for r, (state, words, *found) in enumerate(shares):
        y = y0 + 8 + 11.5 * r
        color = {"now": NOW, "remembered": KEPT, "empty": GONE}[state]
        dash = "" if state == "now" else 'stroke-dasharray="2 1.4"'
        out.append(
            f'<ellipse cx="5" cy="{y + 4}" rx="4.6" ry="2.8" fill="{color}" fill-opacity=".22" '
            f'stroke="{color}" stroke-width=".9" {dash}/>'
        )
        out.append(say(13, y + 6.4, words, 6.9))
        for i, value in enumerate(found):
            x = first + 80 * i
            out.append(rect(x, y + 0.6, 50, 7, "#eef1f6", r=2))
            if value:
                out.append(bar(x, y + 0.6, 50 * value, 7, color))
            out.append(say(x + 54, y + 6.6, f"{100 * value:.0f}%", 7, weight=600))
    return svg(out, COLUMN, y0 + 8 + 11.5 * len(shares) + 1)


def pairs(panels, names, most):
    """Look-alikes linked wrongly after a gap.

    `panels`: (title, note, {system: (both exchanged, one wrong, any mistake in words)})."""
    first, step = 80, 12.6
    room = (COLUMN - first) / len(panels)
    out = []
    systems = list(panels[0][2])
    for i, system in enumerate(systems):
        y = 24 + step * i
        if system == "ours":
            out.append(rect(0, y - 1.8, COLUMN, step - 0.8, tint(MATCH, 0.93), r=2.5))
        out.append(rect(2, y + 1.5, 5.6, 5.6, WHO[system], r=1.4))
        out.append(say(10.5, y + 6.8, names[system], 6.9, weight=700 if system == "ours" else 400))
    for p, (title, note, found) in enumerate(panels):
        x = first + room * p
        out.append(say(x, 8, title, 6.8, weight=700) + say(x, 16.4, note, 6.4, SOFT))
        out.append(way([(x, 21), (x, 24 + step * len(systems) - 2)], SOFT, 0.7))
        k = (room - 26) / most
        for i, system in enumerate(systems):
            y, (both, one, words) = 24 + step * i, found[system]
            color = WHO[system]
            if both:
                out.append(rect(x, y + 0.6, both * k, 7.6, color))
            if one:
                out.append(rect(x + both * k, y + 0.6, one * k, 7.6, soft(color, 0.5)))
            heavy = 700 if system == "ours" else 400
            out.append(say(x + (both + one) * k + 2.5, y + 6.8, words, 6.9, weight=heavy))
    y = 24 + step * len(systems) + 8
    out.append(rect(first, y - 5, 5.6, 5.6, SOFT) + say(first + 8, y, "both exchanged", 6.6, SOFT))
    out.append(rect(first + 66, y - 5, 5.6, 5.6, soft(SOFT, 0.5)))
    out.append(say(first + 74, y, "one linked wrongly", 6.6, SOFT))
    return svg(out, COLUMN, y + 3)


def parts(panels, low=-4, high=14):
    """What each part is worth. `panels`: (title, [(name, middle or None, low, high)])."""
    first, step, top = 100, 11.2, 14
    room = (COLUMN - first) / len(panels)
    out = []
    for p, (title, found) in enumerate(panels):
        x0 = first + room * p + 3
        x = scale(low, high, x0, room - 26)
        foot = top + step * len(found)
        out.append(say(x(0) - 3, 7.5, title, 7.2, INK, weight=700))
        out.append(grid(x, top - 2, foot, (0, 5, 10), ("0", "+5", "+10")))
        out.append(way([(x(0), top - 2), (x(0), foot)], SOFT, 0.8))
        for i, (name, mid, a, b) in enumerate(found):
            y = top + step * i
            if not p:
                out.append(say(first - 5, y + 6.6, name, 6.9, INK, "end"))
            if mid is None:
                out.append(say(x(0) + 5, y + 6.4, "does not apply", 6.4, SOFT))
                continue
            certain = a > 0
            color = MATCH if certain else "#aeb8c7"
            out.append(way([(x(a), y + 4.3), (x(b), y + 4.3)], color, 2))
            out.append(dot(x(mid), y + 4.3, 2.7, color, 'stroke="white" stroke-width=".7"'))
            fill, heavy = (INK, 700) if certain else (SOFT, 400)
            out.append(say(x0 + room - 6, y + 6.7, signed(mid), 6.8, fill, "end", heavy))
    return svg(out, COLUMN, foot + 10)


def levels(panels, names, ticks, high, told=False, tall=50, wide=COLUMN):
    """Percent right step by step. `panels`: (title, steps, {system: shares}).

    `told`: the values of ours stand above its marks."""
    lines = 1 + ("|" in panels[0][0])
    first, top, gap = 14, 4 + 8 * lines, 6 if wide == COLUMN else 18
    room = (wide - first) / len(panels)
    y = scale(ticks[0], high, top + tall, -tall)
    out = []
    for p, (title, steps, found) in enumerate(panels):
        x0 = first + room * p
        out.append(rows(x0 + 1, 7.2, title, 6.7, 7.8, weight=600))
        for v in ticks:
            out.append(way([(x0, y(v)), (x0 + room - gap, y(v))], GRID, 0.6))
            if not p:
                out.append(say(x0 - 2.5, y(v) + 2.2, f"{v}", 6.4, SOFT, "end"))
        edge = max(6 if wide == COLUMN else 11, wide_of(steps[0], 6.4) / 2)
        far = max(5, wide_of(steps[-1], 6.4) / 2)
        long = room - gap - edge - far
        spots = [x0 + edge + long * i / (len(steps) - 1) for i in range(len(steps))]
        for system in reversed(found):
            points = [(a, y(100 * v)) for a, v in zip(spots, found[system], strict=True)]
            out.append(way(points, WHO[system], 2 if system == "ours" else 1.3))
            out += [ringed(*q, 2.6 if system == "ours" else 2, WHO[system]) for q in points]
            if told and system == "ours":
                before = found[system][0]
                for (a, b), v in zip(points, found[system], strict=True):
                    words = f"{100 * v:.0f}%"
                    beside = 6 if v < before else 0  # off the line where it falls
                    spot = min(a + beside, x0 + room - wide_of(words, 6.8, 700) / 2)
                    out.append(say(spot, b - 4.4, words, 6.8, INK, "middle", 700))
                    before = v
        for a, words in zip(spots, steps, strict=True):
            out.append(say(a, top + tall + 8.5, words, 6.4, SOFT, "middle"))
    foot = top + tall + 12
    short = {k: v.replace("ConceptGraphs", "CG") for k, v in names.items()}
    out.append(key(short, 0, foot + 8, 6.6, 8, list(panels[0][2])))
    return svg(out, wide, foot + 11)


def steps(panels, low=30, high=100):
    """From the first version to the final one. `panels`: (title, [(name, before, after)])."""
    first, step, top = 78, 12.4, 13
    room = (COLUMN - first) / len(panels)
    out = []
    for p, (title, found) in enumerate(panels):
        x0 = first + room * p + 4
        x = scale(low, high, x0, room - 48)
        out.append(say(x0, 7.5, title, 7.2, INK, weight=700))
        for i, (name, before, after) in enumerate(found):
            y = top + step * i + 5
            if not p:
                out.append(say(0, y + 2.4, name, 6.9))
            out.append(way([(x0, y), (x0 + room - 48, y)], GRID, 0.6))
            a, b = x(100 * before), x(100 * after)
            if b - a > 7:
                out.append(way([(a, y), (b - 2, y)], soft(MATCH, 0.45), 2.2))
            out.append(dot(a, y, 2.4, "white", f'stroke="{MATCH}" stroke-width="1.1"'))
            out.append(dot(b, y, 2.9, MATCH, 'stroke="white" stroke-width=".6"'))
            words = f"{100 * before:.0f} → {100 * after:.0f}%"
            grown = 100 * (after - before) >= 5
            fill, heavy = (INK, 700) if grown else (SOFT, 400)
            out.append(say(x0 + room - 6, y + 2.5, words, 6.8, fill, "end", heavy))
    foot = top + step * len(panels[0][1]) + 7
    out.append(dot(3, foot - 2.2, 2.4, "white", f'stroke="{MATCH}" stroke-width="1.1"'))
    out.append(say(8.5, foot, "first version", 6.6, SOFT))
    out.append(dot(59, foot - 2.2, 2.9, MATCH) + say(64.5, foot, "final version", 6.6, SOFT))
    return svg(out, COLUMN, foot + 3)


# -- single questions ------------------------------------------------------------------------


def verdict(x, y, kind, r=3.6):
    """Right, wrong, or an “unknown” that was not needed."""
    color = {"good": GOOD, "wrong": BAD, "none": PALE}[kind]
    marks = {
        "good": [[(x - 1.7, y + 0.1), (x - 0.5, y + 1.4), (x + 1.8, y - 1.4)]],
        "wrong": [
            [(x - 1.4, y - 1.4), (x + 1.4, y + 1.4)],
            [(x - 1.4, y + 1.4), (x + 1.4, y - 1.4)],
        ],
        "none": [[(x - 1.6, y), (x + 1.6, y)]],
    }[kind]
    look = 'stroke-linecap="round" stroke-linejoin="round"'
    return dot(x, y, r, color) + "".join(way(m, "white", 1.1, look) for m in marks)


def examples(cards, names):
    """The same pictures, one question, four systems.

    `cards`: (title, [(picture, words)], question, truth, [(system, answer, verdict)])."""
    gap, step = 6, 10.6
    wide = (FULL - gap * (len(cards) - 1)) / len(cards)
    room = (wide - 16 - 4) / 2
    tall = 0.75 * room
    top = 25.5
    high = top + tall + 19 + step * len(cards[0][4]) + 3
    out = []
    for n, (title, shown, question, truth, found) in enumerate(cards):
        x = n * (wide + gap)
        out.append(
            rect(x + 0.4, 0.4, wide - 0.8, high - 0.8, "white", LINE, 6, 'stroke-width=".9"')
        )
        out.append(say(x + 8, 12.4, title, 7.8, weight=700))
        for i, (picture, words) in enumerate(shown):
            left = x + 8 + i * (room + 4)
            out.append(photo(left, top, room, tall, picture, stroke=LINE, r=1.5))
            out.append(say(left, top - 3, words, 6.4, SOFT))
        y = top + tall + 11.5
        out.append(say(x + 8, y, question, 7.1, weight=600))
        out.append(say(x + wide - 8, y, truth, 7.1, SOFT, "end"))
        out.append(way([(x + 8, y + 3.6), (x + wide - 8, y + 3.6)], LINE, 0.7))
        for i, (system, answer, kind) in enumerate(found):
            y = top + tall + 24.2 + step * i
            heavy = 700 if system == "ours" else 400
            out.append(rect(x + 8, y - 5.2, 5.6, 5.6, WHO[system], r=1.4))
            out.append(say(x + 16.5, y, names[system], 6.9, weight=heavy))
            out.append(say(x + wide - 18.5, y, answer, 6.9, anchor="end", weight=heavy))
            out.append(verdict(x + wide - 11.6, y - 2.4, kind))
    return svg(out, FULL, high)


def fate(found):
    """What had become of the objects that a published matcher left unmatched, as one bar.

    `found`: (words, count, colour, ink)."""
    whole = sum(n for _, n, *_ in found)
    out, x, gap = [], 0.0, 1.6
    k = (COLUMN - gap * (len(found) - 1)) / whole
    for words, n, color, ink in found:
        wide = n * k
        out.append(rect(x, 0, wide, 21, color, r=2.5))
        out.append(say(x + wide / 2, 14.6, f"{n}", 10.5, ink, "middle", 700))
        # Two narrow parts side by side: their words turn away from each other.
        last = x + wide > COLUMN - 1
        narrow = wide < 30
        at, anchor = (x + 3, "start") if last and narrow else (x + wide - 3, "end")
        at, anchor = (at, anchor) if narrow else (x + wide / 2, "middle")
        out.append(rows(at, 30, words, 6.7, 8, anchor=anchor, fill=INK))
        x += wide + gap
    return svg(out, COLUMN, 41)


def fates(panels, names, kinds):
    """What became of all questions, at each system's own threshold.

    `panels`: (title, note, {system: [(kind, share)]}); `kinds`: {kind: (colour, words)}."""
    first, step = 80, 12.4
    room = (COLUMN - first) / len(panels)
    out, systems = [], list(panels[0][2])
    for i, system in enumerate(systems):
        y = 24 + step * i
        out.append(rect(2, y + 1.5, 5.6, 5.6, WHO[system], r=1.4))
        out.append(say(10.5, y + 6.8, names[system], 6.9, weight=700 if system == "ours" else 400))
    for p, (title, note, found) in enumerate(panels):
        x = first + room * p
        if title:
            out.append(say(x, 8, title, 7.1, weight=700))
        out.append(say(x, 16.4, note, 6.3, SOFT))
        for i, system in enumerate(systems):
            y, at, label = 24 + step * i, x, ""
            for kind, share in found[system]:
                wide = (room - 6) * share
                if wide > 0.3:
                    out.append(rect(at, y + 0.4, max(wide - 0.7, 0.3), 8, kinds[kind][0], r=0.8))
                if kind == "good" and wide > 0.3:
                    inside = wide > 15
                    place, ink = (at + 1.8, "white") if inside else (at + wide + 1.8, INK)
                    label = say(place, y + 6.6, f"{100 * share:.0f}%", 6.3, ink, weight=700)
                at += wide
            out.append(label)
    y, at = 24 + step * len(systems) + 8, 0
    for color, words in kinds.values():
        out.append(rect(at, y - 5, 5.6, 5.6, color, r=1) + say(at + 7.5, y, words, 6.5))
        at += 7.5 + wide_of(words, 6.5) + 7
    return svg(out, COLUMN, y + 3)
