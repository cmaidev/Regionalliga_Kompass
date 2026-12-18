import csv
from types import SimpleNamespace

import numpy as np
import pytest

import kompass_recalculate as batch
import kompass_roads as roads
from kompass_weekly import export_objectives


def test_all_locations_in_both_directions_even_for_large_sunday_pools(monkeypatch):
    points = [(50, 5 + i/100) for i in range(127)]
    names = {roads.key(p): i for i, p in enumerate(points)}
    sizes = []

    def fake_fetch(subset, server):
        sizes.append(len(subset))
        keys = sorted(map(roads.key, subset))
        matrix = [[0 if a == b else 1000*names[a]+names[b] for b in keys] for a in keys]
        return dict(locations=keys, distances=matrix, durations=matrix, retrieved="2026-12-18")

    monkeypatch.setattr(roads, "fetch_matrix", fake_fetch)
    monkeypatch.setattr(roads.time, "sleep", lambda _: None)
    data = roads.fetch_all_routes(points + points[:4], "local")
    assert len(sizes) == 3 and max(sizes) <= 100
    assert len(data["locations"]) == len(points)
    for i, a in enumerate(data["locations"]):
        for j, b in enumerate(data["locations"]):
            assert data["distances"][i][j] == (0 if a == b else 1000*names[a]+names[b])


def test_asymmetric_routes_score_each_return_trip_once(tmp_path):
    clubs = [SimpleNamespace(lat=50, lon=i/10) for i in range(80)]
    teams = [str(i) for i in range(80)]
    allocation = {t: int(t)//20 for t in teams}
    places = [roads.key((c.lat, c.lon)) for c in clubs]
    distances = np.zeros((80,80))
    durations = np.zeros((80,80))
    distances[0,1], distances[1,0] = 12000, 8000
    durations[0,1], durations[1,0] = 14460, 14400
    routes = dict(locations=places, distances=distances, durations=durations)
    road = batch.cost_matrix(clubs, "road", routes)
    minutes = batch.cost_matrix(clubs, "time", routes)
    assert road[0,1] == road[1,0] == 10
    assert minutes[1,0] == minutes[0,1] == 240.5
    totals = batch.travel_metrics(teams, allocation, {"air": road, "road": road, "time": minutes}, durations)
    assert totals["road_km"] == round(40/1520, 5)
    assert totals["minutes"] == round(962/1520, 5)
    assert totals["long_trips"] == 1
    assert totals["club_travel"]["0"] == totals["club_travel"]["1"] == [20, 28860]
    week = {"as_of": "2026-12-13", "assignments": allocation,
            "travel": {"retrieved": "2026-12-18", "modes": {"road": dict(totals, assignments=allocation)}}}
    export_objectives([week], tmp_path)
    with (tmp_path/"kompass_weekly_objectives_per_club.csv").open(encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 80 and rows[0]["season_drive_seconds"] == "28860"
    durations[0,1] = np.nan
    with pytest.raises(ValueError, match="Invalid routes"):
        batch.cost_matrix(clubs, "time", routes)


def test_compare_with_reference_and_preserve_territories():
    base = np.repeat(np.arange(4), 3)
    regions = list("a12a34a56789")
    scores = np.abs(np.subtract.outer(np.arange(12), np.arange(12))).astype(float)
    ref = base.copy()
    ref[0], ref[8] = ref[8], ref[0]
    best = batch.select_alternative(scores, ref, regions, [base])
    assert len(set(best[[0,3,6]])) <= 2
    assert sorted(np.bincount(best)) == [3]*4
    cost = lambda a: scores[a[:,None] == a].sum()
    assert cost(best) <= cost(ref)
    assert np.array_equal(batch.select_alternative(scores, best, regions, []), best)


def test_install_validates_all_sundays_before_writing(monkeypatch, tmp_path):
    weeks = [{"as_of":"2026-12-06"}, {"as_of":"2026-12-13"}]
    path = tmp_path / "routes.json"
    path.write_text("{}")
    writes = []
    monkeypatch.setattr(batch, "write", lambda target, data: writes.append(target))

    def compile_one(folder, week, routes, grounds):
        if week == weeks[1]:
            raise FileNotFoundError("missing result")
        return {"travel":{"modes":{}}}

    monkeypatch.setattr(batch, "compile_week", compile_one)
    with pytest.raises(FileNotFoundError):
        batch.install(tmp_path, weeks, path)
    assert writes == []
