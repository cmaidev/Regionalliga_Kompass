"""Run independent full searches on the prepared Sunday pools, with per-search checkpoints."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import redirect_stdout
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time

from kompass_history import fingerprint


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def cost_matrix(clubs, mode, routes):
    import numpy as np
    import kompass
    from kompass_roads import key

    if mode == "air":
        return kompass.compute_distance_matrix_km(clubs)
    index = {loc: i for i, loc in enumerate(routes["locations"])}
    ids = [index[key((c.lat, c.lon))] for c in clubs]
    field, unit = {"road": ("distances", 1000), "time": ("durations", 60)}[mode]
    values = np.asarray(routes[field], dtype=float)[np.ix_(ids, ids)]
    if not np.isfinite(values).all() or np.any(values < 0) or values.trace() != 0:
        raise ValueError(f"Invalid routes for {mode}")
    # Two opposite away fixtures use the same return trip. Optimize in km or minutes per leg.
    return (values + values.T) / (2 * unit)


def search(folder, day, teams, mode, routes_path):
    import kompass as k
    from kompass_weekly import historical_inputs

    started = time.monotonic()
    work = folder / day / mode
    work.mkdir(parents=True, exist_ok=True)
    target = work / "result.json"
    with historical_inputs({}, work):
        clubs = k.build_clubs(sorted(teams))
        matrix = cost_matrix(clubs, mode, read(routes_path) if mode != "air" else None)
        config = k.full_search_config()
        signature = fingerprint([day, mode, sorted(teams), matrix.tolist(), config,
                                 os.getenv("KOMPASS_CPSAT_WORKERS")])
        if target.is_file() and read(target).get("signature") == signature:
            return f"{day} {mode} resumed"
        print(f"START {day} {mode} pid={os.getpid()}", flush=True)
        with (work / "search.log").open("w", encoding="utf-8", buffering=1) as log, redirect_stdout(log):
            positions = k.clubs_to_array(clubs)
            seeds = k.build_kompass_initial_seeds(clubs, positions)
            ranked, runs, profile = k.optimize_ranked_kompass(clubs, positions, matrix, seeds)
        fields = ("rank", "run", "seed", "origin", "matrix_avg_away_km",
                  "matrix_intra_km", "centroid_avg_away_km")
        rows = [{**{f: row[f] for f in fields if f in row},
                 "labels_matrix": row["labels_matrix"].tolist()} for row in ranked]
        result = {"signature": signature, "day": day, "mode": mode, "teams": sorted(teams),
                  "requested_runs": runs, "unique_solutions": len(rows),
                  "initial_seeds": [[name, labels.tolist()] for name, labels in seeds],
                  "ranked": rows, "search_config": profile, "workers": int(os.environ["KOMPASS_CPSAT_WORKERS"]),
                  "calculated_at": datetime.now(timezone.utc).isoformat(),
                  "elapsed": round(time.monotonic() - started, 1)}
        write(target, result)
        return f"{day} {mode} {len(rows)} solutions in {result['elapsed']}s"


def select_alternative(matrix, base, regions, candidates):
    """Keep the best valid allocation, including the reference and the other searches' leaders."""
    import numpy as np
    from kompass import objective_intra_league_sum
    from kompass_rules import constrained_labels

    best = base
    score = objective_intra_league_sum(base, matrix)
    for labels in candidates:
        labels = np.asarray(labels, dtype=int)
        groups = {}
        for region, label in zip(regions, labels):
            groups.setdefault(region, set()).add(label)
        choices = [constrained_labels(labels, matrix, regions)]
        if all(len(used) <= 2 for used in groups.values()):
            choices.append(labels)
        for choice in choices:
            value = objective_intra_league_sum(choice, matrix)
            if value < score - 1e-8:
                best, score = choice, value
    return best


def travel_metrics(teams, allocation, matrices, outbound):
    import numpy as np

    labels = np.array([allocation[t] for t in teams])
    rivals = (labels[:, None] == labels[None, :]) & ~np.eye(len(teams), dtype=bool)
    if not (rivals.sum(axis=1) == 19).all():
        raise ValueError("Expected 19 away games per club")
    totals = {m: (matrix * rivals).sum(axis=1) * 2 for m, matrix in matrices.items()}
    return {
        "air_km": round(float(totals["air"].mean() / 19), 5),
        "road_km": round(float(totals["road"].mean() / 19), 5),
        "minutes": round(float(totals["time"].mean() / 19), 5),
        "long_trips": int(((outbound > 14400) & rivals).sum()),
        "club_travel": {t: [round(float(totals["road"][i]), 3), round(float(totals["time"][i] * 60))]
                        for i, t in enumerate(teams)},
    }


def compile_week(folder, week, routes, grounds):
    import numpy as np
    import kompass as k
    import kompass_rules as rules
    from kompass_history import compare_assignments
    from kompass_roads import key
    from kompass_weekly import weekly_search_inputs

    day = week["as_of"]
    teams = sorted(week["teams"])
    clubs = [k.Club(t, grounds[t]["lat"], grounds[t]["lon"]) for t in teams]
    profile = k.full_search_config()
    solution_key, _ = weekly_search_inputs(week, grounds, profile)
    lookup = {name: i for i, name in enumerate(routes["locations"])}
    ids = [lookup[key((c.lat, c.lon))] for c in clubs]
    outbound = np.asarray(routes["durations"])[np.ix_(ids, ids)]
    matrices, searches = {}, {}
    for mode in ("air", "road", "time"):
        result = read(folder / day / mode / "result.json")
        costs = cost_matrix(clubs, mode, routes)
        signature = fingerprint([day, mode, teams, costs.tolist(), profile, str(result["workers"])])
        if (result["signature"] != signature or result["teams"] != teams or result["mode"] != mode
                or result["requested_runs"] != profile["phase1_runs"] + len(result["initial_seeds"])):
            raise ValueError(f"{day} {mode}: search inputs changed")
        for candidate in result["ranked"]:
            labels = np.array(candidate["labels_matrix"])
            if len(labels) != 80 or np.bincount(labels).tolist() != [20]*4:
                raise ValueError(f"{day} {mode}: invalid group sizes")
            total = costs[labels[:, None] == labels[None, :]].sum() / 2
            if abs(total - candidate["matrix_intra_km"]) > 1e-5:
                raise ValueError(f"{day} {mode}: incorrect objective")
        matrices[mode] = costs
        searches[mode] = result

    air = searches["air"]
    top = max(1, k.TOP_SOLUTIONS_TO_EXPORT, *k.DISPLAY_MATRIX_RANKS)
    ranked = air["ranked"]
    first = ranked[0]
    primary = {field: air[field] for field in ("requested_runs", "unique_solutions", "calculated_at",
                                              "search_config", "initial_seeds")}
    primary["search_config"]["cpsat_workers"] = air["workers"]
    primary.update(solution_key=solution_key,
                   assignments=k.labels_to_named_leagues(clubs, np.asarray(first["labels_matrix"]), 4),
                   score_avg_away_km=round(first["matrix_avg_away_km"], 4),
                   ranked=ranked[:top] + (ranked[-1:] if len(ranked) > top else []))
    areas = rules.territories(k.SEASON, {t["name"]: t["rows"] for t in week["tables"]})
    seconds = rules.projected_seconds(week["tables"])
    current = rules.apply_weekly_rules(primary, teams, areas)
    base = current["assignments"]
    base_labels = np.array(current["ranked"][0]["labels_matrix"])
    regions = [areas[t] for t in teams]
    candidates = [r["labels_matrix"] for s in searches.values() for r in s["ranked"][:top]]
    travel = {"retrieved": routes["retrieved"], "server": routes["server"], "modes": {}}
    for mode, matrix in matrices.items():
        labels = base_labels if mode == "air" else select_alternative(matrix, base_labels, regions, candidates)
        allocation = base.copy()
        for change in compare_assignments(base, dict(zip(teams, labels)))["switched"]:
            allocation[change["team"]] = change["to_previous_league"]
        audit = rules.allocation_check(allocation, areas, seconds)
        if audit["split"]:
            raise ValueError(f"{day} {mode}: more than two groups in {audit['split']}")
        result = searches[mode]
        travel["modes"][mode] = {
            "assignments": allocation, "review": audit["review"],
            "requested_runs": result["requested_runs"], "unique_solutions": result["unique_solutions"],
            "calculated_at": result["calculated_at"],
            **travel_metrics(teams, allocation, matrices, outbound),
        }
    primary["travel"] = travel
    return primary


def install(folder, weeks, routes_path):
    import kompass
    from kompass_roads import CACHE
    from kompass_utils import load_verified_stadiums

    routes = read(routes_path)
    grounds = load_verified_stadiums(kompass.SEASON)
    work = Path("outputs/weekly_reconstruction") / kompass.SEASON_SLUG
    compiled = {}
    for week in weeks:
        day = week["as_of"]
        compiled[day] = compile_week(folder, week, routes, grounds)
        modes = compiled[day]["travel"]["modes"]
        print(day, "km/min", [(key, round(m["road_km"], 2), round(m["minutes"], 2))
                              for key, m in modes.items()], flush=True)
    # Check all inputs and all objectives before replacing any existing Sunday.
    if routes_path.resolve() != CACHE.resolve():
        write(CACHE, routes)
    for day, solution in compiled.items():
        target = work / day / "projection.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        write(target, solution)
    print(f"Installed {len(compiled)} Sundays. Run kompass.py and kompass_report.py.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--weeks", type=Path, required=True)
    parser.add_argument("--routes", type=Path, default=Path("data/kompass_roads.json"))
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--install", action="store_true", help="Validate and install a completed batch")
    args = parser.parse_args()
    weeks = read(args.weeks)["weeks"]
    if not weeks or any(len(set(w["teams"])) != 80 for w in weeks):
        raise ValueError("Expected 80 clubs on every Sunday")
    for var in ["OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"]:
        os.environ[var] = "1"
    if args.install:
        install(args.folder, weeks, args.routes)
        return
    os.environ["KOMPASS_CPSAT_WORKERS"] = str(max(1, (os.cpu_count() or 1) // args.jobs))
    args.folder.mkdir(parents=True, exist_ok=True)
    tasks = [(w["as_of"], w["teams"], mode) for w in reversed(weeks) for mode in ("air", "road", "time")]
    print(f"{len(tasks)} searches, {args.jobs} parallel jobs", flush=True)
    errors = []
    with ProcessPoolExecutor(max_workers=args.jobs) as executor:
        futures = {executor.submit(search, args.folder, day, teams, mode, args.routes): (day, mode)
                   for day, teams, mode in tasks}
        for n, future in enumerate(as_completed(futures), 1):
            try:
                print(f"DONE {n}/{len(futures)} {future.result()}", flush=True)
            except Exception as exc:
                errors.append(futures[future])
                print("FAILED", futures[future], repr(exc), exc.__cause__, flush=True)
    if errors:
        raise RuntimeError(f"Failed searches: {errors}")


if __name__ == "__main__":
    main()
