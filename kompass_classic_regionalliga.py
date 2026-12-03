"""Project the existing five Regionalligen under the 2026/27 rules."""

from kompass_utils import normalize_text


MODEL_ID = "classic_regionalliga"
RULE_SEASON = "2026/27"
RULES = {
    "Nord": "https://www.nordfv.de/der-nfv/satzung-ordnungen/spielordnung",
    "Nordost": "https://www.nofv-online.de/index.php/regionalliga-nordost.html",
    "West": "https://wdfv.de/spielbetrieb/herren-regionalliga-west",
    "Bayern": "https://www.bfv.de/spielbetrieb-verbandsleben/ligabetrieb/regionalliga-bayern",
    "Südwest": "https://res.cloudinary.com/rlsw/image/upload/v1785911302/Spielordnung_RLSW_Stand_Stand_01.08.26_pxvhrg.pdf#page=53",
}
THIRD_REGIONS = {
    "Nord": ("TSV Havelse", "SV Meppen"),
    "Nordost": ("F.C. Hansa Rostock",),
    "West": ("Viktoria Köln", "MSV Duisburg", "Rot-Weiss Essen", "Alemannia Aachen", "Fortuna Düsseldorf",
             "SC Preußen Münster", "SC Fortuna Köln", "SC Verl"),
    "Bayern": ("FC Ingolstadt 04", "SSV Jahn Regensburg", "Würzburger Kickers"),
    "Südwest": ("1. FC Saarbrücken", "SV Wehen Wiesbaden", "VfB Stuttgart II", "TSG 1899 Hoffenheim II",
                "SV Waldhof Mannheim", "SG Sonnenhof Großaspach"),
}
DIRECT = {
    "Nord": ("Niedersachsen",),
    "Nordost": ("NOFV Nord", "NOFV Süd"),
    "West": ("Westfalen", "Westfalen", "Niederrhein", "Mittelrhein"),
    "Bayern": ("Bayernliga Nord", "Bayernliga Süd"),
    "Südwest": ("Baden-Württemberg", "Hessen", "Rheinland-Pfalz/Saar"),
}


def _ordered(rows):
    ranked = sorted(rows, key=lambda row: row["rank"])
    if not ranked or [row["rank"] for row in ranked] != list(range(1, len(ranked) + 1)):
        raise ValueError("Incomplete standings for the classic Regionalliga projection")
    if len({normalize_text(row["team"]) for row in ranked}) != len(ranked):
        raise ValueError("Duplicate clubs in the classic Regionalliga projection")
    return ranked


def _entry(row, origin):
    return {"team": normalize_text(row["team"]), "rank": row["rank"], "origin": origin}


def _playoff_candidates(tables, competitions, rank):
    candidates = []
    for league in competitions:
        if len(tables[league]) < rank:
            raise ValueError(f"Not enough eligible clubs for the promotion round from {league}")
        row = tables[league][rank - 1]
        games = int(row["games"])
        points_per_game = float(row["points"]) / games if games else 0.0
        candidates.append(dict(_entry(row, league), points_per_game=points_per_game))
    return sorted(candidates, key=lambda row: (-row["points_per_game"], row["team"]))


def project_oberliga_promotions(league, oberliga, nordost_bonus=False):
    """Project the direct qualifiers and promotion rounds from rank-ordered eligible rows."""
    places_used = {}
    arrivals = []
    for competition in DIRECT[league]:
        index = places_used.get(competition, 0)
        if len(oberliga[competition]) <= index:
            raise ValueError(f"Not enough eligible direct qualifiers from {competition}")
        arrivals.append(_entry(oberliga[competition][index], competition))
        places_used[competition] = index + 1

    candidates, playoff_note = [], ""
    if league == "Nord":
        candidates = _playoff_candidates(oberliga, ("Bremen", "Hamburg", "Schleswig-Holstein"), 1)
        candidates += _playoff_candidates(oberliga, ("Niedersachsen",), 2)
        candidates.sort(key=lambda row: (-row["points_per_game"], row["team"]))
        winners = candidates[:2]
        playoff_note = "Aufstiegsrunde: Die beiden Teams mit dem höchsten Punktequotienten ihrer Liga werden als Sieger und Zweiter angenommen."
    elif league == "Südwest":
        candidates = _playoff_candidates(oberliga, DIRECT[league], 2)
        winners = candidates[:1]
        playoff_note = "Aufstiegsrunde: Der Vizemeister mit dem höchsten Punktequotienten seiner Liga wird als Sieger angenommen."
    elif league == "Nordost" and nordost_bonus:
        candidates = _playoff_candidates(oberliga, DIRECT[league], 2)
        winners = candidates[:1]
        playoff_note = "Zusatzplatz für Nordost: Der besser bewertete der beiden Zweitplatzierten nach Punktequotient."
    else:
        winners = []
    return arrivals + winners, candidates, [row["team"] for row in winners], playoff_note


def project_classic_regionalliga(regionalliga, third, oberliga, qualification, forced, third_overrides):
    """Apply published season rules and explicit sporting assumptions for open playoffs."""
    promotion = qualification["promoted_to_3liga"]
    if set(regionalliga) != set(RULES) or len(promotion) != 4 or len(set(promotion.values())) != 4:
        raise ValueError("Expected five Regionalligen and four projected 3. Liga promotions")
    third = _ordered(third)
    if len(third) != 20:
        raise ValueError("Expected 20 clubs in the 3. Liga")
    home_regions = {team: league for league, teams in THIRD_REGIONS.items() for team in teams}
    home_regions.update(third_overrides)
    relegated = {}
    for row in third[-4:]:
        name = normalize_text(row["team"])
        if name not in home_regions or home_regions[name] not in RULES:
            raise ValueError(f"Missing association assignment for 3. Liga club {name}")
        relegated[name] = home_regions[name]
    oberliga = {name: _ordered(rows) for name, rows in oberliga.items()}

    leagues = {}
    for league, rows in regionalliga.items():
        rows = _ordered(rows)
        if len(rows) != (19 if league == "Bayern" else 18):
            raise ValueError(f"Unexpected source division size for {league}: {len(rows)}")
        promoted = [team for team, origin in promotion.items() if origin == league]
        original = [_entry(row, f"Regionalliga {league}") for row in rows]
        if set(promoted) - {row["team"] for row in original}:
            raise ValueError(f"Unknown projected promotion from {league}")
        eligible = [row for row in original if row["team"] not in promoted]
        third_entries = [_entry(row, "3. Liga") for row in third[-4:] if relegated[normalize_text(row["team"])] == league]
        arrivals, candidates, winners, playoff_note = project_oberliga_promotions(league, oberliga)

        forced_names = set(forced.get(league, ()))
        if not forced_names <= {row["team"] for row in eligible}:
            raise ValueError(f"Unknown forced relegation in {league}")
        if league == "Bayern":
            available = [row for row in eligible if row["team"] not in forced_names]
            fixed_count = max(0, 2 - len(forced_names))
            cut = len(available) - fixed_count
            permanent, playoff = available[:cut - 2], available[cut - 2:cut]
            candidates = playoff + [_entry(oberliga[name][1], name) for name in DIRECT[league]]
            slots = max(0, 18 - len(permanent) - len(arrivals) - len(third_entries))
            winners = [row["team"] for row in candidates[:slots]]
            stay = permanent + [row for row in playoff if row["team"] in winners]
            arrivals.extend(row for row in candidates[len(playoff):] if row["team"] in winners)
            playoff_note = ("Relegation: Regionalligisten werden als Sieger ihrer Duelle angenommen. Bei einem freien "
                            "Platz gewinnt der besser platzierte Regionalligist die Entscheidung. Sonderfälle bleiben dem BFV vorbehalten.")
        else:
            sporting_slots = len(eligible) + len(third_entries) + len(arrivals) - 18
            limit = {"West": 4, "Südwest": 5}.get(league, len(eligible))
            down_names = set(forced_names)
            for row in reversed(eligible):
                if len(down_names) >= min(limit, sporting_slots):
                    break
                down_names.add(row["team"])
            stay = [row for row in eligible if row["team"] not in down_names]

        staying = {row["team"] for row in stay}
        roster = stay + third_entries + arrivals
        leagues[league] = {
            "source_size": len(rows), "target_size": len(roster), "rules_url": RULES[league],
            "teams": roster, "to_3liga": promoted, "from_3liga": [row["team"] for row in third_entries],
            "to_oberliga": [row["team"] for row in eligible if row["team"] not in staying],
            "from_oberliga": [row["team"] for row in arrivals],
            "playoff_candidates": candidates, "playoff_winners": winners, "playoff_note": playoff_note,
        }

    names = [row["team"] for item in leagues.values() for row in item["teams"]]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate clubs across classic Regionalligen")
    return {
        "reform_rule": "Klassische Regionalligen 2027/28 nach Verbandsregeln und laufenden Tabellen",
        "leagues": leagues,
        "current_regionalliga_after_transitions": {name: [row["team"] for row in item["teams"]]
                                                 for name, item in leagues.items()},
        "promoted_to_3liga": list(promotion),
        "promoted_to_3liga_league": promotion,
        "relegated_from_3liga": list(relegated),
        "relegated_from_3liga_league": relegated,
        "relegated_from_regionalliga": [team for item in leagues.values() for team in item["to_oberliga"]],
        "relegated_from_regionalliga_league": {team: name for name, item in leagues.items() for team in item["to_oberliga"]},
        "promoted_from_oberliga": [team for item in leagues.values() for team in item["from_oberliga"]],
        "playoff_winner_assumption": qualification["playoff_winner_assumption"],
    }
