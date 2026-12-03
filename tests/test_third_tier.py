import pytest

from kompass_third_tier import compare_travel, project_third_tier
from kompass_utils import haversine_km


@pytest.mark.parametrize(("playoff_winner", "extra_league"), [("Nord", "Bayern"), ("Bayern", "Nord")])
def test_transition_adds_seventeenth_and_fifth_regional_champion(playoff_winner, extra_league):
    third = [{"rank": rank, "team": f"Third {rank}"} for rank in reversed(range(1, 21))]
    second = [{"rank": rank, "team": f"Second {rank}"} for rank in range(1, 19)]
    regionalliga = {
        league: [{"rank": 2, "team": f"{league} runner-up"}, {"rank": 1, "team": league}]
        for league in ("Nord", "Nordost", "West", "Südwest", "Bayern")
    }

    projection = project_third_tier(
        third, second, regionalliga,
        {"direct_promotion_leagues": ["West", "Südwest", "Nordost"], "playoff_winner_assumption": playoff_winner},
        is_reserve=lambda team: team == "Third 2",
    )

    standard = {row["team"] for row in projection["standard"]}
    assert len(standard) == 20
    assert projection["promoted_to_2bundesliga"] == ["Third 1", "Third 3"]
    assert {"Second 17", "Second 18", "Third 2", playoff_winner} <= standard
    assert projection["relegated_from_3liga"] == ["Third 18", "Third 19", "Third 20"]
    assert [row["team"] for row in projection["additions"]] == ["Third 17", extra_league]


def test_round_trip_totals_and_additional_distance_use_the_same_clubs():
    projection = {
        "standard": [{"team": "A"}, {"team": "B"}],
        "additions": [{"team": "C"}, {"team": "D"}],
    }
    grounds = {team: {"stadium": team, "lat": 50.0, "lon": lon}
               for team, lon in (("A", 8.0), ("B", 8.0), ("C", 9.0), ("D", 10.0))}
    result = compare_travel(projection, grounds)
    extra = 2 * (haversine_km(50, 8, 50, 9) + haversine_km(50, 8, 50, 10))
    teams = {row["team"]: row for row in result["teams"]}
    baseline, expanded = result["variants"]

    assert baseline["league_km"] == 0
    assert expanded["away_games"] == 3
    assert teams["A"]["season_20_km"] == 0
    assert teams["A"]["extra_km"] == pytest.approx(extra)
    assert teams["A"]["avg_trip_22_km"] == pytest.approx(extra / 3)
    assert teams["D"]["extra_km"] is None
    assert result["avg_extra_km"] == pytest.approx(extra)
    assert expanded["league_km"] == pytest.approx(sum(row["season_22_km"] for row in teams.values()))
