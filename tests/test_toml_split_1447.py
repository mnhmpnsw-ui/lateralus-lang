"""
tests/test_toml_split_1447.py
Regression tests for issue #1447 — the manifest TOML parser splits values at
commas that follow escaped quotes inside basic strings.

The oracle is Python's own tomllib; every case asserts parse_toml agrees.
"""

import os
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from lateralus_lang.package_manager import parse_toml


def check(source: str):
    expected = tomllib.loads(source)
    actual = parse_toml(source)
    assert actual == expected, (source, actual, expected)


class TestReporterCase:
    """The exact reproduction from the issue."""

    def test_reporter_source(self):
        source = r'items = ["say \"hi, there\"", "next"]'
        check(source)
        # and the value itself is the UNESCAPED string, as tomllib gives it
        assert parse_toml(source)["items"][0] == 'say "hi, there"'


class TestEscapesInArrays:
    """Commas after escaped quotes never split items."""

    def test_escaped_quote_with_comma(self):
        check(r'items = ["a,\"b\"", "c"]')

    def test_escaped_backslash_then_quote(self):
        # "a\\" is the two-char string a\ — the final quote must CLOSE it
        check(r'items = ["a\\", "b"]')

    def test_multiple_escaped_pairs(self):
        check(r'items = ["\"x\", \"y\"", "z"]')

    def test_newline_escape_with_comma(self):
        check(r'items = ["line1\nline2, still one", "b"]')

    def test_no_comma_cases_unchanged(self):
        check(r'items = ["plain", "words", "everywhere"]')


class TestInlineTables:
    """Inline-table splitting shares _split_toml_items."""

    def test_escaped_quote_in_inline_table(self):
        check(r't = { a = "x,\"y\"", b = 2 }')

    def test_comma_in_escaped_string_value(self):
        check(r't = { a = "m,n", b = "p,q" }')


class TestLiteralStrings:
    """Single-quoted literal strings have NO escapes in TOML — unchanged."""

    def test_literal_string_with_quotes_and_comma(self):
        check("items = ['say \"hi, there\"', 'next']")

    def test_literal_backslash_is_plain_character(self):
        check(r"items = ['a\\', 'b']")


class TestNestedStructures:
    """Depth tracking still works together with escape tracking."""

    def test_nested_array_with_escaped_quotes(self):
        check(r'items = [["a,\"b\"", "c"], "d"]')

    def test_tomllib_parity_battery(self):
        sources = [
            r'a = ["\"1, one\"", "2, two", "3"]',
            r'a = ["x", "\"y, z\"", ["nested,\"deep\"", "w"]]',
            r'k = { v = "\"quoted, comma\"", n = 1 }',
            "empty = []",
            "plain = [1, 2, 3]",
            r'esc = ["tab\there", "nl\nthere"]',
        ]
        for s in sources:
            check(s)


class TestManifestRoundTrip:
    """A manifest whose description contains escaped quotes parses whole."""

    def test_package_section_with_escaped_quotes(self):
        source = (
            '[package]\n'
            'name = "demo"\n'
            'version = "0.1.0"\n'
            'description = "the \\"quick, brown\\" fox"\n'
        )
        check(source)
        assert parse_toml(source)["package"]["description"] == \
            'the "quick, brown" fox'
