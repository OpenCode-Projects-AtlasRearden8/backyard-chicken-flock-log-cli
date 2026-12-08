from datetime import date

import pytest

from flocklog.store import (
    StoreError,
    add_feed_purchase,
    add_hen,
    empty_log,
    format_age,
    hen_age_days,
    load,
    parse_date,
    parse_window,
    save,
    upsert_entry,
)


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "flock.json"
    data = empty_log()
    add_hen(data, "Nugget", "2023-04-01")
    save(data, path)
    loaded, resolved = load(path)
    assert resolved == path
    assert loaded["hens"][0]["name"] == "Nugget"
    assert loaded["version"] == 1


def test_load_missing_file_explains_init(tmp_path):
    with pytest.raises(StoreError, match="init"):
        load(tmp_path / "missing.json")


def test_add_hen_rejects_duplicate_case_insensitively():
    data = empty_log()
    add_hen(data, "Nugget", "2023-04-01")
    with pytest.raises(StoreError, match="already exists"):
        add_hen(data, "nugget", "2023-04-02")


def test_add_hen_rejects_future_hatch_date():
    data = empty_log()
    future = date.today().replace(year=date.today().year + 1).isoformat()
    with pytest.raises(StoreError, match="future"):
        add_hen(data, "Future", future)


def test_add_hen_rejects_empty_name():
    with pytest.raises(StoreError, match="empty"):
        add_hen(empty_log(), "   ", "2023-04-01")


def test_upsert_entry_creates_and_merges():
    data = empty_log()
    entry = upsert_entry(data, "2026-06-01", eggs=4, feed_kg=0.5, note="windy")
    assert entry["eggs"] == 4
    assert entry["feed_kg"] == 0.5
    assert entry["notes"] == "windy"

    merged = upsert_entry(
        data,
        "2026-06-01",
        eggs=5,
        molt=True,
        predator=True,
        note="hawk overhead",
        treatments=["Vaseline on comb"],
    )
    assert len(data["entries"]) == 1
    assert merged["eggs"] == 5
    assert merged["notes"] == "windy hawk overhead"
    assert merged["molt"] is True
    assert merged["predator"] is True
    assert merged["treatments"] == ["Vaseline on comb"]


def test_upsert_entry_keeps_existing_value_when_field_omitted():
    data = empty_log()
    upsert_entry(data, "2026-06-01", eggs=4, feed_kg=0.5)
    merged = upsert_entry(data, "2026-06-01", note="late check")
    assert merged["eggs"] == 4
    assert merged["feed_kg"] == 0.5


def test_upsert_entry_requires_something_to_log():
    with pytest.raises(StoreError, match="at least one"):
        upsert_entry(empty_log(), "2026-06-01")


def test_upsert_entry_rejects_negative_numbers():
    with pytest.raises(StoreError, match="negative"):
        upsert_entry(empty_log(), "2026-06-01", eggs=-1)
    with pytest.raises(StoreError, match="negative"):
        upsert_entry(empty_log(), "2026-06-01", feed_kg=-0.2)


def test_feed_purchase_validation_and_sorting():
    data = empty_log()
    add_feed_purchase(data, "2026-06-10", 20, 36.0)
    add_feed_purchase(data, "2026-06-01", 10, 18.0)
    assert [p["date"] for p in data["feed_purchases"]] == ["2026-06-01", "2026-06-10"]
    with pytest.raises(StoreError, match="greater than zero"):
        add_feed_purchase(data, "2026-06-11", 0, 5)
    with pytest.raises(StoreError, match="cannot be negative"):
        add_feed_purchase(data, "2026-06-11", 5, -1)


def test_parse_date_rejects_bad_format():
    with pytest.raises(StoreError, match="Invalid date"):
        parse_date("June 1")


def test_parse_window_rejects_zero():
    with pytest.raises(StoreError, match="at least 1"):
        parse_window(0)


def test_hen_age_and_formatting():
    assert hen_age_days("2026-06-01", as_of=date(2026, 6, 11)) == 10
    assert format_age(3) == "3d"
    assert format_age(10) == "1w 3d"
    assert format_age(365) == "1y 0m"
    assert format_age(400) == "1y 1m"
