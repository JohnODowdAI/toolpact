"""Tests for fact extraction."""

from toolpact.facts import extract_fact


def test_simple_key():
    assert extract_fact({"total": 42}, "total") == 42


def test_nested_key():
    assert extract_fact({"customer": {"email": "a@b.com"}}, "customer.email") == "a@b.com"


def test_missing_key():
    assert extract_fact({"a": 1}, "b") is None


def test_missing_nested_key():
    assert extract_fact({"a": {"b": 1}}, "a.c") is None


def test_list_index():
    assert extract_fact({"items": [10, 20, 30]}, "items.1") == 20


def test_list_index_out_of_range():
    assert extract_fact({"items": [10]}, "items.5") is None


def test_non_dict_non_list():
    assert extract_fact("string", "key") is None


def test_deeply_nested():
    data = {"a": {"b": {"c": {"d": 99}}}}
    assert extract_fact(data, "a.b.c.d") == 99
