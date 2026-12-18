import copy
from collections import Counter
import json

from lxml import html
import numpy as np
import pytest

import kompass_fourth_tier as fourth
import kompass_report as report
from kompass_report import build_chart_groups, build_model_cards, render_fourth_tier, resolve_map_color_mode
from kompass_utils import Club


@pytest.fixture
def inputs():
    rows = {league: [{"team": f"{league} {rank:02}" + (" II" if rank == 3 else ""), "rank": rank}
                    for rank in range(1, 20 if league == "Bayern" else 19)]
            for leagues in fourth.BLOCKS.values() for league in leagues}
    relegated = ["Down West 1", "Down West 2", "Down Southwest", "Down North"]
    origins = dict(zip(relegated, ["West", "West", "Südwest", "Nord"]))
    return rows, relegated, origins


def club_factory(names):
    return [Club(name, 49 + sum(map(ord, name)) % 450 / 100, 6 + sum(map(ord, name)) % 850 / 100)
            for name in names]


def identity_optimizer(**kwargs):
    return kwargs["labels"].copy()


@pytest.fixture
def oberliga_inputs():
    regions = {"Niedersachsen": "Nord", "Schleswig-Holstein": "Nord", "Hamburg": "Nord", "Bremen": "Nord",
               "Westfalen": "West", "Niederrhein": "West", "Mittelrhein": "West",
               "NOFV Nord": "Nordost", "NOFV Süd": "Nordost", "Baden-Württemberg": "Südwest",
               "Hessen": "Südwest", "Rheinland-Pfalz/Saar": "Südwest",
               "Bayernliga Nord": "Bayern", "Bayernliga Süd": "Bayern"}
    rows = {name: [{"team": f"OL {name} {rank:02}", "rank": rank} for rank in range(1, 19)] for name in regions}
    return rows, regions


def test_qualification_has_equal_blocks_balanced_quotas_and_four_promotions(inputs):
    rows, relegated, origins = inputs
    original = copy.deepcopy(rows)
    pool = fourth.qualify_teams(rows, relegated, origins, "2026/27")
    assert rows == original
    assert len(pool["teams"]) == len(set(pool["teams"])) == 36
    assert Counter(pool["fixed_assignments"].values()) == {"Staffel 1": 18, "Staffel 2": 18}
    assert set(relegated) <= set(pool["teams"])
    assert pool["quotas"] == {"West": 8, "Südwest": 7, "Nord": 5, "Nordost": 6, "Bayern": 6}
    assert set(pool["promoted_to_3liga"]) == {"West 01", "Südwest 01", "Nordost 01", "Nord 01"}
    assert "Bayern 01" in pool["teams"] and "Nord 01" not in pool["teams"]
    assert any(name.endswith(" II") for name in pool["teams"])


def test_playoff_scenario_and_forced_exclusions_change_only_eligible_qualifiers(inputs):
    rows, relegated, origins = inputs
    pool = fourth.qualify_teams(rows, relegated, origins, "2026/27", "Bayern", excluded=["West 02"])
    assert "Nord 01" in pool["teams"] and "Bayern 01" not in pool["teams"]
    assert "West 02" not in pool["teams"] and "West 10" in pool["teams"]
    with pytest.raises(ValueError, match="Playoff winner"):
        fourth.qualify_teams(rows, relegated, origins, "2026/27", "Nordost")
    origins["Down North"] = "Unknown"
    with pytest.raises(ValueError):
        fourth.qualify_teams(rows, relegated, origins, "2026/27")


def test_quota_remainders_rotate_without_comparing_points_between_leagues(inputs):
    rows, relegated, origins = inputs
    pool = fourth.qualify_teams(rows, relegated, origins, "2027/28")
    assert pool["quotas"]["Südwest"] == 8 and pool["quotas"]["West"] == 7
    for leagues in fourth.BLOCKS.values():
        quotas = [pool["quotas"][league] for league in leagues]
        assert max(quotas) - min(quotas) <= 1


def test_regionalligen_keep_sizes_and_refill_every_vacancy_from_oberliga(inputs, oberliga_inputs):
    rows, relegated, origins = inputs
    pool = fourth.qualify_teams(rows, relegated, origins, "2026/27")
    transition = fourth.build_regionalliga_transition(rows, *oberliga_inputs, pool, "2026/27")
    assert transition["current_teams"] == 91 and transition["retained"] == 55
    assert transition["to_new_fourth_tier"] == 32 and transition["to_3liga"] == 4
    assert transition["oberliga_additions"] == 36
    assert transition["oberliga_leaders"] == 14 and transition["additional_beyond_leaders"] == 22
    assert {name: league["oberliga_additions"] for name, league in transition["leagues"].items()} == {
        "West": 9, "Südwest": 8, "Nord": 6, "Nordost": 7, "Bayern": 6}
    assert transition["leagues"]["Bayern"]["target_size"] == 19
    new_rl = [row["team"] for league in transition["leagues"].values() for row in league["teams"]]
    assert len(new_rl) == len(set(new_rl)) == 91
    assert not set(new_rl).intersection(pool["teams"])
    assert not any(team.startswith("OL ") for team in pool["teams"])
    for name, league in transition["leagues"].items():
        assert len(league["teams"]) == len(rows[name])
        assert max(league["oberliga_quotas"].values()) - min(league["oberliga_quotas"].values()) <= 1
        assert league["retained"] + league["oberliga_additions"] == league["target_size"]


def test_forced_relegation_override_is_preserved_in_transition(inputs, oberliga_inputs):
    rows, relegated, origins = inputs
    pool = fourth.qualify_teams(rows, relegated, origins, "2026/27", excluded=["West 18"])
    transition = fourth.build_regionalliga_transition(rows, *oberliga_inputs, pool, "2026/27", excluded=["West 18"])
    assert transition["oberliga_additions"] == 37
    assert transition["leagues"]["West"]["forced_relegated"] == ["West 18"]
    assert "West 18" not in {row["team"] for row in transition["leagues"]["West"]["teams"]}


def test_geographic_division_name_swap_is_not_counted_as_instability():
    clubs = [Club(str(index), 50, 7 + index / 10) for index in range(36)]
    labels = np.array([0] * 18 + [1] * 18)
    previous = {club.name: f"Staffel {2 - int(labels[index])}" for index, club in enumerate(clubs)}
    distances = np.ones((36, 36)) - np.eye(36)
    metrics = fourth.allocation_metrics(clubs, labels, distances, labels, previous, lambda _: False,
                                       fourth.SETTINGS, align_previous=True)
    assert metrics["shared_with_previous"] == 36 and metrics["switches_since_previous"] == 0
    assert metrics["mean_season_km"] == pytest.approx(metrics["avg_away_km"] * 17)


def test_exports_share_pool_history_reuses_identical_inputs_and_report_is_explicit(inputs, oberliga_inputs, tmp_path):
    args = (*inputs, "2026/27", club_factory, identity_optimizer, lambda name: name.endswith(" II"))
    options = dict(output_dir=tmp_path / "outputs", history_dir=tmp_path / "history",
                   settings={"runs": 10, "iterations": 1},
                   oberliga_rows=oberliga_inputs[0], oberliga_regions=oberliga_inputs[1])
    payload = fourth.build_fourth_tier_models(*args, **options)
    assert len({frozenset(model["assignments"]) for model in payload["models"].values()}) == 1
    assert all(Counter(model["assignments"].values()) == {"Staffel 1": 18, "Staffel 2": 18}
               for model in payload["models"].values())
    assert all(model["metrics"]["switches_since_previous"] is None for model in payload["models"].values())
    assert all(model["metrics"]["gap_to_optimized_km"] >= -1e-7 for model in payload["models"].values())
    assert all((tmp_path / "outputs/csv" / model["csv"]).is_file() for model in payload["models"].values())

    def unexpected_optimizer(**kwargs):
        pytest.fail("Identical inputs must reuse the saved allocations")

    repeated_args = (*inputs, "2026/27", club_factory, unexpected_optimizer, lambda _: False)
    repeated = fourth.build_fourth_tier_models(*repeated_args, **options)
    assert repeated["calculated_at"] == payload["calculated_at"]
    history_path = tmp_path / "history/2026_27_to_2027_28.json"
    assert len(json.loads(history_path.read_text(encoding="utf-8"))["snapshots"]) == 1
    rows = inputs[0]["West"]
    rows[8]["rank"], rows[9]["rank"] = rows[9]["rank"], rows[8]["rank"]
    changed = fourth.build_fourth_tier_models(*args, **options)
    assert len(json.loads(history_path.read_text(encoding="utf-8"))["snapshots"]) == 2
    assert all(model["metrics"]["shared_with_previous"] == 35 for model in changed["models"].values())
    assert all(len(model["metrics"]["entered"]) == len(model["metrics"]["left"]) == 1 for model in changed["models"].values())

    document = html.fromstring(render_fourth_tier(payload))
    assert document.xpath('.//*[@id="new-fourth-tier"]')
    assert len(document.xpath('.//*[@id="new-fourth-tier"]//details//tbody/tr')) == 36
    assert len(document.xpath('.//*[@id="fourth-tier-regionalligen"]//details//tbody/tr')) == 91
    assert len(document.xpath('.//*[@data-regionalliga]')) == 5
    assert len(document.xpath('.//*[@id="fourth-tier-rl-feeders"]/tbody/tr')) == 5
    assert document.xpath('.//a[@href="kompass_future_regionalliga_map.html"]')
    assert "Grenzwechsel" not in document.text_content()
    assert "Playoff" in document.text_content() and "Nord" in document.text_content()
    assert "Ausgangsstand" in document.text_content()
    for model in fourth.TITLES:
        _, origins, colors, _, legend = resolve_map_color_mode(model, {"origins": {"Club": "West"}})
        assert origins == {"Club": "West"} and len(colors) == len(legend) == 2


def test_fourth_tier_cards_and_charts_use_separate_comparison_group():
    variants = [{"id": model, "title": title, "overall_avg_km": 200, "longest_trip_km": 700}
                for model, title in fourth.TITLES.items()]
    assert len(build_model_cards(variants)) == 2
    import pandas as pd
    charts = build_chart_groups(pd.DataFrame(columns=["Verein", "lat", "lon"]), variants)
    assert all(not chart["items"] for chart in charts[:3])
    assert all(len(chart["items"]) == 2 for chart in charts[3:])


def test_future_regionalliga_map_keeps_feeders_and_oberliga_markers_together(inputs, oberliga_inputs, tmp_path, monkeypatch):
    pool = fourth.qualify_teams(*inputs, "2026/27")
    transition = fourth.build_regionalliga_transition(inputs[0], *oberliga_inputs, pool, "2026/27")
    payload = {"source_season": "2026/27", "regionalligen": transition, "qualification": pool}
    clubs = [row["team"] for league in transition["leagues"].values() for row in league["teams"]]
    grounds = {club.name: dict(lat=club.lat, lon=club.lon, stadium="Confirmed home ground", address="Ground address",
                              source="verified.test", source_url="https://example.com/coordinates",
                              venue_source_url="https://example.com/venue", verified_at="2026-11-30",
                              coordinate_precision="stadium_or_pitch") for club in club_factory(clubs)}
    monkeypatch.setattr(report, "load_verified_stadiums", lambda *args: grounds)
    monkeypatch.setattr(report, "OUTPUT_CSV_DIR", tmp_path)
    monkeypatch.setattr(report, "OUTPUT_HTML_DIR", tmp_path)
    variant = report.build_future_regionalliga_variant(payload)
    assert variant["team_count"] == 91 and variant["league_count"] == 5
    assert set(variant["club_lookup"]) == set(clubs)
    assert not set(variant["club_lookup"]) & set(pool["teams"])
    for name, league in transition["leagues"].items():
        assert set(variant["clubs_by_league"][name]) == {row["team"] for row in league["teams"]}
        for row in league["teams"]:
            if row["entry"] == "Oberliga":
                assert oberliga_inputs[1][row["source_competition"]] == name
    map_html = (tmp_path / variant["map_html"]).read_text(encoding="utf-8")
    locations = Counter(
        (league, grounds[row["team"]]["lat"], grounds[row["team"]]["lon"])
        for league, group in transition["leagues"].items() for row in group["teams"]
    )
    assert map_html.count("L.circleMarker(") == sum(n == 1 for n in locations.values())
    assert map_html.count("L.divIcon(") == sum(n > 1 for n in locations.values())
    assert all(f'{team} | {league}' in map_html for league, teams in variant["clubs_by_league"].items()
               for team in teams)
    assert map_html.count("new L.RegularPolygonMarker(") == 36
    assert all(json.dumps(f"Regionalliga {name}") in map_html for name in transition["leagues"])
    assert "L.control.layers(" in map_html
    assert "Absteiger aus 3. Liga" not in map_html
    assert len(build_model_cards([variant])) == 1
    grounds.pop(clubs[0])
    with pytest.raises(ValueError, match="Missing verified future Regionalliga home ground"):
        report.build_future_regionalliga_variant(payload)


def test_previous_2x20_history_is_preserved_without_comparing_formats(inputs, oberliga_inputs, tmp_path):
    directory = tmp_path / "history"
    directory.mkdir()
    path = directory / "2026_27_to_2027_28.json"
    old = {"input_hash": "old-2x20", "calculated_at": "2026-11-30T08:00:00Z",
           "models": {"fourth_tier_fixed": {"Old club": "Staffel 1"},
                      "fourth_tier_border": {"Old club": "Staffel 1"},
                      "fourth_tier_optimized": {"Old club": "Staffel 1"}}}
    path.write_text(json.dumps({"snapshots": [old]}), encoding="utf-8")
    payload = fourth.build_fourth_tier_models(
        *inputs, "2026/27", club_factory, identity_optimizer, lambda _: False,
        output_dir=tmp_path / "outputs", history_dir=directory, settings={"runs": 10, "iterations": 1},
        oberliga_rows=oberliga_inputs[0], oberliga_regions=oberliga_inputs[1],
    )
    snapshots = json.loads(path.read_text(encoding="utf-8"))["snapshots"]
    assert snapshots[0] == old and len(snapshots) == 2
    assert set(payload["models"]) == {"fourth_tier_fixed", "fourth_tier_optimized"}
    assert all(model["metrics"]["switches_since_previous"] is None for model in payload["models"].values())
