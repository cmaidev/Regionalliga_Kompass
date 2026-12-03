"""Comparable two-division fourth-tier scenarios on one qualified pool."""

from collections import Counter
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

from kompass_history import fingerprint
from kompass_utils import haversine_km, normalize_text


BLOCKS = {"Staffel 1": ("West", "Südwest"), "Staffel 2": ("Nord", "Nordost", "Bayern")}
DIVISION_SIZE = 18
POOL_SIZE = 2 * DIVISION_SIZE
TITLES = {
    "fourth_tier_fixed": "Neue 4. Liga: feste Blöcke (2×18)",
    "fourth_tier_optimized": "Neue 4. Liga: geografisch optimiert (2×18)",
}
SETTINGS = {"runs": 32, "iterations": 6000, "seed": 61000,
            "nearby_km": 50.0}


def regionalliga_promotion_leagues(season, playoff_winner=None):
    year = int(season.split("/")[0])
    rotating = ("Bayern", "Nord", "Nordost")[(year - 2024) % 3]
    playoff_leagues = [league for league in ("Nord", "Nordost", "Bayern") if league != rotating]
    playoff_winner = playoff_winner or playoff_leagues[0]
    if playoff_winner not in playoff_leagues:
        raise ValueError(f"Playoff winner must be one of {playoff_leagues}, got {playoff_winner}")
    return ["West", "Südwest", rotating], playoff_leagues, playoff_winner


def qualify_teams(league_rows, relegated, relegated_origins, season, playoff_winner=None, excluded=()):
    expected = {league for leagues in BLOCKS.values() for league in leagues}
    if set(league_rows) != expected or len(set(relegated)) != 4:
        raise ValueError("Fourth tier requires five complete Regionalligen and four distinct relegated clubs")
    ordered = {league: sorted(rows, key=lambda row: int(row["rank"])) for league, rows in league_rows.items()}
    if any(not rows or int(rows[0]["rank"]) != 1 for rows in ordered.values()):
        raise ValueError("Missing Regionalliga leader for fourth-tier projection")
    year = int(season.split("/")[0])
    direct, playoff_leagues, playoff_winner = regionalliga_promotion_leagues(season, playoff_winner)
    promoted_leagues = [*direct, playoff_winner]
    promoted = {normalize_text(ordered[league][0]["team"]): league for league in promoted_leagues}
    if len(promoted) != 4:
        raise ValueError("Fourth-tier projection requires exactly four distinct promoted leaders")
    excluded = set(excluded)
    origins, fixed, selected, quotas = {}, {}, [], {}
    for division, leagues in BLOCKS.items():
        down = [team for team in relegated if relegated_origins.get(team) in leagues]
        slots = DIVISION_SIZE - len(down)
        rotation = year % len(leagues)
        priority = leagues[rotation:] + leagues[:rotation]
        quotas.update({league: slots // len(leagues) + (league in priority[:slots % len(leagues)])
                       for league in leagues})
        for league in leagues:
            candidates = [row for row in ordered[league]
                          if normalize_text(row["team"]) not in promoted
                          and normalize_text(row["team"]) not in excluded]
            if len(candidates) < quotas[league]:
                raise ValueError(f"Insufficient fourth-tier qualifiers in {league}")
            for row in candidates[:quotas[league]]:
                team = normalize_text(row["team"])
                selected.append({"team": team, "origin": league, "division": division,
                                 "rank": int(row["rank"]), "entry": "Regionalliga"})
        selected.extend({"team": team, "origin": relegated_origins[team], "division": division,
                         "rank": None, "entry": "3. Liga"} for team in down)
    for row in selected:
        if row["team"] in fixed:
            raise ValueError(f"Duplicate fourth-tier qualifier: {row['team']}")
        origins[row["team"]], fixed[row["team"]] = row["origin"], row["division"]
    if sorted(Counter(fixed.values()).values()) != [DIVISION_SIZE, DIVISION_SIZE] or set(relegated) - set(fixed):
        raise ValueError("Fourth-tier qualification did not produce two blocks of 18")
    return {"teams": sorted(fixed), "origins": origins, "fixed_assignments": fixed,
            "qualification": sorted(selected, key=lambda row: (row["division"], row["origin"], row["rank"] or 0, row["team"])),
            "quotas": quotas, "promoted_to_3liga": promoted, "relegated_from_3liga": sorted(relegated),
            "direct_promotion_leagues": direct,
            "playoff_leagues": playoff_leagues, "playoff_winner_assumption": playoff_winner,
            "quota_remainder_rule": "Annual rotation within each block, using source-season start year"}


def build_regionalliga_transition(league_rows, oberliga_rows, oberliga_regions, qualification, season, excluded=()):
    if not oberliga_rows or not oberliga_regions or set(oberliga_rows) != set(oberliga_regions):
        raise ValueError("Complete Oberliga standings and regional assignments are required for the transition")
    if set(oberliga_regions.values()) != set(league_rows) or any(not rows for rows in oberliga_rows.values()):
        raise ValueError("Every Oberliga must have standings and belong to one of the five Regionalligen")
    promoted = set(qualification["promoted_to_3liga"])
    qualified = set(qualification["teams"]) - set(qualification["relegated_from_3liga"])
    excluded = set(excluded)
    current_names = [normalize_text(row["team"]) for rows in league_rows.values() for row in rows]
    if len(set(current_names)) != len(current_names) or not (promoted | qualified) <= set(current_names):
        raise ValueError("Regionalliga transition contains duplicate clubs or unknown outgoing clubs")
    used = set(current_names) | set(qualification["teams"])
    leagues = {}
    year = int(season.split("/")[0])
    for name, source_rows in league_rows.items():
        ordered = sorted(source_rows, key=lambda row: int(row["rank"]))
        retained = [{"team": normalize_text(row["team"]), "source_rank": int(row["rank"]),
                     "source_competition": name, "entry": "Regionalliga"}
                    for row in ordered if normalize_text(row["team"]) not in promoted | qualified | excluded]
        slots = len(ordered) - len(retained)
        competitions = [competition for competition, region in oberliga_regions.items() if region == name]
        if not competitions:
            raise ValueError(f"No Oberliga feeders configured for {name}")
        rotation = year % len(competitions)
        priority = competitions[rotation:] + competitions[:rotation]
        quotas = {competition: slots // len(competitions) + (competition in priority[:slots % len(competitions)])
                  for competition in competitions}
        additions = []
        for competition in competitions:
            candidates = sorted(oberliga_rows[competition], key=lambda row: int(row["rank"]))
            picked = 0
            for row in candidates:
                if picked >= quotas[competition]:
                    break
                team = normalize_text(row["team"])
                if team in used or team in excluded:
                    continue
                used.add(team)
                additions.append({"team": team, "source_rank": int(row["rank"]),
                                  "source_competition": competition, "entry": "Oberliga"})
                picked += 1
            if picked != quotas[competition]:
                raise ValueError(f"Insufficient Oberliga qualifiers from {competition}: {picked}/{quotas[competition]}")
        outgoing = [normalize_text(row["team"]) for row in ordered if normalize_text(row["team"]) in qualified]
        third = [normalize_text(row["team"]) for row in ordered if normalize_text(row["team"]) in promoted]
        forced = [normalize_text(row["team"]) for row in ordered if normalize_text(row["team"]) in excluded - promoted]
        teams = retained + additions
        if len(teams) != len(ordered):
            raise ValueError(f"Regionalliga size changed during transition: {name}")
        leagues[name] = {"current_size": len(ordered), "target_size": len(ordered), "retained": len(retained),
                         "to_new_fourth_tier": outgoing, "to_3liga": third, "forced_relegated": forced,
                         "oberliga_additions": len(additions), "oberliga_quotas": quotas, "teams": teams}
    additions = sum(league["oberliga_additions"] for league in leagues.values())
    leaders = sum(row["entry"] == "Oberliga" and row["source_rank"] == 1
                  for league in leagues.values() for row in league["teams"])
    expected = len(promoted) + len(qualified) + sum(len(league["forced_relegated"]) for league in leagues.values())
    if additions != expected:
        raise ValueError("Oberliga refill does not balance the outgoing Regionalliga clubs")
    return {"policy": "retain_current_sizes_and_remaining_clubs_without_regular_relegation",
            "leagues": leagues, "current_teams": len(current_names),
            "retained": sum(league["retained"] for league in leagues.values()),
            "to_new_fourth_tier": len(qualified), "to_3liga": len(promoted),
            "oberliga_additions": additions, "oberliga_leaders": leaders,
            "additional_beyond_leaders": additions - leaders}


def pair_cost(labels, distances):
    return float(distances[labels[:, None] == labels[None, :]].sum() / 2)


def align_labels(labels, reference):
    return 1 - labels if np.count_nonzero(labels != reference) > len(labels) / 2 else labels.copy()


def geographic_split(clubs, distances, seeds, optimizer, settings):
    best = min(seeds, key=lambda labels: pair_cost(labels, distances)).copy()
    starts = [labels.copy() for labels in seeds]
    for angle in np.linspace(0, math.pi, 8, endpoint=False):
        values = np.array([club.lat * math.cos(angle) + club.lon * math.sin(angle) for club in clubs])
        labels = np.ones(POOL_SIZE, dtype=int)
        labels[np.argsort(values, kind="stable")[:DIVISION_SIZE]] = 0
        starts.append(labels)
    rng = np.random.default_rng(settings["seed"])
    while len(starts) < settings["runs"]:
        starts.append(rng.permutation(np.array([0] * DIVISION_SIZE + [1] * DIVISION_SIZE)))
    for index, labels in enumerate(starts):
        candidate = optimizer(labels=labels, dist_matrix=distances, k=2, iters=settings["iterations"],
                              seed=settings["seed"] + index, anneal_start_temp_km=60.0,
                              anneal_end_temp_km=1.0, move_2_prob=1.0, move_3_prob=0.0, move_4_prob=0.0)
        if sorted(Counter(candidate).values()) != [DIVISION_SIZE, DIVISION_SIZE]:
            raise ValueError("Geographic optimizer returned invalid fourth-tier sizes")
        if pair_cost(candidate, distances) < pair_cost(best, distances) - 1e-8:
            best = candidate.copy()
    return align_labels(best, seeds[0])


def allocation_metrics(clubs, labels, distances, fixed, previous, reserve_test, settings, align_previous=False):
    same = labels[:, None] == labels[None, :]
    upper = np.triu(np.ones(distances.shape, dtype=bool), 1)
    close = upper & (distances <= settings["nearby_km"])
    averages = (distances * same).sum(axis=1) / (DIVISION_SIZE - 1)
    common = [index for index, club in enumerate(clubs) if club.name in previous]
    switches = sum(previous[clubs[index].name] != f"Staffel {int(labels[index]) + 1}" for index in common)
    if align_previous:
        switches = min(switches, len(common) - switches)
    return {"avg_away_km": float(averages.mean()), "mean_season_km": float(averages.mean() * (DIVISION_SIZE - 1)),
            "longest_trip_km": float(distances[same & upper].max()),
            "highest_club_average_km": float(averages.max()),
            "changed_from_fixed": [club.name for index, club in enumerate(clubs) if labels[index] != fixed[index]],
            "nearby_pairs_total": int(close.sum()), "nearby_pairs_kept": int((close & same).sum()),
            "reserve_teams": sum(bool(reserve_test(club.name)) for club in clubs),
            "shared_with_previous": len(common), "switches_since_previous": switches if previous else None,
            "entered": sorted({club.name for club in clubs} - set(previous)) if previous else [],
            "left": sorted(set(previous) - {club.name for club in clubs})}


def build_fourth_tier_models(league_rows, relegated, relegated_origins, season, club_factory, optimizer,
                            reserve_test, excluded=(), output_dir=Path("outputs"),
                            history_dir=Path("data/fourth_tier_history"), settings=None, playoff_winner=None,
                            oberliga_rows=None, oberliga_regions=None):
    settings = dict(SETTINGS, **(settings or {}))
    if (settings["runs"] < 10 or settings["iterations"] < 1
            or not math.isfinite(settings["nearby_km"]) or settings["nearby_km"] < 0):
        raise ValueError("Invalid fourth-tier search settings")
    qualification = qualify_teams(league_rows, relegated, relegated_origins, season,
                                 playoff_winner or os.getenv("KOMPASS_FOURTH_TIER_PLAYOFF_WINNER"), excluded)
    regionalligen = build_regionalliga_transition(league_rows, oberliga_rows, oberliga_regions,
                                                qualification, season, excluded)
    clubs = sorted(club_factory(qualification["teams"]), key=lambda club: club.name)
    if [club.name for club in clubs] != qualification["teams"]:
        raise ValueError("Verified fourth-tier clubs do not match the qualified pool")
    distances = np.array([[haversine_km(a.lat, a.lon, b.lat, b.lon) for b in clubs] for a in clubs])
    fixed = np.array([0 if qualification["fixed_assignments"][club.name] == "Staffel 1" else 1 for club in clubs])
    year = int(season.split("/")[0])
    target = f"{year + 1}/{str(year + 2)[-2:]}"
    history_path = Path(history_dir) / f"{season.replace('/', '_')}_to_{target.replace('/', '_')}.json"
    history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else {"snapshots": []}
    if history.get("source_season", season) != season or history.get("target_season", target) != target:
        raise ValueError("Fourth-tier history belongs to another season")
    format_key = {"divisions": 2, "teams_per_division": DIVISION_SIZE}
    compatible = [snapshot for snapshot in history["snapshots"]
                  if snapshot.get("format") == format_key and set(snapshot["models"]) == set(TITLES)]
    previous = compatible[-1] if compatible else {}
    key = fingerprint({"version": 2, "format": format_key, "settings": settings, "fixed": qualification["fixed_assignments"],
                       "points": {club.name: [club.lat, club.lon] for club in clubs},
                       "playoff": qualification["playoff_winner_assumption"]})
    previous_models = previous.get("models", {})
    if previous.get("input_hash") == key:
        labels = {model: np.array([0 if previous_models[model][club.name] == "Staffel 1" else 1 for club in clubs])
                  for model in TITLES}
        comparison_models = compatible[-2]["models"] if len(compatible) > 1 else {}
        calculated_at = previous["calculated_at"]
    else:
        optimized = geographic_split(clubs, distances, [fixed], optimizer, settings)
        labels = dict(zip(TITLES, [fixed, optimized]))
        comparison_models = previous_models
        calculated_at = datetime.now(timezone.utc).isoformat()
    assignments = {model: {club.name: f"Staffel {int(values[index]) + 1}" for index, club in enumerate(clubs)}
                   for model, values in labels.items()}
    for model, values in labels.items():
        if set(assignments[model]) != set(qualification["teams"]) or sorted(Counter(values).values()) != [DIVISION_SIZE, DIVISION_SIZE]:
            raise ValueError(f"Invalid fourth-tier allocation: {model}")
    payload = {"schema_version": 1, "source_season": season, "target_season": target,
               "is_scenario": True, "generated_at": datetime.now(timezone.utc).isoformat(),
               "calculated_at": calculated_at, "input_hash": key, "settings": settings,
               "qualification": qualification, "format": format_key, "regionalligen": regionalligen, "models": {}}
    optimized_average = pair_cost(labels["fourth_tier_optimized"], distances) / (DIVISION_SIZE * (DIVISION_SIZE - 1))
    output_dir = Path(output_dir)
    (output_dir / "csv").mkdir(parents=True, exist_ok=True)
    (output_dir / "json").mkdir(parents=True, exist_ok=True)
    for model, values in labels.items():
        metrics = allocation_metrics(clubs, values, distances, fixed, comparison_models.get(model, {}), reserve_test, settings,
                                     align_previous=model == "fourth_tier_optimized")
        metrics["gap_to_optimized_km"] = metrics["avg_away_km"] - optimized_average
        csv_name = f"kompass_{model}.csv"
        pd.DataFrame([{"Liga": assignments[model][club.name], "Verein": club.name, "lat": club.lat, "lon": club.lon}
                      for club in clubs]).sort_values(["Liga", "Verein"]).to_csv(output_dir / "csv" / csv_name, index=False, encoding="utf-8")
        payload["models"][model] = {"title": TITLES[model], "csv": csv_name,
                                    "assignments": assignments[model], "metrics": metrics}
    pd.DataFrame(qualification["qualification"]).to_csv(output_dir / "csv/kompass_fourth_tier_qualification.csv", index=False, encoding="utf-8")
    pd.DataFrame([dict(row, regionalliga=name) for name, league in regionalligen["leagues"].items()
                  for row in league["teams"]]).to_csv(output_dir / "csv/kompass_fourth_tier_regionalligen.csv", index=False, encoding="utf-8")
    if previous.get("input_hash") != key:
        history.update({"schema_version": 1, "source_season": season, "target_season": target})
        history["snapshots"].append({"input_hash": key, "calculated_at": calculated_at,
                                     "format": format_key, "models": assignments})
        history_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = history_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(history_path)
    (output_dir / "json/kompass_fourth_tier.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Neue 4. Liga: zwei 2x18-Varianten und fünf Regionalligen; {regionalligen['oberliga_additions']} Oberliga-Zugänge.", flush=True)
    return payload
