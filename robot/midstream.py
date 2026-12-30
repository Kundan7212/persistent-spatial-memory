"""Start reading a deflate stream in the middle.

The robot recordings are single files of 1.1 to 2.3 GB inside a zip archive, and we need one picture
in ten. Deflate has no index, but its blocks can be found again:

1. Try every bit as the start of a block with its own Huffman tables. Nearly all positions fail the
   format's own rules; the first that also decodes for a while is taken.
2. A block may copy from the 32 KB before it, which we do not have. So the data is decoded twice,
   with two guesses for these 32 KB that differ in every byte. Where both results agree, the byte
   does not depend on the guess. After a few hundred KB no byte depends on it any more.
"""

from __future__ import annotations

import zlib

import numpy as np

GUESSES = (bytes(32768), b"\xff" * 32768)
STEP = 4096  # bytes given to the decoder at a time; the place of a byte is known to this precision


def candidates(piece: bytes) -> np.ndarray:
    """Bit positions at which a block with its own Huffman tables could begin."""
    bits = np.unpackbits(np.frombuffer(piece, np.uint8), bitorder="little").astype(np.int32)
    at = np.arange(max(0, len(bits) - 80))
    at = at[(bits[at] == 0) & (bits[at + 1] == 0) & (bits[at + 2] == 1)]  # not the last; type 2

    def value(start: int, count: int) -> np.ndarray:
        return sum(bits[at + start + i] << i for i in range(count))

    at = at[(value(3, 5) <= 29) & (value(8, 5) <= 29)]
    lengths = value(13, 4) + 4
    filled = np.zeros(len(at), int)  # the code for the code lengths must be complete
    for k in range(19):
        length = value(17 + 3 * k, 3)
        filled += np.where((k < lengths) & (length > 0), 128 >> length, 0)
    return at[filled == 128]


def head(piece: bytes, bit: int, guess: bytes) -> tuple[bytes, int]:
    """Bytes that bring a new decoder to `bit`, and how many bytes of output they make.

    Empty blocks fill up the bits before the entry, so that every later byte stays where it was.
    Blocks that are stored without compression need that.
    """
    tens, odd = next((a, b) for b in (0, 1) for a in range(4) if (10 * a + 19 * b - bit) % 8 == 0)
    bits = ([0, 1, 0] + [0] * 7) * tens
    if odd:  # one literal of nine bits; it differs between the guesses, like the bytes before it
        code = 400 if guess[0] == 0 else 511
        bits += [0, 1, 0] + [(code >> i) & 1 for i in range(8, -1, -1)] + [0] * 7
    first = np.unpackbits(
        np.frombuffer(piece[bit // 8 : bit // 8 + 1], np.uint8), bitorder="little"
    )
    bits += list(first[bit % 8 :])
    return np.packbits(np.array(bits, np.uint8), bitorder="little").tobytes(), odd


def find(piece: bytes, search: int = 70_000, trial: int = 60_000) -> int | None:
    """The first bit of `piece` at which a block really begins."""
    for bit in candidates(piece[:search]):
        front, _ = head(piece, int(bit), GUESSES[0])
        try:
            out = zlib.decompressobj(-15, zdict=GUESSES[0]).decompress(
                front + piece[bit // 8 + 1 : bit // 8 + trial]
            )
        except zlib.error:
            continue
        if len(out) >= min(trial, len(piece) - bit // 8) // 2:
            return int(bit)
    return None


def decode(piece: bytes, bit: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The bytes from `bit` on, which of them are certain, and how many there were after each STEP
    bytes of input: rows of (place in `piece`, place in the output)."""
    outputs, places = [], []
    for guess in GUESSES:
        front, extra = head(piece, bit, guess)
        decoder = zlib.decompressobj(-15, zdict=guess)
        parts, places = [decoder.decompress(front)], []
        length = len(parts[0]) - extra
        for at in range(bit // 8 + 1, len(piece), STEP):
            places.append((at, length))
            parts.append(decoder.decompress(piece[at : at + STEP]))
            length += len(parts[-1])
        outputs.append(np.frombuffer(b"".join(parts), np.uint8)[extra:])
    a, b = outputs
    return a, a == b, np.array(places)
