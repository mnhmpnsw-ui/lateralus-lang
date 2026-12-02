"""Regression tests for issue #1461: Observable.zip_with drops completion
and error callbacks.

Both inner subscriptions passed only on_next, so subscribers of a zipped
stream never received completion or error notifications from its inputs.
These checks pin the reporter's four cases verbatim plus the buffered-pair
and end-once contracts.
"""
from lateralus_lang.reactive import Observable


def trace(stream):
    """Record every event a subscriber sees: next / error / complete."""
    events = []
    stream.subscribe(
        on_next=lambda value: events.append(("next", value)),
        on_error=lambda error: events.append(("error", str(error))),
        on_complete=lambda: events.append(("complete",)),
    )
    return events


def test_reporter_cases_verbatim():
    # The four cases from the issue, exactly as reported.
    left = Observable.of(1)
    right = Observable.of(2)
    failed = Observable.throw(ValueError("source failed"))

    assert trace(left) == [("next", 1), ("complete",)]
    assert trace(left.zip_with(right)) == [("next", (1, 2)), ("complete",)]
    assert trace(Observable.empty().zip_with(right)) == [("complete",)]
    assert trace(failed.zip_with(right)) == [("error", "source failed")]
    assert trace(left.zip_with(failed)) == [("error", "source failed")]


def test_symmetric_empty_completes():
    assert trace(Observable.of(1).zip_with(Observable.empty())) == [("complete",)]


def test_equal_length_streams_pair_and_complete():
    a = Observable.from_iterable([1, 2, 3])
    b = Observable.from_iterable([10, 20, 30])
    assert trace(a.zip_with(b)) == [
        ("next", (1, 10)), ("next", (2, 20)), ("next", (3, 30)), ("complete",),
    ]


def test_buffered_values_pair_after_side_completes():
    # Left subscribes (and completes) before right emits anything: left's
    # buffered [1, 2, 3] must survive and pair with right's later values.
    left = Observable.from_iterable([1, 2, 3])
    right = Observable.from_iterable([10, 20, 30])
    assert trace(left.zip_with(right)) == [
        ("next", (1, 10)), ("next", (2, 20)), ("next", (3, 30)), ("complete",),
    ]


def test_longer_left_truncates_and_completes():
    # Zip stops at the shorter side; the unpairable surplus is dropped and
    # the zipped stream still completes exactly once.
    a = Observable.from_iterable([1, 2, 3, 4])
    b = Observable.from_iterable([10, 20])
    assert trace(a.zip_with(b)) == [
        ("next", (1, 10)), ("next", (2, 20)), ("complete",),
    ]
    assert trace(b.zip_with(a)) == [
        ("next", (10, 1)), ("next", (20, 2)), ("complete",),
    ]


def test_error_ends_stream_exactly_once():
    # Both inputs error: the first terminal event wins, exactly one error
    # event reaches the subscriber, and nothing fires after it.
    failed = Observable.throw(ValueError("boom"))
    also_failed = Observable.throw(RuntimeError("second"))
    assert trace(failed.zip_with(also_failed)) == [("error", "boom")]


def test_error_after_buffered_nexts_still_forwarded():
    # A buffered left value exists, then the right side fails: the
    # subscriber sees the error even though no pair was ever emitted.
    left = Observable.of(1, 2)
    right = Observable.throw(ValueError("late failure"))
    assert trace(left.zip_with(right)) == [("error", "late failure")]


def test_empty_zip_empty_completes_without_events():
    assert trace(Observable.empty().zip_with(Observable.empty())) == [("complete",)]


def test_zipped_stream_composes_with_operators():
    # The zipped stream is a first-class Observable: map still works and
    # to_list/count consume via subscribe (which now sees completion).
    a = Observable.from_iterable([1, 2, 3])
    b = Observable.from_iterable([10, 20, 30])
    zipped = a.zip_with(b)
    assert zipped.map(lambda pair: pair[0] + pair[1]).to_list() == [11, 22, 33]
    assert zipped.count() == 3
