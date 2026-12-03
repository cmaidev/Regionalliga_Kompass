import pandas as pd
import pytest

import kompass_report as report
from kompass_utils import haversine_km


def test_public_metrics_and_travel_comparison_count_round_trips_once(tmp_path, monkeypatch):
    rows = pd.DataFrame([
        ("Nord", "A", 52.0, 9.0),
        ("Nord", "B", 52.0, 10.0),
        ("Süd", "C", 51.0, 9.0),
        ("Süd", "D", 51.0, 10.0),
    ], columns=["Liga", "Verein", "lat", "lon"])
    clubs, leagues, trips, crosses = report.compute_metrics(rows)
    distance = 2 * haversine_km(52.0, 9.0, 52.0, 10.0)
    variant = report.build_variant_payload("rank1", "Test", "test.html", rows, clubs, leagues, trips, crosses)
    a = variant["club_lookup"]["A"]
    assert a["away_games"] == 1
    assert a["season_km"] == pytest.approx(distance, abs=0.005)
    assert a["avg_km"] == a["season_km"]
    assert a["longest_km"] == a["season_km"]
    assert variant["closest_cross_by_club"]["A"]["km"] == pytest.approx(
        2 * haversine_km(52.0, 9.0, 51.0, 9.0), abs=0.005,
    )

    monkeypatch.setattr(report, "OUTPUT_CSV_DIR", tmp_path)
    comparison = report.build_regionalliga_travel_comparison(clubs, clubs, "2026/27", "2027/28")
    a_comparison = next(row for row in comparison["clubs"] if row["team"] == "A")
    assert a_comparison["season_km_kompass"] == a["season_km"]
    assert a_comparison["extra_season_km"] == 0


def test_difference_cards_show_mean_median_and_signed_range():
    cards = report.render_travel_differences([-10, 4, 12], [-2, 0, 8])
    assert "+2,0 km" in cards
    assert "Median +4,0 km" in cards
    assert "-10,0 km bis +12,0 km" in cards


def test_overview_compares_available_scenarios_by_tier():
    from lxml import html

    variants = [
        {"id": "current_regionalliga", "overall_avg_km": 247.5,
         "club_lookup": {"A": {"away_games": 17}, "B": {"away_games": 18}}},
        {"id": "third_tier_22", "overall_avg_km": 611.1, "club_lookup": {"C": {"away_games": 21}}},
    ]
    page = html.fromstring(report.render_overview({"variants": variants}))
    assert page.tag == "details" and page.get("open") is None
    groups = page.xpath('//*[@id="overview-travel"]//tbody/tr/th[@scope="rowgroup"]/text()')
    assert groups == ["3. Ebene", "4. Ebene"]
    stats = page.xpath('//*[@id="overview-travel"]//tbody/tr/td')
    assert [cell.text_content() for cell in stats] == ["21", "611,1 km", "17–18", "247,5 km"]
    assert page.xpath('//*[@id="overview-travel"]//button/@data-variant') == ["third_tier_22", "current_regionalliga"]
