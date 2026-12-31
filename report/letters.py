"""How wide the letters of the drawings are, so that words can be placed beside each other.

Hundredths of the font size, for Segoe UI in three weights, measured once with Pillow.
"""

LETTERS = "".join(chr(c) for c in range(32, 127)) + "“”‘’–—−×→·…≥≤±°"
WIDTHS = {
    400: """
27 28 39 59 54 82 80 23 30 30 42 68 22 40 22 39 54 54 54 54 54 54 54 54 54 54 22 22 68 68 68
45 96 64 57 62 70 51 49 69 71 27 36 58 47 90 75 75 56 75 60 53 52 69 62 93 59 55 57 30 38 30
68 42 27 51 59 46 59 52 31 59 57 24 24 50 24 86 57 59 59 59 35 42 34 57 48 72 46 48 45 30 24
30 68 38 38 23 23 50 100 68 68 86 22 73 68 68 68 38
""",
    600: """
28 30 44 59 56 84 72 26 33 33 43 69 24 40 24 41 56 40 56 56 58 56 56 54 56 56 24 24 69 69 69
44 96 67 60 62 72 52 50 70 74 29 40 61 49 92 77 76 58 76 62 54 55 70 64 97 62 58 59 33 40 33
69 42 29 52 60 47 60 53 34 60 58 26 26 52 26 89 58 60 60 60 37 43 36 58 51 76 50 51 46 33 28
33 69 43 43 26 26 50 100 69 69 86 24 81 70 70 69 38
""",
    700: """
28 33 49 59 58 87 85 29 37 37 46 71 27 40 27 44 58 58 58 58 58 58 58 58 58 58 27 27 71 71 71
44 95 70 64 62 74 53 52 71 77 32 44 65 51 96 79 76 61 76 65 56 59 72 67 100 66 61 61 37 44
37 71 42 31 54 62 48 62 54 38 62 60 28 28 56 28 92 60 61 62 62 40 44 39 60 54 80 55 54 48 37
33 37 71 49 49 29 29 50 100 71 71 86 27 91 71 71 71 38
""",
}
TABLE = {
    weight: dict(zip(LETTERS, map(int, words.split()), strict=True))
    for weight, words in WIDTHS.items()
}


def wide_of(words, size, weight=400):
    """How wide the words are at this size."""
    known = TABLE[weight]
    return size / 100 * sum(known.get(c, 56) for c in words)
