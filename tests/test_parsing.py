from __future__ import annotations

import datetime as dt
from decimal import Decimal
from zoneinfo import ZoneInfo
import re

import pytest

from urbancart import parsing

TZ = ZoneInfo("Asia/Tashkent")
NUMBER_RE = re.compile(r"-?[0-9]+(?:[.,][0-9]+)?")


## test parse_decimal
@pytest.mark.parametrize("text, expected", [
     ("12500", "12500"), ("0,848", "0.848"), ("0.5", "0.5"), ("-2", "-2"),
])
def test_good_numbers(text, expected):
    assert parsing.parse_decimal(text) == Decimal(expected)


@pytest.mark.parametrize("text" ,[
    "", "-", "abc", "1 000", "1,000.5", "5.", ".5", "1e5", " 5", "0,1-5",
])
def test_bad_numbers(text):
    with pytest.raises(ValueError):
        parsing.parse_decimal(text)


## test parse_price
@pytest.mark.parametrize("text" ,[
    "-1", "-1000", "abc"
])
def test_bad_price(text):
    with pytest.raises(ValueError):
        parsing.parse_price(text)


## test parse_qty
@pytest.mark.parametrize("text, unit, expected", [
    ("2", "pcs", "2"), ("-2", "pcs", "-2"), ("0,848", "kg", "0.848"), ("-0.5", "kg", "-0.5"),
])
def test_good_qty(text, unit, expected):
    assert parsing.parse_qty(text, unit) == Decimal(expected)


@pytest.mark.parametrize("text, unit", [
    ("0", "pcs"), ("0", "kg"), ("1.5", "pcs"), ("-1.5", "pcs"), ("abc", "kg"),
])
def test_bad_qty(text, unit):
    with pytest.raises(ValueError):
        parsing.parse_qty(text, unit)


## test parse_discount
@pytest.mark.parametrize("text, expected", [
    ("", "0"), ("0.15", "0.15"), ('0,15', "0.15"), ('15%', "0.15"),
])
def test_good_discount(text, expected):
    assert parsing.parse_discount(text) == Decimal(expected)