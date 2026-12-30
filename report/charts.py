"""The charts of the report, as SVG. They draw what they are given and read no file.

Text keeps the ink colours; a mark beside it carries the colour. One colour per system everywhere,
checked for colour-blind readers; grey is the required baseline.
"""

INK, SOFT, GRID = "#1f2937", "#6b7280", "#e5e7eb"
COLORS = {
    "ours": "#0b5cad",
    "persistence_map": "#d9730d",
    "greedy_map": "#1a9a6c",
    "last_sighting": "#8b929c",
}
WIDE = 660  # the width of the page's text, so sizes are what they say


def text_at(x, y, words, size=11, anchor="middle", fill=INK, extra=""):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" '
        f'fill="{fill}" {extra}>{words}</text>'
    )


def bold(x, y, words, size=11, anchor="start"):
    return text_at(x, y, words, size, anchor, extra='font-weight="600"')


def svg(parts, wide, high, width="100%"):
    return f'<svg viewBox="0 0 {wide:.0f} {high:.0f}" width="{width}">{"".join(parts)}</svg>'


def bar(x, y, long, high, color):
    """Square where it starts, rounded where it ends."""
    r = min(3, long)
    return (
        f'<path d="M{x:.1f} {y}h{long - r:.1f}q{r} 0 {r} {r}v{high - 2 * r}q0 {r} -{r} {r}'
        f'h-{long - r:.1f}z" fill="{color}"/>'
    )


def ranking(panels, names):
    """Bars side by side, one panel per kind of rooms, and how far the first system is ahead.

    `panels`: (title, {system: share or a remark in words}, {system: words for the lead}).
    """
    left, room, long = 142, 259, 112
    out = []
    for p, (title, shares, leads) in enumerate(panels):
        x = left + p * room
        out += [bold(x, 12, title), text_at(x, 27, "right at 80% coverage", 9.5, "start", SOFT)]
        out.append(text_at(x + 158, 27, "ours ahead, points", 9.5, "start", SOFT))
        out.append(f'<path d="M{x} 33V{38 + 24 * len(names)}" stroke="{SOFT}"/>')
        for i, (system, name) in enumerate(names.items()):
            y, share = 37 + 24 * i, shares[system]
            if not p:
                strong = 'font-weight="600"' if system == "ours" else ""
                out.append(text_at(left - 8, y + 12, name, 11, "end", extra=strong))
            if isinstance(share, str):
                out.append(text_at(x + 6, y + 12, share, 10, "start", SOFT))
                continue
            out.append(bar(x, y, long * share, 16, COLORS[system]))
            words = f"{100 * share:.1f}%"
            draw = bold if system == "ours" else text_at
            out.append(draw(x + long * share + 5, y + 12, words, 11, anchor="start"))
            if system in leads:
                out.append(text_at(x + 158, y + 12, leads[system], 10, "start"))
    return svg(out, WIDE, 40 + 24 * len(names))


def segments(parts):
    """One whole cut into parts: (name, count, fill, colour of the text on it)."""
    whole, x, out, names = sum(n for _, n, *_ in parts), 0.0, [], 0.0
    for name, n, fill, ink in parts:
        long = (WIDE - 2 * (len(parts) - 1)) * n / whole
        out.append(f'<rect x="{x:.1f}" y="0" width="{long:.1f}" height="26" rx="3" fill="{fill}"/>')
        words = f"{n} ({100 * n / whole:.0f}%)"
        out.append(text_at(x + long / 2, 17, words, 11, fill=ink))
        out.append(f'<rect x="{names:.1f}" y="35" width="10" height="10" rx="2" fill="{fill}"/>')
        out.append(text_at(names + 15, 44, name, 10.5, "start"))
        names += 38 + 5.6 * len(name)
        x += long + 2
    return svg(out, WIDE, 50)


def mistakes(panels, names, most):
    """Two kinds of mistake stacked: (title, {system: (first share, second share)}).
    `most` is the share that fills a panel."""
    left, room = 142, (WIDE - 142) / len(panels)
    out = []
    for p, (title, shares) in enumerate(panels):
        x, long = left + p * room, room - 74
        out += [bold(x, 12, title[0], 10.5), text_at(x, 25, title[1], 9.5, "start", SOFT)]
        out.append(f'<path d="M{x:.1f} 31V{36 + 22 * len(names)}" stroke="{SOFT}"/>')
        for i, (system, name) in enumerate(names.items()):
            y, (both, one) = 35 + 22 * i, shares[system]
            if not p:
                strong = 'font-weight="600"' if system == "ours" else ""
                out.append(text_at(left - 8, y + 11, name, 11, "end", extra=strong))
            a, b = long * both / most, long * one / most
            if a:
                out.append(
                    f'<rect x="{x:.1f}" y="{y}" width="{a:.1f}" height="14" fill="#374151"/>'
                )
            if b:
                gap = 1.5 if a else 0
                out.append(bar(x + a + gap, y, b, 14, "#b6bcc6"))
            words = f"{100 * both:.1f} + {100 * one:.1f}%"
            out.append(text_at(x + a + b + 6, y + 11, words, 10, "start"))
    return svg(out, WIDE, 38 + 22 * len(names))


def intervals(panels, low, high, step, left=150, head=""):
    """Differences in points with 95% intervals: (title, [(name, middle, low, high, words)]).
    `head` names the words written on the right."""
    room, side = (WIDE - left) / len(panels), 98
    rows = max(len(rows) for _, rows in panels)
    out, end = [], 24 + 21 * rows
    for p, (title, found) in enumerate(panels):
        start, long = left + p * room, room - side

        def x(v, start=start, long=long):
            return start + (v - low) / (high - low) * long

        out.append(bold(start, 11, title, 10.5))
        out.append(text_at(start + long + 8, 11, head, 9.5, "start", SOFT))
        for v in range(low, high + 1, step):
            color = SOFT if v == 0 else GRID
            out.append(f'<path d="M{x(v):.1f} 18V{end}" stroke="{color}"/>')
            out.append(text_at(x(v), end + 12, f"{v:+d}" if v else "0", 9, fill=SOFT))
        for i, (name, middle, a, b, words) in enumerate(found):
            y = 30 + 21 * i
            if not p:
                out.append(text_at(left - 10, y + 4, name, 10.5, "end"))
            if middle is None:
                out.append(text_at(start + long + 8, y + 4, words, 9.5, "start", SOFT))
                continue
            if not low <= a <= b <= high:
                raise SystemExit(f"FAILED: {title}, {name} does not fit the drawing")
            color = COLORS["ours"] if a > 0 or b < 0 else "#9ca3af"
            out.append(f'<path d="M{x(a):.1f} {y}H{x(b):.1f}" stroke="{color}" stroke-width="2"/>')
            out.append(f'<circle cx="{x(middle):.1f}" cy="{y}" r="4" fill="{color}"/>')
            out.append(text_at(start + long + 8, y + 4, words, 9.5, "start"))
    return svg(out, WIDE, end + 18)


def marker(shape, x, y, color):
    if shape == "full":
        return f'<circle cx="{x:.1f}" cy="{y}" r="4.5" fill="{color}"/>'
    if shape == "hollow":
        style = f'fill="white" stroke="{color}" stroke-width="2"'
        return f'<circle cx="{x:.1f}" cy="{y}" r="4" {style}/>'
    return f'<path d="M{x - 5:.1f} {y}l5 -5l5 5l-5 5z" fill="{color}"/>'


def shifts(kinds, rows, low, high, wide=WIDE):
    """One line per system with a mark per condition. `kinds`: (shape, words) in the order of the
    values; `rows`: (system, name, values as shares). Labels that would touch go below."""
    left, right = 142, 20
    x = lambda v: left + (100 * v - low) / (high - low) * (wide - left - right)  # noqa: E731
    out, at, end = [], float(left), 26 + 34 * len(rows)
    for shape, words in kinds:
        out += [marker(shape, at + 5, 8, SOFT), text_at(at + 15, 12, words, 10, "start")]
        at += 32 + 5.3 * len(words)
    for v in range(low, high + 1, 10):
        out.append(f'<path d="M{x(v / 100):.1f} 24V{end}" stroke="{GRID}"/>')
        out.append(text_at(x(v / 100), end + 12, f"{v}%", 9, fill=SOFT))
    for i, (system, name, values) in enumerate(rows):
        y, color = 44 + 34 * i, COLORS[system]
        strong = 'font-weight="600"' if system == "ours" else ""
        out.append(text_at(left - 8, y + 4, name, 11, "end", extra=strong))
        a, b = min(values), max(values)
        out.append(
            f'<path d="M{x(a):.1f} {y}H{x(b):.1f}" stroke="{color}" stroke-opacity=".35" '
            'stroke-width="2"/>'
        )
        above = float("-inf")  # where the last label above the line stands
        for v, (shape, _) in sorted(zip(values, kinds, strict=True), key=lambda pair: pair[0]):
            free = x(v) - above > 24
            above = x(v) if free else above
            out.append(marker(shape, x(v), y, color))
            out.append(text_at(x(v), y + (-8 if free else 16), f"{100 * v:.1f}", 9))
    return svg(out, wide, end + 16)


def curves(title, found):
    """Share of right answers against the share answered: {system: (x values, y values)}."""
    w, h, left, top = 330, 215, 42, 24
    x = lambda v: left + v * (w - left - 12)  # noqa: E731
    y = lambda v: top + (1 - (v - 0.4) / 0.6) * (h - top - 36)  # noqa: E731
    out = [bold(w / 2, 13, title, 11.5, "middle")]
    for v in (0.4, 0.6, 0.8, 1.0):
        out.append(f'<path d="M{x(0)} {y(v)}H{x(1)}" stroke="{GRID}"/>')
        out.append(text_at(x(0) - 5, y(v) + 4, f"{100 * v:.0f}%", 10, "end"))
    for v in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        out.append(text_at(x(v), h - 22, f"{100 * v:.0f}%", 10))
    out.append(f'<path d="M{x(0.8)} {top}V{y(0.4)}" stroke="{SOFT}" stroke-dasharray="4 3"/>')
    out.append(text_at(x(0.5), h - 6, "share of questions answered", 10))
    for system, (across, up) in reversed(found.items()):
        keep = [(i, j) for i, j in zip(across, up, strict=True) if i > 0.03 and j >= 0.4]
        path = "L".join(f"{x(i):.1f} {y(j):.1f}" for i, j in keep)
        wide = 2.4 if system == "ours" else 1.8
        out.append(
            f'<path d="M{path}" fill="none" stroke="{COLORS[system]}" stroke-width="{wide}" '
            'stroke-linejoin="round"/>'
        )
    return svg(out, w, h, w)


def legend(names, colors=None):
    marks = colors or COLORS
    return (
        '<p class="legend">'
        + "".join(
            f'<span><i style="background:{c}"></i>{names[s]}</span>' for s, c in marks.items()
        )
        + "</p>"
    )


def levels(panels, low, high):
    """Right answers while one thing gets worse. `panels`: (title, words under the steps,
    {system: values as shares}). The values of the first two systems are written beside them."""
    left, gap, top, tall = 30, 20, 26, 104
    room, out = (WIDE - left - gap * (len(panels) - 1)) / len(panels), []
    y = lambda v: top + tall * (high - 100 * v) / (high - low)  # noqa: E731
    for p, (title, steps, found) in enumerate(panels):
        start = left + p * (room + gap)
        x = [start + 14 + i * (room - 28) / (len(steps) - 1) for i in range(len(steps))]
        out.append(bold(start, 11, title, 10.5))
        for v in range(low, high + 1, 10):
            out.append(f'<path d="M{start:.1f} {y(v / 100):.1f}h{room:.1f}" stroke="{GRID}"/>')
            if not p:
                out.append(text_at(left - 5, y(v / 100) + 3, f"{v}%", 9, "end", SOFT))
        for at, words in zip(x, steps, strict=True):
            out.append(text_at(at, top + tall + 13, words, 9, fill=SOFT))
        for n, (system, values) in enumerate(found.items()):
            if not all(low <= 100 * v <= high for v in values):
                raise SystemExit(f"FAILED: {title}, {system} does not fit the drawing")
            way = "L".join(f"{a:.1f} {y(v):.1f}" for a, v in zip(x, values, strict=True))
            style = f'fill="none" stroke="{COLORS[system]}" stroke-width="2"'
            out.append(f'<path d="M{way}" {style}/>')
            for a, v in zip(x, values, strict=True):
                out.append(f'<circle cx="{a:.1f}" cy="{y(v):.1f}" r="3" fill="{COLORS[system]}"/>')
                if n < 2:
                    out.append(text_at(a, y(v) - 6, f"{100 * v:.0f}", 9))
    return svg(out, WIDE, top + tall + 18)
