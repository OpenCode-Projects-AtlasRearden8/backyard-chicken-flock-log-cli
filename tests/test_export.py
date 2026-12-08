import csv
import io

from flocklog.export import to_csv, to_markdown
from flocklog.store import empty_log


def _sample_data():
    data = empty_log()
    data["hens"].append({"name": "Nugget", "hatch_date": "2025-04-01", "status": "active"})
    data["feed_purchases"].append({"date": "2026-06-01", "kg": 10, "cost": 20})
    for offset, eggs in enumerate([3, 4, 2]):
        data["entries"].append(
            {
                "date": f"2026-06-0{offset + 1}",
                "eggs": eggs,
                "feed_kg": 1.0,
                "molt": offset == 2,
                "predator": offset == 1,
                "notes": "hawk nearby" if offset == 1 else "",
                "treatments": ["Vaseline on comb"] if offset == 2 else [],
            }
        )
    return data


def test_csv_export_has_header_and_computed_feed_cost():
    text = to_csv(_sample_data())
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 3
    assert rows[0]["date"] == "2026-06-01"
    assert rows[0]["feed_price_per_kg"] == "2.0000"
    assert rows[0]["feed_cost"] == "2.00"
    assert rows[1]["predator"] == "yes"
    assert rows[2]["molt"] == "yes"
    assert rows[2]["treatments"] == "Vaseline on comb"


def test_csv_export_leaves_cost_blank_without_purchase():
    data = _sample_data()
    data["feed_purchases"] = []
    rows = list(csv.DictReader(io.StringIO(to_csv(data))))
    assert rows[0]["feed_cost"] == ""
    assert rows[0]["feed_price_per_kg"] == ""


def test_markdown_export_contains_summary_cost_and_tables():
    text = to_markdown(_sample_data(), window=30)
    assert "# Backyard Chicken Flock Log" in text
    assert "**Feed cost per egg: $0.67**" in text
    assert "| Name | Hatch date | Age | Status |" in text
    assert "| Date | Eggs | Feed kg | Molt | Predator | Notes | Treatments |" in text
    assert "Vaseline on comb" in text
    assert "2026-06-01" in text
    assert "veterinary advice" in text


def test_markdown_escapes_pipe_in_notes():
    data = _sample_data()
    data["entries"][0]["notes"] = "windy | dusty"
    text = to_markdown(data)
    assert "windy \\| dusty" in text
