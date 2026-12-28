"""T3: parse the POS values. Every function raises ValueError for a value it can't accept."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from zoneinfo import ZoneInfo
import re

TZ = ZoneInfo("Asia/Tashkent")
NUMBER_RE = re.compile(r"-?[0-9]+(?:[.,][0-9]+)?")
FORMATS = ["%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z"]


def parse_sold_at(text: str) -> dt.datetime:
    """'2026-12-05 14:40:47', 
       '05.12.2026 14:40:47' (Tashkent), 
       '2026-12-05T09:40:47Z',
       '2026-12-05T14:40:47+05:00'  ->  timezone-aware datetime in Asia/Tashkent."""
    for format in FORMATS:
        try:
            value = dt.datetime.strptime(text, format)
        except ValueError:
            continue
        if value.tzinfo is None:
            return value.replace(tzinfo=TZ)
        return value.astimezone(TZ)
    raise ValueError(f"No format worked: {text!r}")


def business_date_of(ts: dt.datetime) -> dt.date:
    """The business day of a timestamp: it runs from 04:00 to 03:59:59 next day, Tashkent time."""
    return (ts.astimezone(TZ) - dt.timedelta(hours=4)).date()


def parse_decimal(text: str) -> Decimal:
    """'12500' -> 12500, '0,848' -> 0.848, '-2' -> -2. Anything else -> ValueError."""
    if not NUMBER_RE.fullmatch(text):
        raise ValueError(f"not a number: {text!r}")
    return Decimal(text.replace(",", "."))


def parse_qty(text: str, unit: str) -> Decimal:
    """Not 0; a whole number when unit == 'pcs'. Negative = refund."""
    qty = parse_decimal(text)
    if qty == 0:
        raise ValueError(f"qty can not be 0: {text!r}")
    if unit == "pcs" and not qty % 1 == 0:
        raise ValueError(f"qty is not valid: {text!r}")
    return qty

def parse_price(text: str) -> Decimal:
    """Greater than 0."""
    price = parse_decimal(text)
    if price <= 0:
        raise ValueError(f"price must be greater than 0: {text!r}")
    return price

def parse_discount(text: str) -> Decimal:
    """'' -> 0, '0.15' / '0,15' / '15%' -> 0.15. Must be >= 0 and < 1."""
    if text == "":
        return Decimal("0")
    if text.endswith("%"):
        value = parse_decimal(text[:-1]) / 100
    else:
        value = parse_decimal(text.replace(",", "."))

    if value < 0 or value >= 1:
        raise ValueError(f"discount is out of range: {text!r}")
    
    return value
