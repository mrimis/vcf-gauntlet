"""Stable, independently addressed SHA-256 draws."""

from collections.abc import Sequence
from hashlib import sha256
from typing import TypeVar

T = TypeVar("T")


def keyed(seed: str, label: str, counter: int) -> int:
    """Hash two length-prefixed UTF-8 strings and an unsigned big-endian counter.

    Lengths use eight bytes, big-endian. The final counter uses the fewest
    possible bytes, with zero encoded as one zero byte. The digest is read
    as an unsigned big-endian integer.
    """
    if counter < 0:
        raise ValueError("counter must be nonnegative")
    digest = sha256()
    for field in (seed, label):
        data = field.encode("utf-8")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    digest.update(counter.to_bytes(max(1, (counter.bit_length() + 7) // 8), "big"))
    return int.from_bytes(digest.digest(), "big")


def randint(seed: str, label: str, counter: int, low: int, high: int) -> int:
    """Pick an integer in [low, high] by rejection sampling.

    Each draw has its own block stream, including any retries. Hexadecimal
    counter, slash, and label give each (counter, label) a distinct name.
    """
    if counter < 0:
        raise ValueError("counter must be nonnegative")
    if low > high:
        raise ValueError("low must be less than or equal to high")
    span = high - low
    if span == 0:
        return low
    bits = span.bit_length()
    blocks = (bits + 255) // 256
    mask = (1 << bits) - 1
    stream = f"{counter:x}/{label}"
    block = 0
    while True:
        value = 0
        for _ in range(blocks):
            value = (value << 256) | keyed(seed, stream, block)
            block += 1
        value &= mask
        if value <= span:
            return low + value


def pick(seed: str, label: str, counter: int, items: Sequence[T]) -> T:
    """Select one item, indexing the given sequence in its supplied order."""
    if not items:
        raise ValueError("cannot pick from an empty sequence")
    return items[randint(seed, label, counter, 0, len(items) - 1)]
