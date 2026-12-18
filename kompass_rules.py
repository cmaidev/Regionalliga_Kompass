"""Rules for allocating an already qualified pool. Group numbers are interchangeable."""
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def territories(season, oberliga_tables):
    path = Path("data") / f"oberliga_territories_{season.replace('/', '_')}.json"
    if not path.is_file():
        raise ValueError(f"Oberligagebiete für {season} in {path} ergänzen.")
    groups = json.loads(path.read_text(encoding="utf-8"))
    lookup = {}
    for area, teams in groups.items():
        for team in teams + [r["team"] for r in oberliga_tables[area]]:
            if team in lookup:
                raise ValueError(f"Doppeltes Oberligagebiet für {team}")
            lookup[team] = area
    return lookup


def area_groups(assignments, areas):
    result = defaultdict(set)
    for team, league in assignments.items():
        result[areas[team]].add(league)
    return {area: sorted(groups) for area, groups in result.items()}


def projected_seconds(tables):
    from kompass import U23_PATTERN, team_key

    third = next(t["rows"] for t in tables if t["name"] == "3. Liga")
    promoted = [team_key(r["team"]) for r in third if r["fupa_team_level"] == 1][:2]
    rows = [r for t in tables for r in t["rows"]]
    unlicensed = {team_key(r["team"]) for r in rows if r["fupa_team_level"] == 1} - set(promoted)
    return {r["team"] for r in rows if r["fupa_team_level"] == 2
            and team_key(U23_PATTERN.sub("", r["team"])) not in unlicensed}


def allocation_check(assignments, areas, seconds):
    groups = area_groups(assignments, areas)
    counts = Counter(assignments[team] for team in seconds.intersection(assignments))
    return {"areas": groups, "split": [a for a, leagues in groups.items() if len(leagues) > 2],
            "reserves": {league: counts[league] for league in sorted(set(assignments.values()))},
            "review": sorted(league for league, count in counts.items() if count > 7)}


def reserve_alternative(assignments, areas, seconds):
    import kompass

    teams = sorted(assignments)
    groups = sorted(set(assignments.values()))
    if not allocation_check(assignments, areas, seconds)["review"]:
        return None
    if len(seconds.intersection(teams)) > 7 * len(groups):
        return {"impossible": True}
    old = np.array([groups.index(assignments[t]) for t in teams])
    distances = kompass.compute_distance_matrix_km(kompass.build_clubs(teams))
    new = constrained_labels(old, distances, [areas[t] for t in teams],
                             [i for i, t in enumerate(teams) if t in seconds])
    changed = {t: groups[new[i]] for i, t in enumerate(teams) if new[i] != old[i]}
    delta = kompass.average_away_distance_per_club(new, distances, 20) - kompass.average_away_distance_per_club(old, distances, 20)
    return {"changes": changed, "extra_round_trip_km": round(2 * delta, 3)}


def constrained_labels(labels, distances, regions, reserves=None):
    """Fit equal groups to existing travel costs, then improve actual pair distances."""
    labels = np.asarray(labels, dtype=int)
    n = len(labels)
    k = len(set(labels))
    if n % k or len(regions) != n or set(labels) != set(range(k)):
        raise ValueError("Invalid group sizes or indices")
    cap = n // k
    indices = defaultdict(list)
    for i, area in enumerate(regions):
        indices[area].append(i)
    reserve_ids = [] if reserves is None else list(reserves)
    if len(reserve_ids) > k * 7:
        raise ValueError("Mehr als sieben zweite Mannschaften je Staffel unvermeidbar.")

    # x[i,g] selects a group for the club, y[a,g] activates a group for its territory.
    size = (n + len(indices)) * k
    rows, lower, upper = [], [], []

    def limit(columns, low, high, values=1):
        row = np.zeros(size)
        row[columns] = values
        rows.append(row)
        lower.append(low)
        upper.append(high)

    for i in range(n):
        limit(slice(i * k, (i + 1) * k), 1, 1)
    for g in range(k):
        limit(slice(g, n * k, k), cap, cap)
        if reserve_ids:
            limit([i * k + g for i in reserve_ids], 0, 7)
    for a, members in enumerate(indices.values(), start=n):
        limit(slice(a * k, (a + 1) * k), 0, 2)
        for g in range(k):
            limit([i * k + g for i in members] + [a * k + g],
                  -np.inf, 0, [1] * len(members) + [-len(members)])

    costs = np.zeros(size)
    costs[:n*k] = (distances @ np.eye(k)[labels]).ravel()
    result = milp(costs, integrality=1, bounds=Bounds(0, 1),
                  constraints=LinearConstraint(rows, lower, upper))
    if not result.success:
        raise ValueError(f"Keine zulässige Staffeleinteilung gefunden: {result.message}")
    out = result.x[:n*k].reshape(n, k).argmax(axis=1)

    def valid():
        return (all(len(set(out[members])) <= 2 for members in indices.values())
                and (not reserve_ids or max(Counter(out[reserve_ids]).values()) <= 7))

    if not valid() or any(v != cap for v in Counter(out).values()):
        raise ValueError("Ungültige Solver-Ausgabe")
    while True:
        sums = distances @ np.eye(k)[out]
        delta = sums[:, out] - sums[np.arange(n), out, None]
        gain = delta + delta.T - 2 * distances
        i, j = np.where(np.triu((out[:, None] != out) & (gain < -1e-8), 1))
        for pos in np.argsort(gain[i, j]):
            a, b = i[pos], j[pos]
            out[a], out[b] = out[b], out[a]
            if valid():
                break
            out[a], out[b] = out[b], out[a]
        else:
            return out


def constrain_ranking(clubs, distances, ranked, areas):
    import kompass

    regions = [areas[c.name] for c in clubs]
    candidates = {}
    for row in ranked:
        labels = np.asarray(row["labels_matrix"], dtype=int)
        if any(len(v) > 2 for v in area_groups(dict(enumerate(labels)), regions).values()):
            labels = constrained_labels(labels, distances, regions)
            score = kompass.objective_intra_league_sum(labels, distances)
            row = dict(row, labels_matrix=labels.tolist(), matrix_intra_km=score,
                       matrix_avg_away_km=kompass.average_away_distance_per_club(labels, distances, 20),
                       origin="territories")
        candidates.setdefault(kompass.solution_signature_unlabeled(clubs, labels, 4), row)
    ordered = sorted(candidates.values(), key=lambda row: row["matrix_intra_km"])
    return [dict(row, rank=i) for i, row in enumerate(ordered, 1)]


def apply_weekly_rules(raw, teams, areas):
    import kompass

    raw = raw.get("distance_search", raw)
    missing = set(teams) - areas.keys()
    if missing:
        raise ValueError(f"Oberligagebiet ergänzen: {sorted(missing)}")
    if all(len(v) <= 2 for v in area_groups(raw["assignments"], areas).values()):
        return raw
    clubs = kompass.build_clubs(sorted(teams))
    ranked = constrain_ranking(clubs, kompass.compute_distance_matrix_km(clubs), raw["ranked"], areas)
    best = ranked[0]
    return dict(raw, distance_search=raw, ranked=ranked, unique_solutions=len(ranked),
                assignments=kompass.labels_to_named_leagues(clubs, np.asarray(best["labels_matrix"]), 4),
                score_avg_away_km=round(float(best["matrix_avg_away_km"]), 4))


def ranked_comparison(pool, ranked, areas, seconds, points, roads):
    """Compare saved solutions for one Sunday, using the published group names."""
    from kompass_history import compare_assignments
    from kompass_roads import road_trips
    from kompass_utils import haversine_km

    teams = sorted(pool)
    results = []
    for row in sorted(ranked, key=lambda r: r["rank"]):
        rank = row["rank"]
        if not 1 <= rank <= 10:
            continue
        labels = row["labels_matrix"]
        if len(teams) != len(labels) or sorted(Counter(labels).values()) != [20] * 4:
            raise ValueError(f"Ungültige Staffelgrößen in Rang {rank}")
        raw = dict(zip(teams, labels))
        changes = compare_assignments(pool, raw)["league_changes"]
        names = {c["league"]: c["previous_league"] for c in changes}
        allocation = {team: names[label] for team, label in raw.items()}
        if rank == 1 and allocation != pool:
            raise ValueError("Rang 1 und Hauptkarte unterscheiden sich")
        check = allocation_check(allocation, areas, seconds)
        if check["split"] or any(item["assignments"] == allocation for item in results):
            continue
        routes = roads if rank == 1 or not roads else road_trips(allocation, points)
        totals = {}
        for team in teams:
            rivals = [t for t in teams if t != team and allocation[t] == allocation[team]]
            km = sum(2 * haversine_km(*points[team], *points[t]) for t in rivals)
            totals[team] = {"air": round(km, 4)}
            if routes:
                trips = routes["trips"][team].values()
                totals[team].update(road=round(sum(r[0] for r in trips), 3),
                                    seconds=sum(r[1] for r in trips), long=sum(r[2] for r in trips))
        results.append({"rank": rank, "assignments": allocation, "totals": totals, "review": check["review"]})
    return results


def dashboard_data(week, grounds, season, ranked=()):
    """Prepare scenario substitutions from the same standings as the published projection."""
    from kompass_roads import road_trips

    tables = week["tables"]
    by_league = {t["name"]: t["rows"] for t in tables}
    areas = territories(season, by_league)
    seconds = projected_seconds(tables)
    moves = week["transitions"]
    slots = moves["reform_qualification"]["regional_start_slots"]
    pool = week["assignments"]
    promoted = moves["promoted_to_3liga_league"]
    excluded = {t for teams in moves["forced_regionalliga_relegations"].values() for t in teams}
    excluded.update(r["team"] for t in tables for r in t["rows"]
                    if r["fupa_team_level"] != 1 and r["team"] not in seconds)
    eligible = {name: [r["team"] for r in rows if r["team"] not in excluded]
                for name, rows in by_league.items()}

    def next_team(name):
        return next((t for t in eligible[name] if t not in pool and t not in promoted), None)

    promotions, replacements = {}, {}
    for league, candidates in eligible.items():
        if league == "3. Liga":
            continue
        replacement = next_team(league)
        winner = next((t for t, region in promoted.items() if region == league), None)
        for team in candidates:
            if team not in pool:
                continue
            if replacement in grounds:
                replacements[team] = replacement
            if league in slots and winner in grounds:
                promotions[team] = winner
    playoff = moves["reform_qualification"]["third_liga_playoff_winner_assumption"]
    other = next((region for region in slots if region not in promoted.values()), None)
    if other and eligible[other] and eligible[other][0] in pool:
        winner = next((t for t, region in promoted.items() if region == playoff), None)
        new, dropped = next_team(other), next((t for t in reversed(eligible[playoff]) if t in pool), None)
        if winner in grounds and new in grounds and dropped:
            promotions[eligible[other][0]] = new
            playoff_swap = {eligible[other][0]: [dropped, winner]}
        else:
            playoff_swap = {}
    else:
        playoff_swap = {}

    # Reversing the shared place also changes which Regionalliga incumbents stay.
    bayern = {}
    nofv = [t for name in ("NOFV Nord", "NOFV Süd") for t in eligible[name][1:] if t in pool]
    bye = next((t for t in reversed(eligible["Bayern"]) if t in pool), None)
    retained = next_team("Nordost")
    if len(nofv) == 1 and bye and retained in grounds:
        for name in ("Bayernliga Nord", "Bayernliga Süd"):
            challenger = next_team(name)
            if challenger in grounds:
                bayern[challenger] = {nofv[0]: retained, bye: challenger}

    names = set(pool) | set(promotions.values()) | set(replacements.values())
    names.update(t for sub in bayern.values() for t in sub.values())
    names.update(pair[1] for pair in playoff_swap.values())
    points = {team: [grounds[team]["lat"], grounds[team]["lon"]] for team in sorted(names)}
    roads = road_trips(pool, points)
    return {"areas": {t: areas[t] for t in points}, "seconds": sorted(seconds & names),
            "grounds": points, "ineligible": sorted(excluded), "promotions": promotions,
            "replacements": replacements, "bayern": bayern, "playoff": playoff_swap,
            "roads": roads, "ranks": ranked_comparison(pool, ranked, areas, seconds, points, roads)}
