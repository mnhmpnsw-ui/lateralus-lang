"""
tests/test_reactive_range_1442.py
Regression tests for issue #1442 — Observable.range drops descending
endpoints for negative steps.

The reporter's five cases, the zero-step ValueError contract, builtin-range
consistency, subscribe-path consumption, and a large-stream check.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from lateralus_lang.reactive import Observable

# The reporter's exact cases: (start, stop, step) -> expected inclusive list.
REPORTER_CASES = [
    ((1, 3, 1), [1, 2, 3]),
    ((3, 1, -1), [3, 2, 1]),
    ((3, 3, -1), [3]),
    ((5, 1, -2), [5, 3, 1]),
    ((3, -1, -1), [3, 2, 1, 0, -1]),
]


class TestReporterRegression:
    """The five cases from the issue, verbatim."""

    def test_reporter_cases(self):
        for args, expected in REPORTER_CASES:
            assert Observable.range(*args).to_list() == expected, args


class TestInclusiveEndpoints:
    """Both endpoints are included for either step direction."""

    def test_ascending_includes_stop(self):
        assert Observable.range(1, 3).to_list() == [1, 2, 3]

    def test_descending_includes_stop(self):
        assert Observable.range(3, 1, -1).to_list() == [3, 2, 1]

    def test_singleton_descending(self):
        assert Observable.range(3, 3, -1).to_list() == [3]

    def test_singleton_ascending(self):
        assert Observable.range(3, 3, 1).to_list() == [3]

    def test_negative_step_of_two(self):
        assert Observable.range(5, 1, -2).to_list() == [5, 3, 1]

    def test_descending_below_zero(self):
        assert Observable.range(3, -1, -1).to_list() == [3, 2, 1, 0, -1]


class TestBuiltinConsistency:
    """Observable.range matches the builtin range's direction semantics."""

    def test_empty_when_descending_away(self):
        # builtin range(1, 3, -1) is empty — start already below stop
        assert Observable.range(1, 3, -1).to_list() == []

    def test_empty_when_ascending_away(self):
        # builtin range(3, 1, 1) is empty — start already above stop
        assert Observable.range(3, 1, 1).to_list() == []

    def test_matches_builtin_ascending(self):
        assert Observable.range(-4, 7, 3).to_list() == list(range(-4, 8, 3))

    def test_matches_builtin_descending(self):
        assert Observable.range(10, -10, -4).to_list() == list(range(10, -11, -4))


class TestZeroStepContract:
    """step=0 raises ValueError, mirroring the builtin range."""

    def test_zero_step_raises(self):
        try:
            Observable.range(1, 3, 0)
        except ValueError:
            pass
        else:
            raise AssertionError("step=0 must raise ValueError")


class TestSubscribePath:
    """to_list is not the only consumer — the subscribe path agrees."""

    def test_subscribe_descending(self):
        result = []
        Observable.range(3, 1, -1).subscribe(lambda v: result.append(v))
        assert result == [3, 2, 1]

    def test_subscribe_singleton_descending(self):
        result = []
        Observable.range(3, 3, -1).subscribe(lambda v: result.append(v))
        assert result == [3]


class TestLargeStream:
    """A large descending range stays lazy and exact (no off-by-one)."""

    def test_large_descending(self):
        n = 1_000_000
        vals = Observable.range(n, 1, -1).to_list()
        assert len(vals) == n
        assert vals[0] == n and vals[-1] == 1

    def test_large_ascending_control(self):
        n = 1_000_000
        vals = Observable.range(1, n).to_list()
        assert len(vals) == n
        assert vals[0] == 1 and vals[-1] == n
