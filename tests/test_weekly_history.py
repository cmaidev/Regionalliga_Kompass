import copy
import csv
from datetime import date, datetime
import json
from pathlib import Path

import pytest

import kompass
import kompass_weekly as weekly
from kompass_history import summarize_snapshots
from kompass_report import create_index_html, render_weekly_history
from kompass_utils import load_verified_stadiums


def match(kickoff, home="A", away="B", score=(2, 0)):
    return dict(id=kickoff, kickoff=kickoff, home=home, away=away,
                home_goals=score[0], away_goals=score[1])


def league(matches, name="Test", kind="regionalliga"):
    return dict(name=name, kind=kind, second_sort="goal_diff", matches=matches,
                teams=[dict(team=team, level="1", penalty_points=0) for team in "ABCDEF"])


def test_cutoff_uses_berlin_midnight_and_actual_played_date():
    source = league([match("2026-08-30T21:59:00+00:00"),
                     match("2026-08-30T22:00:00+00:00", "B", "A")])
    rows = {row["team"]: row for row in weekly.reconstruct_table(source, date(2026, 8, 30))}
    assert rows["A"]["games"] == 1 and rows["A"]["points"] == 3
    assert rows["B"]["goals_against"] == 2
    later = weekly.reconstruct_table(source, date(2026, 9, 6))
    assert next(row for row in later if row["team"] == "A")["games"] == 2


def test_current_penalties_and_fully_tied_rows_are_explicit():
    source = league([match("2026-08-01T12:00:00+00:00")])
    source["teams"][0]["penalty_points"] = 3
    rows = weekly.reconstruct_table(source, date(2026, 8, 30))
    assert rows[0]["team"] == "A" and rows[0]["points"] == 0
    c = next(row for row in rows if row["team"] == "C")
    assert c["ranking_tie"] == ["D", "E", "F"]
    assert all(row["mark"] is None for row in rows)


def test_third_liga_relegation_marks_follow_historical_bottom_four():
    rows = weekly.reconstruct_table(league([match("2026-08-01T12:00:00+00:00")], kind="third_liga"), date(2026, 8, 30))
    assert [row["rank"] for row in rows if row["mark"] == "down"] == [3, 4, 5, 6]


def test_direct_comparison_starts_at_midseason_using_only_completed_results():
    source = league([
        match("2026-08-01T12:00:00Z", "B", "A", (1, 0)),
        match("2026-08-02T12:00:00Z", "A", "C", (10, 0)),
        match("2026-08-03T12:00:00Z", "D", "A", (1, 0)),
        match("2026-08-04T12:00:00Z", "C", "B", (1, 0)),
        match("2026-08-05T12:00:00Z", "D", "B", (1, 0)),
        match("2026-08-09T12:00:00Z", "C", "D", (1, 0)),
    ])
    source["teams"] = source["teams"][:4]
    source["second_sort"] = "direct_comparison"
    before = [row["team"] for row in weekly.reconstruct_table(source, date(2026, 8, 8))]
    after = [row["team"] for row in weekly.reconstruct_table(source, date(2026, 8, 9))]
    assert before.index("A") < before.index("B")
    assert after.index("B") < after.index("A")
    assert after.index("C") < after.index("D")
    source["second_sort"] = "goal_diff"
    overall = [row["team"] for row in weekly.reconstruct_table(source, date(2026, 8, 9))]
    assert overall.index("A") < overall.index("B")


def test_all_leagues_must_have_started_and_sunday_must_be_complete():
    sources = [league([match("2026-08-01T12:00:00+00:00")], str(i)) for i in range(19)]
    sources.append(league([match("2026-08-28T12:00:00+00:00")], "last"))
    cutoffs, openings = weekly.weekly_cutoffs(sources, date(2026, 9, 6), date(2026, 9, 6))
    assert cutoffs == [date(2026, 8, 30)] and openings["last"] == date(2026, 8, 28)
    assert weekly.weekly_cutoffs(sources, date(2026, 9, 7))[0][-1] == date(2026, 9, 6)
    with pytest.raises(ValueError, match="20 input leagues"):
        weekly.weekly_cutoffs(sources[:-1], date(2026, 9, 7))
    sources[-1]["matches"] = []
    assert weekly.weekly_cutoffs(sources, date(2026, 9, 7))[0] == []


@pytest.mark.parametrize("day, expected", [(19, 18), (21, 18), (24, 18), (25, 18), (26, 25)])
def test_midweek_and_sunday_runs_reference_the_last_completed_sunday(day, expected):
    today = date(2026, 10, day)
    assert weekly.latest_completed_sunday(today, today) == date(2026, 10, expected)
    assert weekly.latest_completed_sunday(date(2026, 10, 18), date(2026, 10, 21)) == date(2026, 10, 18)


@pytest.mark.parametrize("retrieved_at, download", [("2026-10-21T10:00:00Z", False),
                                                   ("2026-10-18T10:00:00Z", True)])
def test_midweek_update_catches_up_sundays_and_refreshes_only_if_needed(tmp_path, monkeypatch, retrieved_at, download):
    dataset = json.loads(Path("data/weekly_results_2026_27.json").read_text(encoding="utf-8"))
    dataset["retrieved_at"] = retrieved_at
    monkeypatch.chdir(tmp_path)
    Path("data").mkdir()
    Path("data/weekly_results_2026_27.json").write_text(json.dumps(dataset), encoding="utf-8")

    class Friday(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 10, 23, 12, tzinfo=weekly.BERLIN).astimezone(tz)

    monkeypatch.setattr(weekly, "datetime", Friday)
    fetched = []
    def fetch(spec, season, through, session):
        fetched.append(spec["name"])
        return next(source for source in dataset["leagues"] if source["name"] == spec["name"])
    monkeypatch.setattr(weekly, "fetch_league", fetch)
    monkeypatch.setattr(weekly, "build_weekly_projections", lambda data, weeks, *args: weeks)
    weeks = weekly.update_weekly_history()
    assert len(fetched) == (20 if download else 0)
    assert len(weeks) == 8 and weeks[-1]["as_of"] == "2026-10-18"
    assert all(date.fromisoformat(week["as_of"]).weekday() == 6 for week in weeks)


def test_persistent_sunday_solutions_survive_deleted_runtime_cache(tmp_path, monkeypatch):
    dataset = json.loads(Path("data/weekly_results_2026_27.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(weekly, "WEEKLY_DIR", tmp_path / "archive")
    calls = []

    def test_search(clubs, positions, distances, seeds):
        labels = seeds[0][1]
        calls.append(tuple(club.name for club in clubs))
        profile = kompass.full_search_config()
        requested_runs = profile["phase1_runs"] + len(seeds)
        return ([{"rank": 1, "run": 1, "seed": 1, "labels_matrix": labels,
                  "matrix_avg_away_km": 150.0, "matrix_intra_km": 114000.0,
                  "centroid_avg_away_km": 150.0}], requested_runs, profile)

    monkeypatch.setattr(kompass, "optimize_ranked_kompass", test_search)
    weeks, openings = weekly.prepare_weeks(dataset, date(2026, 9, 6), tmp_path / "work")
    reduced = weekly.build_weekly_projections(dataset, weeks, openings, tmp_path / "work", runs=50)
    first = weekly.build_weekly_projections(dataset, weeks, openings, tmp_path / "work", runs=None)
    assert len(calls) == 4
    assert first["search_profile"]["mode"] == "heuristic_full"
    assert first["snapshots"][0]["id"] != reduced["snapshots"][0]["id"]

    def unexpected_search(*args, **kwargs):
        pytest.fail("A stored Sunday with the same pool and search settings must be reused")

    monkeypatch.setattr(kompass, "optimize_ranked_kompass", unexpected_search)
    weeks, openings = weekly.prepare_weeks(dataset, date(2026, 9, 6), tmp_path / "empty-runtime")
    rebuilt = weekly.build_weekly_projections(dataset, weeks, openings, tmp_path / "empty-runtime", runs=None)
    assert rebuilt["snapshots"] == first["snapshots"]
    assert rebuilt["search_results"] == first["search_results"]


def test_dashboard_uses_sunday_metrics_and_keeps_run_archive_in_details(tmp_path):
    from lxml import html

    payload = json.loads(Path("data/weekly_projections/2026_27_to_2027_28.json").read_text(encoding="utf-8"))
    path = tmp_path / "index.html"
    create_index_html(dict(weekly_history=payload, source_season="2026/27", target_season="2027/28",
                           variants=[dict(id="rank1", overall_avg_km=150.0)]), str(path))
    document = html.fromstring(path.read_text(encoding="utf-8"))
    ids = document.xpath('//@id')
    assert len(ids) == len(set(ids))
    panels = ["overview", "club", "qualification", "weekly", "fahrtdistanz", "travel"]
    assert document.xpath('//*[@data-view-panel]/@id') == panels
    assert document.xpath('//nav/a/@data-view-link') == panels
    assert document.xpath('//nav/a[@href="#fahrtdistanz"]/text()') == ["Fahrtdistanz"]
    assert len(document.xpath('//*[@id="fahrtdistanz"]//*[@id="objectives" or @id="road-report"]')) == 2
    assert len(document.xpath('//*[@id="travel"]//*[@id="model-score-grid" or @id="overall-table"]')) == 2
    assert document.xpath('//*[@id="projection-history"]/ancestor::section[@data-view-panel]/@id') == ["travel"]
    assert document.xpath('//details[@id="models" and not(@open)]')
    assert document.xpath('//h2[text()="Stabilität der Prognose"]/ancestor::section[@data-view-panel]/@id') == ["weekly"]
    latest = payload["summary"]["latest"]
    stats = document.xpath('//*[@id="weekly-history"]//div[@class="summary-card"]/strong/text()')
    assert stats[1:] == [str(latest["switch_count"]), str(len(latest["entered"])), str(len(payload["snapshots"]))]
    expected_stability = f'{100 * (latest["shared_count"] - latest["switch_count"]) / latest["shared_count"]:.1f} %'.replace(".", ",")
    assert stats[0] == expected_stability


def test_first_team_and_reserve_names_remain_distinct():
    team = {"name": {"full": "Fortuna Düsseldorf"}, "level": "1"}
    assert weekly.fupa_team_name(team) == "Fortuna Düsseldorf"
    assert weekly.fupa_team_name(dict(team, level="2")) == "Fortuna Düsseldorf II"
    assert kompass.TEAM_NAME_NORMALIZATION_OVERRIDES_BY_SEASON["2025/26"]["Fortuna Düsseldorf"] == "Fortuna Düsseldorf II"


def test_only_completed_league_results_enter_reconstruction():
    teams = [{"id": i, "name": {"full": team}, "level": "1"} for i, team in enumerate("AB", 1)]
    rows = [dict(team=team, rank=i, matches=1, points=3 if i == 1 else 0,
                 ownGoals=2 if i == 1 else 0, againstGoals=0 if i == 1 else 2,
                 penaltyPoints=0) for i, team in enumerate(teams, 1)]
    played = dict(id=1, slug="played", kickoff="2026-08-01T12:00:00Z", category="league",
                  section="POST", homeTeam={"id": 1}, awayTeam={"id": 2}, homeGoal=2, awayGoal=0,
                  flags=["verdict"])
    raw = {"table": {"standings": rows, "secondSort": "goal_diff"},
           "matches": [played, dict(played, id=2, section="PRE"),
                       dict(played, id=3, category="cup"), dict(played, id=4, homeGoal=None)]}
    spec = dict(name="Test", kind="regionalliga", sources={"fupa": "example"}, table_pick=0)
    result = weekly.normalize_league(raw, spec)
    assert len(result["matches"]) == 1 and result["matches"][0]["awarded"] is True
    raw["matches"].append(played)
    with pytest.raises(ValueError, match="Duplicate match"):
        weekly.normalize_league(raw, spec)


@pytest.fixture
def cancellation_source():
    teams = [{"id": index, "name": {"full": name}, "level": "1"}
             for index, name in enumerate("AB", 1)]
    rows = [dict(team=teams[0], rank=1, matches=2, points=4, ownGoals=2, againstGoals=0, penaltyPoints=0),
            dict(team=teams[1], rank=2, matches=2, points=1, ownGoals=0, againstGoals=2, penaltyPoints=0)]
    played = dict(id=1, slug="played", kickoff="2026-11-01T12:00:00Z", category="league",
                  section="POST", homeTeam={"id": 1}, awayTeam={"id": 2}, homeGoal=2, awayGoal=0, flags=[])
    cancelled = dict(played, id=2, slug="cancelled", kickoff="2026-11-28T12:00:00Z",
                     homeGoal=0, awayGoal=0, flags=["cancelled"])
    raw = {"table": {"standings": rows, "secondSort": "goal_diff"}, "matches": [played, cancelled]}
    spec = dict(name="Test", kind="regionalliga", sources={"fupa": "https://example.org"}, table_pick=0)
    return raw, spec


def test_cancelled_placeholder_is_audited_but_never_counted_as_a_played_draw(cancellation_source):
    raw, spec = cancellation_source
    original = copy.deepcopy(raw)
    result = weekly.normalize_league(raw, spec)
    assert raw == original
    assert [item["id"] for item in result["matches"]] == [1]
    assert [item["id"] for item in result["table_corrections"]] == [2]
    assert result["teams"][0]["published"]["points"] == 4
    rebuilt = weekly.reconstruct_table(result, date(2026, 11, 29))
    assert [(row["team"], row["games"], row["points"]) for row in rebuilt] == [("A", 1, 3), ("B", 1, 0)]
    weekly.validate_current_totals(json.loads(json.dumps(result)))


@pytest.mark.parametrize("score", [(None, None), (0, 0), (3, 1)])
def test_cancelled_scores_are_ignored_when_table_already_excludes_fixture(cancellation_source, score):
    raw, spec = cancellation_source
    for row in raw["table"]["standings"]:
        row["matches"] -= 1
        row["points"] -= 1
    raw["matches"][1].update(homeGoal=score[0], awayGoal=score[1])
    result = weekly.normalize_league(raw, spec)
    assert [item["id"] for item in result["matches"]] == [1]
    assert result["table_corrections"] == []


def test_table_can_count_only_some_cancelled_placeholders(cancellation_source):
    raw, spec = cancellation_source
    raw["matches"].append(dict(raw["matches"][1], id=3, slug="other-cancellation"))
    result = weekly.normalize_league(raw, spec)
    assert len(result["cancelled_matches"]) == 2
    assert len(result["table_corrections"]) == 1
    assert len(result["matches"]) == 1


@pytest.mark.parametrize("flags", [["cancelled", "verdict"], ["aborted", "verdict"], []])
def test_explicit_awards_and_played_goalless_draws_still_count(cancellation_source, flags):
    raw, spec = cancellation_source
    raw["matches"][1]["flags"] = flags
    result = weekly.normalize_league(raw, spec)
    assert len(result["matches"]) == 2
    assert result["matches"][1]["awarded"] == ("verdict" in flags)
    assert not result["table_corrections"]


def test_rescheduled_fixture_counts_only_after_it_is_played(cancellation_source):
    raw, spec = cancellation_source
    raw["matches"].append(dict(raw["matches"][1], id=3, slug="rescheduled", flags=[],
                               kickoff="2026-12-05T12:00:00Z"))
    result = weekly.normalize_league(raw, spec)
    assert not result["table_corrections"]
    assert weekly.reconstruct_table(result, date(2026, 11, 29))[0]["games"] == 1
    assert weekly.reconstruct_table(result, date(2026, 12, 6))[0]["games"] == 2


@pytest.mark.parametrize("problem", ["points", "goals", "unexplained_draw", "rank", "aborted"])
def test_cancellation_handling_does_not_hide_other_source_errors(cancellation_source, problem):
    raw, spec = cancellation_source
    if problem == "points":
        raw["table"]["standings"][0]["points"] += 1
    elif problem == "goals":
        raw["table"]["standings"][0]["ownGoals"] += 1
    elif problem == "unexplained_draw":
        raw["matches"].pop()
    elif problem == "rank":
        for row in raw["table"]["standings"]:
            row["rank"] = 3 - row["rank"]
    else:
        raw["matches"][1]["flags"] = ["aborted"]
    with pytest.raises(ValueError):
        weekly.normalize_league(raw, spec)


def test_historical_inputs_never_fall_back_and_restore_live_state(tmp_path):
    sources = {"fupa": "https://example.org/table"}
    key = json.dumps([sources, 0], sort_keys=True)
    original_paths = (kompass.SEASON_TRANSITIONS_FILE, kompass.CACHE_FILE)
    original_standings = kompass.RECALCULATION_STANDINGS
    with pytest.raises(RuntimeError, match="Missing historical table"):
        with weekly.historical_inputs({key: [{"team": "A", "rank": 1}]}, tmp_path):
            rows, provider, _ = kompass.extract_standings_rows_with_fallback(sources)
            assert rows[0]["team"] == "A" and provider == "reconstructed_fupa"
            kompass.extract_standings_rows_with_fallback({"fupa": "missing"})
    assert kompass.TABLE_SNAPSHOT_OVERRIDE is None
    assert kompass.RECALCULATION_STANDINGS is original_standings
    assert (kompass.SEASON_TRANSITIONS_FILE, kompass.CACHE_FILE) == original_paths


def test_cached_results_reproduce_all_twenty_published_tables():
    dataset = json.loads(Path("data/weekly_results_2026_27.json").read_text(encoding="utf-8"))
    assert len(dataset["leagues"]) == 20
    for source in dataset["leagues"]:
        weekly.validate_current_totals(source)
    changed = copy.deepcopy(dataset["leagues"][0])
    changed["matches"][0]["home_goals"] += 1
    with pytest.raises(ValueError, match="published table"):
        weekly.validate_current_totals(changed)


def test_all_saved_historical_pools_use_the_dfb_reform_selection(tmp_path):
    dataset = json.loads(Path("data/weekly_results_2026_27.json").read_text(encoding="utf-8"))
    weeks, _ = weekly.prepare_weeks(dataset, date(2026, 11, 29), tmp_path)
    assert [weeks[0]["as_of"], weeks[-1]["as_of"]] == ["2026-08-30", "2026-11-29"]
    assert len(weeks) == 14
    grounds = load_verified_stadiums("2026/27")
    for week in weeks:
        assert len(set(week["teams"])) == 80
        assert set(week["teams"]) <= set(grounds)
        assert len(week["tables"]) == 20
        transitions = week["transitions"]
        quotas = transitions["reform_qualification"]
        assert quotas["shared_oberliga_slot"] == "Nordost"
        assert len(transitions["promoted_to_3liga"]) == len(transitions["relegated_from_3liga"]) == 4
        arrivals = set(transitions["promoted_from_oberliga"])
        assert len(arrivals) == 16
        regions = transitions["current_regionalliga_after_transitions"]
        assert {name: len(members) for name, members in regions.items()} == kompass.DFB_REGIONAL_START_SLOTS
        assert {name: len(arrivals.intersection(members)) for name, members in regions.items()} == kompass.DFB_OBERLIGA_SLOTS
    assert "ZFC Meuselwitz" in weeks[-1]["transitions"]["promoted_from_oberliga"]
    assert "Eintracht Rheine" in weeks[0]["teams"]
    tables = {source["table_key"]: weekly.reconstruct_table(source, date(2026, 8, 30)) for source in dataset["leagues"]}
    with weekly.historical_inputs(tables, tmp_path / "reference"):
        assert kompass.select_teams_for_season(80) == weeks[0]["teams"]


def test_weekly_csv_baseline_is_blank_and_group_renaming_is_ignored(tmp_path):
    assignments = {team: "Nord" if team in "AB" else "Süd" for team in "ABCD"}
    renamed = {team: "Süd" if value == "Nord" else "Nord" for team, value in assignments.items()}
    snapshots = [dict(id=str(i), as_of=f"2026-09-{i:02d}", captured_at=f"2026-09-{i:02d}T21:59:00Z",
                      assignments=value, score_avg_away_km=150, selection_ties=[], tables=[])
                 for i, value in enumerate([assignments, renamed], 1)]
    payload = dict(source_season="2026/27", target_season="2027/28", valuation_note=weekly.VALUATION_NOTE,
                   snapshots=snapshots, search_profile={"phase1_runs": 50},
                   summary=summarize_snapshots(snapshots, renamed, "2026/27", "2027/28"))
    weekly.export_weekly_metrics(payload, tmp_path)
    with (tmp_path / "csv/kompass_weekly_changes.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["switch_count"] == "" and rows[1]["switch_count"] == "0"
    assert "weekly-date" in render_weekly_history(payload)
    assert "Spielwertungs- und Punktabzugsstand" in render_weekly_history(payload)
    payload["source_corrections"] = [{"league": "Test", "source_url": "https://example.org",
                                      "matches": [dict(home="A<script>", away="B", kickoff="2026-11-28T12:00:00Z")]}]
    weekly.export_weekly_metrics(payload, tmp_path)
    exported = json.loads((tmp_path / "json/kompass_weekly_changes.json").read_text(encoding="utf-8"))
    assert exported["source_corrections"] == payload["source_corrections"]
    rendered = render_weekly_history(payload)
    assert 'id="weekly-source-corrections"' in rendered
    assert "28.11.2026" in rendered and "A&lt;script&gt;" in rendered
    assert "weder als Spiel noch als Punkt" in rendered
