"""Regression tests for issue #1471: LQL reads comparison operators inside
quoted WHERE values and drops matching rows.

_parse_condition searched for <, ==, !=, >=, <=, > anywhere in the
condition string - including inside quoted literal values - and picked
the operator by token priority instead of position. A literal like
'a==b' was mistaken for the condition's operator, so matching rows
disappeared without an error, and a '>' inside a quoted value could
raise TypeError against a None field. Expected results below were
independently checked against Python SQLite by the reporter.
"""
from lateralus_lang.query_engine import Query, lql

ROWS = [{"id": 1, "tag": "a==b"}, {"id": 2, "tag": "ordinary"}]


def ids(result):
    return [r["id"] for r in result]


def test_reporter_cases_verbatim():
    assert lql("SELECT id FROM items WHERE tag != 'a==b'", {"items": ROWS}) == [{"id": 2}]
    assert lql("SELECT id FROM items WHERE tag LIKE 'a==b'", {"items": ROWS}) == [{"id": 1}]
    assert lql("SELECT id FROM items WHERE tag IN ('a==b', 'ordinary')", {"items": ROWS}) == [
        {"id": 1}, {"id": 2},
    ]


def test_reporter_exception_case_verbatim():
    # Before: TypeError('>=' not supported between NoneType and 'str').
    # After: 'ordinary' < 'a>=b' is false, so the result is empty.
    result = Query().from_([{"tag": "ordinary"}]).where("tag < 'a>=b'").execute()
    assert list(result) == []


def test_double_quoted_literal_operators_are_data():
    assert lql('SELECT id FROM items WHERE tag != "a==b"', {"items": ROWS}) == [{"id": 2}]


def test_operator_only_outside_quotes_wins():
    # The unquoted operator is used even when quoted data contains one.
    assert lql("SELECT id FROM items WHERE tag == 'a==b'", {"items": ROWS}) == [{"id": 1}]
    assert lql("SELECT id FROM items WHERE tag != 'ordinary'", {"items": ROWS}) == [{"id": 1}]


def test_longest_token_still_wins_outside_quotes():
    rows = [{"n": 1}, {"n": 10}]
    assert lql("SELECT n FROM t WHERE n >= 10", {"t": rows}) == [{"n": 10}]
    assert lql("SELECT n FROM t WHERE n <= 1", {"t": rows}) == [{"n": 1}]
    assert lql("SELECT n FROM t WHERE n > 1", {"t": rows}) == [{"n": 10}]


def test_ordinary_comparisons_unchanged():
    rows = [{"name": "a", "age": 30}, {"name": "b", "age": 15}]

    def names(result):
        return [r["name"] for r in result]

    assert names(lql("SELECT name FROM t WHERE age > 18", {"t": rows})) == ["a"]
    assert names(lql("SELECT name FROM t WHERE age < 18", {"t": rows})) == ["b"]
    assert names(lql("SELECT name FROM t WHERE age == 30", {"t": rows})) == ["a"]
    assert names(lql("SELECT name FROM t WHERE age != 30", {"t": rows})) == ["b"]


def test_and_or_not_still_work_with_quoted_values():
    assert ids(lql(
        "SELECT id FROM items WHERE tag == 'a==b' AND id > 1", {"items": ROWS})) == []
    assert ids(lql(
        "SELECT id FROM items WHERE tag == 'a==b' OR id > 1", {"items": ROWS})) == [1, 2]
    assert ids(lql(
        "SELECT id FROM items WHERE NOT tag == 'a==b'", {"items": ROWS})) == [2]


def test_like_wildcards_with_operator_data():
    rows = [{"tag": "x>=1"}, {"tag": "x>=2"}, {"tag": "plain"}]
    assert ids(lql("SELECT id FROM t WHERE tag LIKE 'x>=%'", {"t": [
        {"id": i, "tag": r["tag"]} for i, r in enumerate(rows, 1)]})) == [1, 2]


def test_in_list_with_all_operator_shaped_values():
    rows = [{"id": 1, "tag": "<>"}, {"id": 2, "tag": "=>"}, {"id": 3, "tag": "=="}]
    assert ids(lql("SELECT id FROM t WHERE tag IN ('<>', '==')", {"t": rows})) == [1, 3]


def test_is_null_with_operator_in_other_field_value():
    rows = [{"id": 1, "tag": None}, {"id": 2, "tag": "a<b"}]
    assert ids(lql("SELECT id FROM t WHERE tag IS NULL", {"t": rows})) == [1]
    assert ids(lql("SELECT id FROM t WHERE tag IS NOT NULL", {"t": rows})) == [2]


def test_fluent_where_matches_lql():
    for cond in ("tag != 'a==b'", "tag == 'a==b'"):
        a = ids(Query().from_(ROWS).where(cond).execute())
        b = ids(lql("SELECT id FROM items WHERE " + cond, {"items": ROWS}))
        assert a == b


def test_no_operator_falls_back_to_truthy():
    rows = [{"id": 1, "flag": True}, {"id": 2, "flag": False}]
    assert ids(lql("SELECT id FROM t WHERE flag", {"t": rows})) == [1]
