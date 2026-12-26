from __future__ import annotations

import datetime as dt
from pathlib import Path
import re

import pytest
from urbancart import files

DAY = dt.date(2026, 12, 6)

def make_day(tmp_path, contents):
    folder = tmp_path / "sales" / DAY.isoformat()
    folder.mkdir(parents =True)
    for name, text in contents.items():
        (folder / name).write_text(text)

def test_version_10_beats_version_2(tmp_path):
    make_day(tmp_path, {"S03_v2.csv": "x", "S03_v10.csv": "x"})
    found = files.list_sales_files(tmp_path, DAY)
    assert found["S03"].name == "S03_v10.csv"


def test_version_2_beats_file_without_version(tmp_path):
    make_day(tmp_path, {"S03.csv": "x", "S03_v2.csv": "x"})
    found = files.list_sales_files(tmp_path, DAY)
    assert found["S03"].name == "S03_v2.csv"


def test_empty_newest_version_is_skipped(tmp_path):
    make_day(tmp_path, {"S03_v2.csv": "x", "S03_v3.csv": ""})
    found = files.list_sales_files(tmp_path, DAY)
    assert found["S03"].name == "S03_v2.csv"


def test_store_with_only_an_empty_file_is_missing(tmp_path):
    make_day(tmp_path, {"S03.csv": ""})
    assert files.list_sales_files(tmp_path, DAY) == {}


def test_header_only_file_counts(tmp_path):
    make_day(tmp_path, {"S03.csv": "receipt_id,line_no\n"})
    assert set(files.list_sales_files(tmp_path, DAY)) == {"S03"}


def test_lower_case_names(tmp_path):
    make_day(tmp_path, {"s05.csv": "x", "s06_V2.CSV": "x"})
    assert set(files.list_sales_files(tmp_path, DAY)) == {"S05", "S06"}


@pytest.mark.parametrize("name", [
    "S04.csv.part", "README.txt", ".DS_Store", "S04_v2.txt", "S04_final.csv", "S04_v.csv",
])
def test_other_files_are_ignored(tmp_path, name):
    make_day(tmp_path, {"S01.csv": "x", name: "x"})
    assert set(files.list_sales_files(tmp_path, DAY)) == {"S01"}


def test_returns_full_path_for_each_store(tmp_path):
    make_day(tmp_path, {"S01.csv": "x", "S02.csv": "x"})
    folder = tmp_path / "sales" / "2026-12-06"
    assert files.list_sales_files(tmp_path, DAY) == {
        "S01": folder / "S01.csv",
        "S02": folder / "S02.csv",
    }


def test_missing_day_folder(tmp_path):
    assert files.list_sales_files(tmp_path, DAY) == {}


def test_other_days_are_not_used(tmp_path):
    make_day(tmp_path, {"S01.csv": "x"})
    assert files.list_sales_files(tmp_path, dt.date(2026, 12, 7)) == {}

# test expected stores
def make_stores(tmp_path, *rows):
    header = "store_id,name,city,opened_on,closed_on\n"
    (tmp_path / "stores.csv").write_text(header + "\n".join(rows) + "\n")


def test_closed_on_is_the_first_closed_day(tmp_path):
    make_stores(tmp_path, "S13,Olmazor,Tashkent,2024-01-10,2026-12-08")
    assert files.expected_stores(tmp_path, dt.date(2026, 12, 7)) == ["S13"]
    assert files.expected_stores(tmp_path, dt.date(2026, 12, 8)) == []


def test_expected_stores_are_sorted(tmp_path):
    make_stores(tmp_path, "S02,B,Tashkent,2024-01-01,", "S01,A,Tashkent,2024-01-01,")
    assert files.expected_stores(tmp_path, DAY) == ["S01", "S02"]

def test_ready_when_no_store_is_expected(tmp_path):
    make_stores(tmp_path)
    assert files.sales_ready(tmp_path, DAY, 0.8) is True
