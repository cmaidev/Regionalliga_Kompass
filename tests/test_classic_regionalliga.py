import pytest

from kompass_classic_regionalliga import DIRECT, project_classic_regionalliga


def _projection(relegated, playoff_winner="Nord"):
    def standings(league, size):
        return [{"team": f"{league} {rank}", "rank": rank, "points": 50 - rank, "games": 20}
                for rank in range(1, size + 1)]

    regionalliga = {league: standings(league, 19 if league == "Bayern" else 18) for league in DIRECT}
    competitions = set().union(*DIRECT.values(), ("Bremen", "Hamburg", "Schleswig-Holstein"))
    oberliga = {league: standings(league, 3) for league in competitions}
    third = standings("Third", 20)
    for row, team in zip(third[-4:], relegated):
        row["team"] = team
    qualification = {
        "promoted_to_3liga": {f"{league} 1": league for league in ("West", "Südwest", "Nordost", playoff_winner)},
        "playoff_winner_assumption": playoff_winner,
    }
    return project_classic_regionalliga(regionalliga, third, oberliga, qualification, {}, {})


@pytest.mark.parametrize(("west_clubs", "size", "down"), [(0, 18, 3), (1, 18, 4), (2, 19, 4)])
def test_west_relegation_limit_preserves_possible_larger_division(west_clubs, size, down):
    trips = ["SC Fortuna Köln", "SC Verl"][:west_clubs] + [
        "TSV Havelse", "SG Sonnenhof Großaspach", "F.C. Hansa Rostock", "SV Meppen",
    ][:4 - west_clubs]
    west = _projection(trips)["leagues"]["West"]
    assert west["target_size"] == size
    assert len(west["to_oberliga"]) == down
    assert west["from_oberliga"] == ["Westfalen 1", "Westfalen 2", "Niederrhein 1", "Mittelrhein 1"]


def test_relegations_and_playoffs_follow_affiliation_and_division_balance():
    down = ["TSV Havelse", "F.C. Hansa Rostock", "SC Verl", "SG Sonnenhof Großaspach"]
    classic = _projection(down)["leagues"]
    assert all(league["target_size"] == 18 for league in classic.values())
    assert classic["Nord"]["from_3liga"] == ["TSV Havelse"]
    assert classic["Nord"]["to_oberliga"] == ["Nord 16", "Nord 17", "Nord 18"]
    assert classic["Nordost"]["to_oberliga"] == ["Nordost 17", "Nordost 18"]
    assert classic["Südwest"]["to_oberliga"] == ["Südwest 15", "Südwest 16", "Südwest 17", "Südwest 18"]
    assert classic["Bayern"]["playoff_winners"] == ["Bayern 16"]
    assert classic["Bayern"]["to_oberliga"] == ["Bayern 17", "Bayern 18", "Bayern 19"]

    alternate = _projection(down, playoff_winner="Bayern")["leagues"]
    assert alternate["Nord"]["to_oberliga"] == ["Nord 15", "Nord 16", "Nord 17", "Nord 18"]
    assert alternate["Bayern"]["playoff_winners"] == ["Bayern 16", "Bayern 17"]
