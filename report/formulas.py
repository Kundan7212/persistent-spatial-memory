"""The formulas of the method for the report, as MathML. The paper has the same ones in LaTeX."""


def token(part):
    """A letter or word, a number, or a sign; what is marked up already stays as it is."""
    if part.startswith("<"):
        return part
    if part[0].isdigit():
        return f"<mn>{part}</mn>"
    if part.replace("′", "").isalpha() or part in ("π", "Φ", "ℓ", "κ", "τ"):
        return f"<mi>{part}</mi>"
    if part in "(),":
        return (
            f'<mo stretchy="false" lspace="0" rspace="{".25em" if part == "," else 0}">{part}</mo>'
        )
    return f"<mo>{part}</mo>"


def grown(*inside):
    """Brackets as high as what they hold."""
    left, right = (f'<mo lspace="0" rspace="0">{b}</mo>' for b in "()")
    return row(left, *inside, right)


def row(*parts):
    return f"<mrow>{''.join(token(p) for p in parts)}</mrow>"


def sub(what, below):
    return f"<msub>{token(what)}{token(below)}</msub>"


def power(what, above):
    return f"<msup>{token(what)}{token(above)}</msup>"


def frac(above, below):
    return f"<mfrac>{token(above)}{token(below)}</mfrac>"


def under(what, below):
    return f"<munder>{token(what)}{token(below)}</munder>"


def of(name, *inside):
    """name(a, b)"""
    listed = [x for i in inside for x in (",", i)][1:]
    return row(name, "(", *listed, ")")


def many(*what):
    """The number of things of a kind: |{ ... }|"""
    return row("|", "{", *what, "}", "|")


def shown(*parts):
    return f'<math display="inline">{row(*parts)}</math>'


TEXT, SPACE = "<mtext>{}</mtext>".format, '<mspace width=".2em"/>'
JOIN, LOG = of("Δ", "b", "g"), of("ℓ", "a", "b")
BOX, PLACE = sub("S", "b"), sub("S", "p")


def rows():
    """(what it decides, the formula, in words)"""
    old = row("x", "∈", PLACE, ":")
    sums = [power("e", of(sub("ℓ", TEXT(k)), "a", "b")) for k in ("still", "moved")]
    score = sub("s", "h")
    return (
        (
            "A box joins a place",
            shown(
                of("fit", "b", "p"),
                "=",
                frac(many("x", "∈", BOX, ":", "x", "→", "p"), row("|", BOX, "|")),
                "+",
                of("IoU", "b", of("π", PLACE)),
            ),
            "Share of its surface points nearest to the place, plus the overlap of the "
            "outlines. One to one; at 0.2 or less, a new place.",
        ),
        (
            "A place was seen empty",
            shown(
                frac(
                    many(old, of("D", "x"), ">", of("z", "x"), "+", TEXT("10 cm")),
                    many(old, of("D", "x"), ">", "0"),
                ),
                ">",
                "0.8",
            ),
            "Most of the depth D measured now lies behind the old surface z: in two pictures "
            "that show 60% of the place or more.",
        ),
        (
            "Two places show one object",
            shown(
                LOG,
                "=",
                "log",
                SPACE,
                "(",
                sums[0],
                "+",
                sums[1],
                ")",
            ),
            "Between two visits the thing may have stayed or moved: both odds are added. −30 "
            "if one picture has a box for each.",
        ),
        (
            "Each of the three sums",
            shown(
                of(sub("ℓ", "r"), "a", "b"),
                "=",
                sub("w", "r"),
                "·",
                of(sub("φ", "r"), "a", "b"),
                "+",
                sub("β", "r"),
            ),
            "Fitted weights times what is measured: overlap, gap, distance, height, size, "
            "colours, old place seen empty.",
        ),
        (
            "A place joins an object",
            shown(
                JOIN,
                "=",
                under("max", row("a", "∈", "g")),
                LOG,
                "+",
                under("∑", TEXT("same visit")),
                "min",
                "(",
                "0",
                ",",
                LOG,
                ")",
            ),
            "The best link to a place of the object, less all that speaks against it in the "
            "same visit.",
        ),
        (
            "Weight of an explanation",
            shown(
                sub("w", "h"),
                "=",
                frac(power("e", score), row(under("∑", "h′"), power("e", sub("s", "h′")))),
                ",&ensp;",
                score,
                "=",
                "∑",
                JOIN,
                "−",
                "κ",
                "·",
                TEXT("new objects"),
            ),
            "All links added up, less a cost for every object new after the first visit. "
            "The 100 best stay.",
        ),
        (
            "Left or right",
            shown(
                TEXT("P(left)"),
                "=",
                "Φ",
                grown(
                    frac(
                        row(sub("x", "B"), "−", sub("x", "A")),
                        f"<msqrt>{row(*_errors())}</msqrt>",
                    )
                ),
                ",&ensp;",
                "ε",
                "=",
                TEXT("4 cm"),
                "+",
                frac(TEXT("width"), row("4", "<msqrt><mi>n</mi></msqrt>")),
            ),
            "For the likeliest pair of last places. The error ε shrinks with the number of "
            "pictures n (at most 6 count).",
        ),
        (
            "An answer, or “unknown”",
            shown(
                TEXT("logit"),
                SPACE,
                "<mover><mi>p</mi><mo>^</mo></mover>",
                "=",
                "α",
                SPACE,
                TEXT("logit"),
                SPACE,
                "c",
                "+",
                "β",
                "+",
                sub("δ", TEXT("reason")),
                ",&ensp;",
                "<mover><mi>p</mi><mo>^</mo></mover>",
                "≥",
                "τ",
            ),
            "The confidence c goes through a small curve, one per type of question, and must "
            "reach the threshold τ.",
        ),
    )


def _errors():
    square = "<msubsup><mi>ε</mi><mi>{}</mi><mn>2</mn></msubsup>".format
    return square("A"), "+", square("B")


def choice():
    """What the weights are fitted on: the choice among all known objects and a new one."""
    others = row(under("∑", "g′"), power("e", of("Δ", "b", "g′")))
    new = power("e", row("−", "κ"))
    return shown(
        of("P", row("g", "|", "b")),
        "=",
        frac(power("e", JOIN), row(new, "+", others)),
        ",&ensp;",
        of("P", row(TEXT("new"), "|", "b")),
        "=",
        frac(new, row(new, "+", others)),
    )
