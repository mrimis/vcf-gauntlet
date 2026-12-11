"""A paused request's page state decides unless its server arrivals are uncertain."""

import pytest
from wire_arrivals import Arrival, during_runs, judged_by_time

RUNS = ((100, 200), (300, 400))
BOUNDARIES = [("/x", time) for time in (99.9, 100, 199.9, 200, 250, 300, 400)]


@pytest.mark.parametrize(
    "events, paused, failed, intervals, judged, during",
    [
        pytest.param(
            [("/a", 50), ("/b", 150), ("/b", 350)],
            ["/b", "/a", "/b"],
            [],
            RUNS,
            [],
            [],
            id="all-arrivals-accounted-for",
        ),
        pytest.param(
            [("/a", 150), ("/b", 50), ("/b", 150)],
            ["/a", "/b"],
            [],
            RUNS,
            [1, 2],
            [2],
            id="extra-arrival",
        ),
        pytest.param(
            [("/a", 350)],
            ["/a", "/a"],
            [],
            RUNS,
            [0],
            [0],
            id="missing-arrival",
        ),
        pytest.param(
            [("/a", 150), ("/b", 150)],
            ["/a", "/b"],
            ["/a"],
            RUNS,
            [0],
            [0],
            id="failed-request",
        ),
        pytest.param(
            BOUNDARIES,
            [],
            [],
            RUNS,
            list(range(len(BOUNDARIES))),
            [1, 2, 5],
            id="interval-boundaries",
        ),
        pytest.param(
            [("/x", 150)],
            [],
            [],
            [],
            [0],
            [],
            id="no-runs",
        ),
    ],
)
def test_wire_arrivals(events, paused, failed, intervals, judged, during):
    received = [Arrival("GET", path, 0, time) for path, time in events]
    assert judged_by_time(received, paused, failed) == [received[i] for i in judged]
    assert during_runs(received, paused, failed, intervals) == [
        received[i] for i in during
    ]
