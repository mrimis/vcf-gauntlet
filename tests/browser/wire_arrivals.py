"""Decide which requests that reached the test server count as made during a run."""

from collections import Counter
from collections.abc import Iterable, Sequence
from typing import NamedTuple


class Arrival(NamedTuple):
    method: str
    path: str
    body_size: int
    time_ms: float


def judged_by_time(
    received: Sequence[Arrival], paused: Iterable[str], failed: Iterable[str]
) -> list[Arrival]:
    """Return the arrivals that no paused request accounts for.

    Playwright pauses each request before it is sent, and the session reads the
    page state then. For a path with as many arrivals as paused requests and no
    failed request, each arrival is one of the paused requests, and that page
    state decides. The arrivals of every other path are judged by their time.
    """
    arrived = Counter(arrival.path for arrival in received)
    expected = Counter(paused)
    unsure = set(failed)
    return [
        arrival
        for arrival in received
        if arrival.path in unsure or arrived[arrival.path] != expected[arrival.path]
    ]


def during_runs(
    received: Sequence[Arrival],
    paused: Iterable[str],
    failed: Iterable[str],
    intervals: Sequence[tuple[float, float]],
) -> list[Arrival]:
    """Return the arrivals judged by time that lie inside a run."""
    return [
        arrival
        for arrival in judged_by_time(received, paused, failed)
        if any(start <= arrival.time_ms < end for start, end in intervals)
    ]
