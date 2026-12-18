from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess

import numpy as np
import pytest

from kompass_rules import (allocation_check, constrained_labels, projected_seconds,
                           ranked_comparison, reserve_alternative, territories)
from kompass_roads import road_trips, key


def test_reconstructed_sundays_use_home_territories():
    data = json.loads(Path("data/weekly_projections/2026_27_to_2027_28.json").read_text(encoding="utf-8"))
    for week in data["snapshots"]:
        lookup = territories(data["source_season"], {t["name"]: t["rows"] for t in week["tables"]})
        assert all(r["team"] in lookup for t in week["tables"] for r in t["rows"])
        assignments = week["assignments"]
        assert sorted(Counter(assignments.values()).values()) == [20] * 4
        check = allocation_check(assignments, lookup, projected_seconds(week["tables"]))
        assert not check["split"]
        assert check["reserves"] == week["allocation_check"]["reserves"]
        assert data["search_results"][week["solution_key"]]["assignments"] == assignments


def test_territory_solver_repairs_a_three_group_split():
    labels = np.repeat(np.arange(4), 3)
    areas = list("a12a34a56789")
    costs = np.abs(np.subtract.outer(np.arange(12), np.arange(12)))
    answer = constrained_labels(labels, costs, areas)
    assert len(set(answer[[0, 3, 6]])) <= 2
    assert np.bincount(answer).tolist() == [3] * 4


def test_only_projected_licensed_second_teams_count():
    tables = [{"name": "3. Liga", "rows": [
        {"team": name, "fupa_team_level": 1} for name in "ABC"
    ]}, {"name": "Test", "rows": [
        {"team": "A II", "fupa_team_level": 2}, {"team": "C II", "fupa_team_level": 2},
        {"team": "D II", "fupa_team_level": 2}, {"team": "E III", "fupa_team_level": 3},
    ]}]
    assert projected_seconds(tables) == {"A II", "D II"}


def test_eighth_reserve_triggers_separate_balanced_alternative():
    data = json.loads(Path("data/weekly_projections/2026_27_to_2027_28.json").read_text(encoding="utf-8"))
    week = data["snapshots"][-1]
    pool = week["assignments"].copy()
    areas = territories(data["source_season"], {t["name"]: t["rows"] for t in week["tables"]})
    west = [t for t, league in pool.items() if league == "West"]
    assert reserve_alternative(pool, areas, set(west[:7])) is None
    seconds = set(west[:8])
    assert allocation_check(pool, areas, seconds)["review"] == ["West"]
    alt = reserve_alternative(pool, areas, seconds)
    updated = pool | alt["changes"]
    check = allocation_check(updated, areas, seconds)
    assert not check["split"] and not check["review"]
    assert sorted(Counter(updated.values()).values()) == [20] * 4
    assert pool == week["assignments"]
    assert reserve_alternative(pool, areas, set(pool)) == {"impossible": True}


def test_rank_comparison_aligns_groups_and_excludes_invalid_and_duplicate_solutions():
    teams = [f"Team {n:02}" for n in range(80)]
    labels = [n // 20 for n in range(80)]
    pool = dict(zip(teams, (["Nord", "Ost", "Süd", "West"][g] for g in labels)))
    points = {team: [51, 7 + n/100] for n, team in enumerate(teams)}
    areas = pool.copy()
    areas[teams[20]] = "Nord"
    split = labels.copy()
    split[0], split[40] = split[40], split[0]
    changed = labels.copy()
    changed[0], changed[21] = changed[21], changed[0]
    ranked = [{"rank": i, "labels_matrix": row} for i, row in [
        (1, labels), (2, [3-g for g in labels]), (3, split),
        (4, [3-g for g in changed]), (150, labels[::-1])]]
    out = ranked_comparison(pool, ranked, areas, set(teams[:8]), points, {})
    assert [r["rank"] for r in out] == [1, 4]
    assert out[0]["assignments"] == pool
    assert out[0]["review"] == ["Nord"]
    assert out[1]["review"] == []
    assert out[1]["assignments"] == pool | {teams[0]: "Ost", teams[21]: "Nord"}
    assert set(out[0]["totals"][teams[0]]) == {"air"}
    assert out[0]["totals"][teams[0]] != out[1]["totals"][teams[0]]


def test_road_routes_are_directional_and_require_matching_stadiums(tmp_path):
    path = tmp_path / "roads.json"
    grounds = {"A": [50, 7], "B": [51, 8]}
    path.write_text(json.dumps({"locations": list(map(key, grounds.values())), "retrieved": "2026-12-18",
                                "distances": [[0, 12000], [13000, 0]],
                                "durations": [[0, 14400], [14401, 0]]}), encoding="utf-8")
    assignments = {"A": "West", "B": "West"}
    routes = road_trips(assignments, grounds, path)["trips"]
    assert routes["A"]["B"] == [25, 28801, False]
    assert routes["B"]["A"] == [25, 28801, True]
    assert road_trips(assignments, dict(grounds, A=[50.1, 7]), path) == {}


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js is required for the browser logic")
def test_simulator_derby_and_membership_scenarios():
    subprocess.run(["node", "tests/check_scenarios.js"], check=True)
