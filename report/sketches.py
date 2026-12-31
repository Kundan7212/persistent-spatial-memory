"""The smaller drawings of the report, as SVG in points. They draw what they are given.

Same measures and style as plates.py: 516 units across the page, 252 in one column.
"""

from itertools import pairwise
from math import exp

from graphs import BAD, GRID, WHO, bar, ringed
from letters import wide_of
from plates import (
    ANSWER,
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
    lock,
    photo,
    rect,
    rows,
    say,
    svg,
    way,
)
from scene import INK, Scene, tint

ROOM = (0.0, 0.0, 2.3, 1.5)  # the small rooms of `hard`, in metres


def bin_at(x, y, r=0.21, high=0.62):
    return (x - r, y - r, 0.0), (x + r, y + r, high)


def hard(pictures):
    """Five reasons why boxes in single pictures are not enough.

    `pictures`: four frames in the order of time, the last two later than the question."""
    gap, tall = 7, 66
    wide = (FULL - 4 * gap) / 5
    cards = (
        ("Look-alikes", "Two identical bins: which|one was here before?"),
        ("Out of sight", "Not in the picture does|not mean that it is gone."),
        ("Moved or removed", "The last known place|may be out of date."),
        ("Missed by the detector", "It stands in the picture,|but no box says so."),
        ("No look into the future", "An answer may use only|what was seen by then."),
    )
    out = []
    for n, (title, words) in enumerate(cards):
        x = n * (wide + gap)
        out.append(rect(x + 0.4, 0.4, wide - 0.8, tall + 34, "white", LINE, 6, 'stroke-width=".9"'))
        out.append(rect(x + 0.9, 0.9, wide - 1.8, tall - 3, PAPER, r=5.6))
        out.append(say(x + 7, tall + 9.5, title, 7.4, weight=700))
        out.append(rows(x + 7, tall + 19.3, words, 6.6, 8.4, fill=SOFT))
        if n == 4:
            continue
        s = Scene(ROOM, x + 5, 18.5, wide - 11, -24)
        s.floor(step=0.5)
        one, two = bin_at(0.72, 0.80), bin_at(1.55, 0.72)
        if n == 0:
            s.thing("bin", *one).thing("bin", *two)
            s.badge(*one, "A", A, 7.6).badge(*two, "?", MATCH, 7.6)
        elif n == 1:
            hidden = bin_at(0.95, 1.18)
            s.view((0.22, 0.32), (0.99, 0.12), 0.30, 0.85, name="hard").thing(
                "bin", *hidden, "remembered"
            )
            s.camera().badge(*hidden, "?", MATCH, 7.6)
        elif n == 2:
            s.thing("bin", *bin_at(0.58, 0.86), "empty").thing("bin", *two)
            s.arc((0.58, 0.86), (1.42, 0.80), MATCH, 0.55, 1.5)
        else:
            s.out += [s.bin(*one), s.bin(*two)]
        out.append(s.drawn())
        if n == 3:
            for (low, high), color, more in (
                (one, A, 'stroke-width="1.3"'),
                (two, SOFT, 'stroke-width=".9" stroke-dasharray="2 1.6"'),
            ):
                (a, foot), (_, top) = (
                    s.spot((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, z) for z in (0, high[2])
                )
                r = s.k * 0.21
                out.append(
                    rect(a - r - 2, top - 5.5, 2 * r + 4, foot - top + 11, "none", color, 0.8, more)
                )
            out.append(say(x + wide - 8, 11.5, "no box", 6.4, SOFT, "end"))
            out.append(
                flow((x + wide - 17, 14), (x + wide - 24, 22.5), color=SOFT, wide=0.8, size=3)
            )
    x = 4 * (wide + gap)
    for i, picture in enumerate(pictures):
        known = i < 2
        left = x + 7 + 20.6 * i + (5 if not known else 0)
        pale = "" if known else 'opacity=".28"'
        out.append(photo(left, 25, 18.6, 14, picture, pale, "white" if known else "none", 1.2))
    bar_ = x + 7 + 41.2 + 1.6
    out.append(way([(bar_, 17), (bar_, 47)], INK, 2.4, 'stroke-linecap="round"'))
    out.append(dot(bar_ + 22.6, 32, 6.6, "white") + lock(bar_ + 22.6, 31))
    out.append(say(bar_, 57, "question", 6.4, SOFT, "middle"))
    return svg(out, FULL, tall + 35)


def asked(cards):
    """What goes in and what comes out, one card per question.

    `cards`: (question, two pictures, words below them, answer, how sure, rows of (name, words))."""
    gap, top = 8, 21
    wide = (FULL - gap * (len(cards) - 1)) / len(cards)
    room = (wide - 16 - 4) / 2
    tall, out = 0.75 * room, []
    high = top + tall + 57
    for n, (question, pictures, below, answer, sure, facts) in enumerate(cards):
        x = n * (wide + gap)
        out.append(
            rect(x + 0.4, 0.4, wide - 0.8, high - 0.8, "white", LINE, 6, 'stroke-width=".9"')
        )
        out.append(say(x + 8, 13.6, question, 7.8, weight=700))
        for i, (picture, words) in enumerate(zip(pictures, below, strict=True)):
            left = x + 8 + i * (room + 4)
            out.append(photo(left, top, room, tall, picture, stroke=LINE, r=1.5))
            out.append(say(left, top + tall + 8.2, words, 6.2, SOFT))
        y = top + tall + 24
        out.append(rect(x + 8, y - 9.6, wide - 16, 37, tint(ANSWER, 0.94), r=4))
        out.append(chip(x + 13, y + 0.2, answer, ANSWER, 7.8))
        out.append(say(x + wide - 13, y + 2.8, sure, 7, INK, "end", 600))
        for i, (name, words) in enumerate(facts):
            at = y + 14 + 8.8 * i
            out.append(say(x + 14, at, name, 6.5, SOFT) + say(x + 45, at, words, 6.5))
    return svg(out, FULL, high)


def road(stations):
    """The work as a river: (title, large words, small words, sections, whether it is a test)."""
    step, y = FULL / len(stations), 15.0
    at = [(step * (i + 0.5), y + (2.6 if i % 2 else -2.6)) for i in range(len(stations))]
    (x0, y0), (x1, y1) = at[0], at[-1]
    path = f"M0 {y}C{step * 0.2:.1f} {y} {x0 - step * 0.2:.1f} {y0} {x0:.1f} {y0}"
    for (a, b), (c, d) in pairwise(at):
        path += f"C{(a + c) / 2:.1f} {b} {(a + c) / 2:.1f} {d} {c:.1f} {d}"
    path += f"C{x1 + step * 0.2:.1f} {y1} {FULL - step * 0.2:.1f} {y} {FULL} {y}"
    out = [
        '<linearGradient id="river" x1="0" x2="1">'
        f'<stop offset="0" stop-color="{tint(MATCH, 0.86)}"/>'
        f'<stop offset="1" stop-color="{MATCH}"/></linearGradient>',
        f'<path d="{path}" fill="none" stroke="url(#river)" stroke-width="7"/>',
    ]
    for i, ((x, b), (title, large, words, where, test)) in enumerate(
        zip(at, stations, strict=True), 1
    ):
        out.append(dot(x, b, 8.6, "white") + dot(x, b, 7.4, MATCH if test else tint(MATCH, -0.35)))
        out.append(say(x, b + 3, i, 8.4, "white", "middle", 700))
        out.append(say(x, 37, title, 7.4, INK, "middle", 700))
        out.append(say(x, 49.5, large, 9.6, MATCH, "middle", 700))
        out.append(rows(x, 58.8, words, 6.3, 7.9, anchor="middle", fill=INK))
        out.append(say(x, 58.8 + 7.9 * 3 + 0.6, where, 6.2, PALE, "middle"))
    return svg(out, FULL, 86)


def rules(found):
    """What was found, the rule that follows, the part of the method, and what it is worth.

    `found`: rows of four cells (large words, small words)."""
    heads = (
        ("Found in real rooms", LOOK, 132),
        ("Rule for the design", INK, 110),
        ("Part of the method", MATCH, 122),
        ("What it is worth today", ANSWER, 122),
    )
    gap, high, out = (FULL - sum(w for *_, w in heads)) / 3, 34, []
    for n, cells in enumerate(found):
        x, y = 0.0, 14 + n * (high + 6)
        for i, ((large, words), (head, color, wide)) in enumerate(zip(cells, heads, strict=True)):
            if not n:
                out.append(say(x + 1, 8, head, 6.8, SOFT))
            out.append(rect(x, y, wide, high, tint(color, 0.94 if color != INK else 0.95), r=4))
            out.append(rect(x, y, 2.6, high, color, r=1.3))
            size = 9.6 if i in (0, 3) else 8.0
            out.append(
                say(x + 8.5, y + 11.6, large, size, color if i in (0, 3) else INK, weight=700)
            )
            out.append(rows(x + 8.5, y + 20.6, words, 6.5, 8.2))
            x += wide
            if i < 3:
                out.append(
                    flow((x + 1.6, y + high / 2), (x + gap - 1.2, y + high / 2), size=3.6, wide=1)
                )
            x += gap
    return svg(out, FULL, 14 + len(found) * (high + 6) - 6)


def future(cases):
    """The same question while everything after it is changed: (words, marks of later frames)."""
    step, out = (FULL + 10) / len(cases), []
    for n, (words, marks) in enumerate(cases):
        x = step * n
        wide = step - 10
        out.append(rect(x + 0.4, 0.4, wide - 0.8, 52.2, PAPER, LINE, 5, 'stroke-width=".8"'))
        out.append(say(x + 8, 11.6, words, 7, weight=600))
        for i in range(4):
            out.append(
                rect(
                    x + 8 + 12.4 * i,
                    17,
                    10.4,
                    13,
                    tint(MATCH, 0.80),
                    MATCH,
                    1.6,
                    'stroke-width=".7"',
                )
            )
        out.append(way([(x + 60.6, 14.6), (x + 60.6, 32.4)], INK, 2.2, 'stroke-linecap="round"'))
        for i, mark in enumerate(marks):
            left = x + 65 + 12.4 * i
            fill = {"": "white", "!": tint(BAD, 0.86)}.get(mark, "white")
            dash = 'stroke-width=".7"' + (' stroke-dasharray="1.8 1.6"' if not mark else "")
            out.append(rect(left, 17, 10.4, 13, fill, PALE, 1.6, dash))
            out.append(say(left + 5.2, 26.2, mark, 7, SOFT, "middle"))
        out.append(
            chip(x + wide / 2, 42.6, "same answer, byte for byte", ANSWER, 6.6, anchor="middle")
        )
    return svg(out, FULL, 53)


def chance(found, curves, limit):
    """From the weight of the explanations to an answer, for one question at two moments.

    `found`: (when, words, share, box, doubt, together, calibrated, answer, whether it is given).
    `curves`: for each of them the points of its curve. `limit`: the threshold."""
    at, out, high = (152, 199, 246, 297, 349), [], 25
    heads = (
        "explanations|that agree",
        "box is in|its place",
        "doubt about|the place",
        "|together",
        "after|the curve",
    )
    out += [
        rows(x, 7, head, 6.4, 7.6, anchor="middle", fill=SOFT)
        for x, head in zip(at, heads, strict=True)
    ]
    for n, (when, words, *values, answer, given) in enumerate(found):
        y = 20 + (high + 5) * n
        out.append(rect(0.4, y, 418, high, PAPER, LINE, 5, 'stroke-width=".8"'))
        out.append(chip(6, y + high / 2, when, INK, 6.8))
        out.append(say(12 + wide_of(when, 6.8, 600) + 9, y + high / 2 + 2.5, words, 6.8))
        for x, value, sign in zip(at, values, ("", "×", "×", "=", "→"), strict=True):
            strong = sign in ("=", "→")
            out.append(say(x, y + high / 2 + 3, value, 8.6, INK, "middle", 700 if strong else 400))
            if sign:
                out.append(say(x - 24, y + high / 2 + 3, sign, 8.6, SOFT, "middle"))
        out.append(chip(395, y + high / 2, answer, ANSWER if given else SOFT, 7, anchor="middle"))
    left, top, size = 446, 8, 66
    x = lambda v: left + size * v  # noqa: E731
    y = lambda v: top + size * (1 - v)  # noqa: E731
    out.append(rect(left, top, size, size, "white", GRID))
    out.append(rect(left, top, size, size * (1 - limit), tint(ANSWER, 0.90)))
    out.append(way([(x(0), y(limit)), (x(1), y(limit))], ANSWER, 0.9, 'stroke-dasharray="2.4 2"'))
    for curve, (*_, given) in zip(curves, found, strict=True):
        out.append(
            way([(x(a), y(b)) for a, b in curve], tint(ANSWER, -0.1) if given else PALE, 1.4)
        )
    for *_, together, calibrated, _, given in found:
        a, b = (int(v.rstrip("%")) / 100 for v in (together, calibrated))
        out.append(ringed(x(a), y(b), 2.8, ANSWER if given else SOFT))
    out.append(say(left + 4, top + 8.4, "answer", 6.6, tint(ANSWER, -0.2)))
    out.append(say(left + size - 3.5, top + size - 4, "“unknown”", 6.6, SOFT, "end"))
    out.append(say(left + size / 2, top + size + 8, "together", 6.4, SOFT, "middle"))
    out.append(say(left - 3, y(limit) + 2.2, f"{100 * limit:.0f}%", 6.4, SOFT, "end"))
    return svg(out, FULL, 83)


def side(gap, first, second, share):
    """Left or right: two places along the x axis of the room, each with its error, in metres."""
    foot, scale, middle, out = 57, 285, 92, []
    out.append(flow((2, foot), (COLUMN - 1, foot), size=3.8, wide=1))
    out.append(say(COLUMN - 1, foot + 9, "x axis of the room", 6.4, SOFT, "end"))
    for at, error, color, letter in ((0, first, A, "A"), (gap, second, B, "B")):
        x = middle + scale * at
        line = [(x + scale * error * v / 10, foot - 36 * exp(-v * v / 200)) for v in range(-27, 28)]
        area = "L".join(f"{a:.1f} {b:.1f}" for a, b in line)
        out.append(f'<path d="M{area}z" fill="{color}" fill-opacity=".15" stroke="{color}"/>')
        out.append(way([(x, foot), (x, foot - 36)], color, 0.9, 'stroke-dasharray="2 2"'))
        out.append(rect(x - 4.4, foot - 49, 8.8, 8.8, color, r=2.3))
        out.append(say(x, foot - 42.1, letter, 7, "white", "middle", 700))
    words = f"{100 * gap:.0f} cm apart, errors {100 * first:.0f} and {100 * second:.0f} cm:"
    out.append(say(0, foot + 18.5, words, 6.8, SOFT))
    out.append(
        say(wide_of(words, 6.8) + 4, foot + 18.5, f"A is left of B with {share}", 6.8, weight=700)
    )
    return svg(out, COLUMN, foot + 21)


def tally(found, names):
    """What the questions contain: (words, share in real rooms, share in synthetic rooms)."""
    left, step, colors = 88, 13.8, (INK, "#9fb3cf")
    at = lambda v: 150 * v / 0.8  # noqa: E731
    out, x = [], left
    for name, color in zip(names, colors, strict=True):
        out.append(rect(x, 2, 5.6, 5.6, color, r=1.4) + say(x + 8, 7, name, 6.6))
        x += 8 + wide_of(name, 6.6) + 10
    for i, (words, *shares) in enumerate(found):
        y = 13 + step * i
        out.append(say(left - 5, y + 7, words, 6.8, anchor="end"))
        for k, (share, color) in enumerate(zip(shares, colors, strict=True)):
            out.append(bar(left, y + 5.6 * k, at(share), 4.6, color))
            out.append(
                say(left + at(share) + 2.5, y + 5.6 * k + 4.4, f"{100 * share:.0f}%", 6, SOFT)
            )
    foot = 13 + step * len(found) - 1
    out.append(way([(left, 11), (left, foot)], SOFT, 0.8))
    return svg(out, COLUMN, foot + 1)


def carried(groups, left=122):
    """Bars in groups: (title, the longest, [(words, value, colour, label)])."""
    step, out, y = 10.8, [], 0.0
    for title, most, found in groups:
        out.append(say(0, y + 7.4, title, 7, weight=700))
        y += 12
        for words, value, color, label in found:
            heavy = 700 if color in (WHO["ours"], LOOK) else 400
            out.append(say(left - 5, y + 6.6, words, 6.7, anchor="end", weight=heavy))
            long = (COLUMN - left - 34) * value / most
            out.append(bar(left, y + 0.8, long, 7.2, color))
            out.append(say(left + long + 3, y + 6.6, label, 6.7, weight=heavy))
            y += step
        out.append(way([(left, y - step * len(found) - 1), (left, y)], SOFT, 0.8))
        y += 5
    return svg(out, COLUMN, y - 4)


# -- the page around the drawings ------------------------------------------------------------


def floor(wide=595, high=262, step=26):
    """The tiles of the scenes as a faint pattern, for the cover."""
    out = []
    for i in range(-14, 40):
        x = i * step * 1.55
        out.append(way([(x, high), (x + high * 1.62, 0)], "white", 0.5))
        out.append(way([(x, 0), (x + high * 1.62, high)], "white", 0.5))
    return (
        f'<svg class="floor" viewBox="0 0 {wide} {high}" preserveAspectRatio="none">'
        f'<g opacity=".055">{"".join(out)}</g></svg>'
    )


def icon(kind):
    """A small mark for each contribution."""
    out = [rect(0, 0, 26, 26, tint(MATCH, 0.90), r=7)]
    if kind == "labels":  # right or not, and could anybody know
        out.append(way([(5, 9.5), (8, 12.8), (13, 6.4)], ANSWER, 2, 'stroke-linecap="round"'))
        out.append(say(18.4, 20.6, "?", 11.5, MATCH, "middle", 700))
        out.append(way([(6.5, 20.5), (20, 6)], PALE, 0.9))
    elif kind == "stories":  # one place, several ways on
        for y, color in ((6, PALE), (13, MATCH), (20, PALE)):
            out.append(
                f'<path d="M6 13C13 13 12 {y} 20 {y}" fill="none" stroke="{color}" '
                f'stroke-width="{2 if color == MATCH else 1.3}"/>'
            )
            out.append(dot(20.4, y, 2.3, color))
        out.append(dot(6, 13, 2.9, INK))
    elif kind == "space":  # evidence for and against
        out.append(way([(13, 4.5), (13, 21.5)], INK, 1))
        for y, long in ((5.6, 8), (10.6, 5), (15.6, -7)):
            out.append(
                rect(
                    13 if long > 0 else 13 + long,
                    y,
                    abs(long),
                    3.6,
                    MATCH if long > 0 else LOOK,
                    r=1,
                )
            )
    else:  # the same for everybody
        out.append(way([(13, 5), (13, 21)], INK, 1.4) + way([(8.5, 21), (17.5, 21)], INK, 1.4))
        out.append(way([(5.5, 8), (20.5, 8)], INK, 1.4))
        for x, color in ((5.5, MATCH), (20.5, LOOK)):
            out.append(way([(x, 8), (x - 3, 15), (x + 3, 15), (x, 8)], color, 0.9))
            out.append(f'<path d="M{x - 3.6} 15a3.6 2.6 0 0 0 7.2 0z" fill="{color}"/>')
    return svg(out, 26, 26)
