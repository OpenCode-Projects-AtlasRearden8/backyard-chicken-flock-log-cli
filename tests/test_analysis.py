from datetime import date, timedelta

from flocklog.analysis import compute_stats, detect_decline, price_per_kg_at
from flocklog.store import empty_log


def _data_with_entries(days, eggs, feed_kg=0.5, start=date(2026, 6, 1)):
    data = empty_log()
    for offset in range(days):
        data["entries"].append(
            {
                "date": (start + timedelta(days=offset)).isoformat(),
                "eggs": eggs,
                "feed_kg": feed_kg,
                "molt": False,
                "predator": False,
                "notes": "",
                "treatments": [],
            }
        )
    return data


def test_price_per_kg_uses_latest_purchase_on_or_before_date():
    purchases = [
        {"date": "2026-06-01", "kg": 10, "cost": 20},
        {"date": "2026-06-10", "kg": 20, "cost": 50},
    ]
    assert price_per_kg_at(purchases, "2026-05-31") is None
    assert price_per_kg_at(purchases, "2026-06-05") == 2.0
    assert price_per_kg_at(purchases, "2026-06-10") == 2.5


def test_compute_stats_feed_cost_per_egg():
    data = _data_with_entries(5, eggs=2, feed_kg=1.0)
    data["feed_purchases"].append({"date": "2026-06-01", "kg": 10, "cost": 20})
    stats = compute_stats(data, window=30)
    assert stats["total_eggs"] == 10
    assert stats["total_feed_kg"] == 5.0
    assert stats["feed_cost_per_kg"] == 2.0
    assert stats["total_feed_cost"] == 10.0
    assert stats["feed_cost_per_egg"] == 1.0
    assert stats["feed_cost_coverage"] == 1.0
    assert stats["eggs_per_recorded_day"] == 2.0


def test_compute_stats_cost_unavailable_without_purchase():
    data = _data_with_entries(5, eggs=2, feed_kg=1.0)
    stats = compute_stats(data, window=30)
    assert stats["feed_cost_per_egg"] is None
    assert stats["total_feed_cost"] is None


def test_compute_stats_includes_hen_age_and_care_notes():
    data = _data_with_entries(5, eggs=2)
    data["hens"].append({"name": "Nugget", "hatch_date": "2026-06-01", "status": "active"})
    data["entries"][-1]["treatments"] = ["Diatomaceous earth in dust bath"]
    stats = compute_stats(data, window=30)
    assert stats["active_hens"] == 1
    assert stats["hens"][0]["age_days"] == 4
    assert stats["treatment_notes"] == [
        {"date": "2026-06-05", "treatments": ["Diatomaceous earth in dust bath"]}
    ]


def test_detect_decline_flags_clear_drop():
    data = _data_with_entries(17, eggs=4)
    for entry in data["entries"][-7:]:
        entry["eggs"] = 2
    result = detect_decline(data["entries"])
    assert result["declining"] is True
    assert result["baseline_average"] == 4.0
    assert result["recent_average"] == 2.0
    assert result["drop_ratio"] == 0.5
    assert "fell" in result["reason"]


def test_detect_decline_ignores_stable_flock():
    data = _data_with_entries(17, eggs=4)
    result = detect_decline(data["entries"])
    assert result["declining"] is False
    assert "No meaningful decline" in result["reason"]


def test_detect_decline_needs_enough_days():
    data = _data_with_entries(3, eggs=4)
    result = detect_decline(data["entries"])
    assert result["declining"] is False
    assert "Not enough recorded days" in result["reason"]


def test_detect_decline_mentions_molt_context():
    data = _data_with_entries(17, eggs=4)
    for entry in data["entries"][-7:]:
        entry["eggs"] = 2
        entry["molt"] = True
    result = detect_decline(data["entries"])
    assert result["molt_days_recent"] == 7
    assert "molt day" in result["reason"]


def test_detect_decline_handles_empty_log():
    result = detect_decline([])
    assert result["declining"] is False
    assert "No daily entries" in result["reason"]
