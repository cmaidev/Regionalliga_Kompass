"""Project and compare the 20- and 22-team 3. Liga formats."""

from itertools import combinations
from statistics import mean

from kompass_utils import haversine_km, normalize_text


MODEL_ID = "third_tier_bfv_22_5"
BFV_PROPOSAL_URL = "https://www.bfv.de/news/sport-politik/2026/11/regionalliga-reform-22-5-antrag-dfb"


def _ranked_teams(rows, size):
    ranked = {row["rank"]: normalize_text(row["team"]) for row in rows if row.get("rank") is not None}
    if set(ranked) != set(range(1, size + 1)) or len(rows) != size or len(set(ranked.values())) != size:
        raise ValueError(f"Expected a complete table with {size} ranked teams")
    return dict(sorted(ranked.items()))


def project_third_tier(third_rows, second_rows, regionalliga_rows, qualification, is_reserve):
    third = _ranked_teams(third_rows, 20)
    second = _ranked_teams(second_rows, 18)
    promoted_to_second = [team for team in third.values() if not is_reserve(team)][:2]
    direct_leagues = qualification["direct_promotion_leagues"]
    playoff_winner = qualification["playoff_winner_assumption"]
    standard_leagues = [*direct_leagues, playoff_winner]
    leaders = {}
    for league, rows in regionalliga_rows.items():
        leader = min(rows, key=lambda row: row["rank"])
        leaders[league] = {"team": normalize_text(leader["team"]), "origin": f"Regionalliga {league}",
                           "rank": leader["rank"]}
    if len(leaders) != 5 or len(set(standard_leagues)) != 4 or set(standard_leagues) - leaders.keys():
        raise ValueError("Expected five Regionalliga leaders and four standard promotion slots")
    extra_league, = leaders.keys() - set(standard_leagues)
    standard = [
        {"team": third[rank], "origin": "3. Liga", "rank": rank}
        for rank in range(1, 17) if third[rank] not in promoted_to_second
    ] + [
        {"team": second[rank], "origin": "2. Bundesliga", "rank": rank} for rank in (17, 18)
    ] + [
        leaders[league] for league in standard_leagues
    ]
    additions = [
        {"team": third[17], "origin": "3. Liga", "rank": 17},
        leaders[extra_league],
    ]
    if len(standard) != 20 or len({row["team"] for row in standard + additions}) != 22:
        raise ValueError("Third-tier projection requires 20 distinct clubs plus two additions")
    return {
        "standard": standard,
        "additions": additions,
        "promoted_to_2bundesliga": promoted_to_second,
        "standard_relegated_from_3liga": [third[rank] for rank in range(17, 21)],
        "relegated_from_3liga": [third[rank] for rank in range(18, 21)],
        "promoted_to_3liga": [row["team"] for row in leaders.values()],
        "promoted_to_3liga_league": {row["team"]: league for league, row in leaders.items()},
        "playoff_winner_assumption": playoff_winner,
    }


def compare_travel(projection, grounds):
    standard = projection["standard"]
    expanded = standard + projection["additions"]
    names = [row["team"] for row in expanded]
    baseline = {row["team"]: 0.0 for row in standard}
    expanded_totals = dict.fromkeys(names, 0.0)
    for first, second in combinations(names, 2):
        a, b = grounds[first], grounds[second]
        km = 2 * haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
        expanded_totals[first] += km
        expanded_totals[second] += km
        if first in baseline and second in baseline:
            baseline[first] += km
            baseline[second] += km

    variants = []
    for title, totals in (("20 Teams · geltender Modus", baseline), ("22 Teams · BFV-Übergang", expanded_totals)):
        teams = len(totals)
        away_games = teams - 1
        average = mean(totals.values())
        variants.append({
            "title": title, "teams": teams, "away_games": away_games,
            "league_km": sum(totals.values()), "avg_season_km": average,
            "avg_trip_km": average / away_games,
        })

    teams = []
    for row in expanded:
        name = row["team"]
        season_20 = baseline.get(name)
        season_22 = expanded_totals[name]
        teams.append({
            **row, "stadium": grounds[name]["stadium"],
            "season_20_km": season_20, "season_22_km": season_22,
            "extra_km": season_22 - season_20 if season_20 is not None else None,
            "avg_trip_20_km": season_20 / (len(baseline) - 1) if season_20 is not None else None,
            "avg_trip_22_km": season_22 / (len(expanded) - 1),
        })
    teams.sort(key=lambda row: (row["extra_km"] is None, -(row["extra_km"] or 0), row["team"]))
    return {
        **projection, "teams": teams, "variants": variants,
        "avg_extra_km": mean(row["extra_km"] for row in teams if row["extra_km"] is not None),
    }
