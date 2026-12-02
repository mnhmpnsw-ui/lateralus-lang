"""Regression tests for issue #1468: quick_sort silently discards NaN and
can return an empty list.

Partitioning with <, ==, > drops every NaN (all three comparisons are
false), and a NaN pivot drops the whole input: [1.0, nan, 2.0] returned
[] and [nan, 1.0, 2.0] returned [1.0, 2.0]. The documented policy now
preserves every input element: orderable values sort ascending, NaN
values go to the end.
"""
import math

from lateralus_lang.algorithms import quick_sort

NAN = float("nan")


def all_nans(xs):
    return all(x != x for x in xs)


def test_reporter_cases_verbatim():
    # Before: [] and [1.0, 2.0]. After: all three elements preserved.
    r1 = quick_sort([1.0, NAN, 2.0])
    assert len(r1) == 3 and all_nans(r1[2:]) and r1[:2] == [1.0, 2.0]

    r2 = quick_sort([NAN, 1.0, 2.0])
    assert len(r2) == 3 and all_nans(r2[2:]) and r2[:2] == [1.0, 2.0]


def test_all_nan_input_preserved_not_emptied():
    # Before: quick_sort([nan, nan]) == [] (both elements lost).
    r = quick_sort([NAN, NAN])
    assert len(r) == 2 and all_nans(r)


def test_single_nan_preserved():
    r = quick_sort([NAN])
    assert len(r) == 1 and all_nans(r)


def test_nan_at_either_end_preserved():
    for case in ([NAN, 3.0, 1.0, 2.0], [3.0, 1.0, 2.0, NAN]):
        r = quick_sort(case)
        assert len(r) == 4
        assert r[:3] == [1.0, 2.0, 3.0]
        assert all_nans(r[3:])


def test_multiple_nans_all_preserved():
    r = quick_sort([NAN, 1.0, NAN, 2.0, NAN])
    assert len(r) == 5
    assert r[:2] == [1.0, 2.0]
    assert all_nans(r[2:]) and len(r[2:]) == 3


def test_length_always_preserved():
    # The core contract: no silent data loss on any mix.
    cases = [
        [], [42], [3.0, 1.0, 2.0], [2, 2, 2],
        [NAN, 1], [1, NAN], [NAN] * 5, [5, NAN, 4, NAN, 3, NAN, 2, 1],
        list(range(20, 0, -1)), [1.5, NAN, 1.5, NAN, 0.5],
    ]
    for case in cases:
        r = quick_sort(case)
        assert len(r) == len(case), f"length changed for {case!r}: {r!r}"
        # every non-NaN input value still present
        ins = [x for x in case if x == x]
        outs = [x for x in r if x == x]
        assert sorted(ins) == sorted(outs) or ins == outs


def test_ordinary_sorts_unchanged():
    assert quick_sort([3.0, 1.0, 2.0]) == [1.0, 2.0, 3.0]
    assert quick_sort([]) == []
    assert quick_sort([7]) == [7]
    assert quick_sort([5, 3, 5, 1, 3]) == [1, 3, 3, 5, 5]
    assert quick_sort(list(range(10, 0, -1))) == list(range(1, 11))


def test_matches_builtin_on_orderable_input():
    import random
    random.seed(1468)
    for _ in range(25):
        data = [random.uniform(-100, 100) for _ in range(random.randint(0, 40))]
        assert quick_sort(data) == sorted(data)


def test_inf_and_neg_inf_still_ordered():
    r = quick_sort([1.0, math.inf, -math.inf, 2.0])
    assert r == [-math.inf, 1.0, 2.0, math.inf]
