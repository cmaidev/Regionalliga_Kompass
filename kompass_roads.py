"""Cached, directional OSRM car routes for the current pool or all prepared Sundays."""
import argparse
import csv
from datetime import datetime, timezone
from itertools import combinations
import json
import math
import os
from pathlib import Path
import time

import requests

CACHE = Path("data/kompass_roads.json")
DEFAULT_SERVER = "https://routing.openstreetmap.de/routed-car"


def key(point):
    lat, lon = point
    return f"{lon:.6f},{lat:.6f}"


def fetch_matrix(points, server):
    locations = sorted(set(map(key, points)))
    result = requests.get(
        f"{server.rstrip('/')}/table/v1/driving/{';'.join(locations)}",
        params={"annotations": "distance,duration", "radiuses": ";".join(["1000"] * len(locations))},
        headers={"User-Agent": "Regionalliga-Kompass/1.0 (https://github.com/cmaidev/Regionalliga_Kompass)"},
        timeout=60,
    )
    result.raise_for_status()
    payload = result.json()
    if payload.get("code") != "Ok":
        raise ValueError(f"OSRM: {payload.get('message', payload.get('code'))}")
    cache = {"server": server, "retrieved": datetime.now(timezone.utc).isoformat(), "locations": locations}
    for metric in ("distances", "durations"):
        matrix = payload[metric]
        if len(matrix) != len(locations) or any(len(row) != len(locations) for row in matrix):
            raise ValueError(f"Unvollständige OSRM-Matrix: {metric}")
        if any(v is None or not math.isfinite(v) or v < 0 for row in matrix for v in row):
            raise ValueError(f"Fehlende oder ungültige Strecke: {metric}")
        cache[metric] = matrix
    return cache


def fetch_all_routes(points, server):
    """Cover every ordered pair without exceeding the server's 100-location limit."""
    points = sorted(set(map(tuple, points)))
    if len(points) <= 100:
        return fetch_matrix(points, server)
    count = math.ceil(len(points) / 50)
    blocks = [points[i::count] for i in range(count)]
    locations = sorted(set(map(key, points)))
    index = {loc: i for i, loc in enumerate(locations)}
    fields = ("distances", "durations")
    cache = {name: [[None] * len(locations) for _ in locations] for name in fields}
    cache.update(locations=locations, server=server)
    for i, (a, b) in enumerate(combinations(blocks, 2)):
        if i:
            time.sleep(2)
        part = fetch_matrix(a + b, server)
        ids = [index[loc] for loc in part["locations"]]
        for field in fields:
            for u, row in zip(ids, part[field]):
                for v, value in zip(ids, row):
                    old = cache[field][u][v]
                    if old is not None and not math.isclose(value, old, abs_tol=0.01):
                        raise ValueError(f"Widersprüchliche OSRM-Werte für {field}, {u} → {v}")
                    cache[field][u][v] = value
        cache["retrieved"] = part["retrieved"]
    if any(v is None for name in fields for row in cache[name] for v in row):
        raise ValueError("Unvollständige OSRM-Matrix")
    return cache


def road_trips(assignments, grounds, path=CACHE):
    if not path.is_file():
        return {}
    cache = json.loads(path.read_text(encoding="utf-8"))
    index = {loc: i for i, loc in enumerate(cache["locations"])}
    ids = {team: index.get(key(grounds[team])) for team in assignments}
    if None in ids.values():
        return {}
    trips = {}
    for team, i in ids.items():
        trips[team] = {}
        for opponent, j in ids.items():
            if team == opponent or assignments[opponent] != assignments[team]:
                continue
            km = (cache["distances"][i][j] + cache["distances"][j][i]) / 1000
            outbound = cache["durations"][i][j]
            trips[team][opponent] = [round(km, 3), round(outbound + cache["durations"][j][i]), outbound > 14400]
    return {"retrieved": cache["retrieved"][:10], "trips": trips}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weeks", type=Path, help="prepared_weeks.json for all Sunday pools")
    args = parser.parse_args()
    if args.weeks:
        import kompass
        from kompass_utils import load_verified_stadiums
        weeks = json.loads(args.weeks.read_text(encoding="utf-8"))["weeks"]
        if not weeks or any(len(set(w["teams"])) != 80 for w in weeks):
            raise ValueError("Erwartet werden 80 Vereine pro Sonntag.")
        grounds = load_verified_stadiums(kompass.SEASON)
        points = [(grounds[t]["lat"], grounds[t]["lon"]) for w in weeks for t in w["teams"]]
    else:
        with Path("outputs/csv/kompass_regionalliga_4x20_matrix.csv").open(encoding="utf-8-sig") as file:
            points = [(float(row["lat"]), float(row["lon"])) for row in csv.DictReader(file)]
        if len(points) != 80:
            raise ValueError("Erwartet werden 80 Vereinsstandorte.")
    matrix = fetch_all_routes(points, os.getenv("KOMPASS_OSRM_URL", DEFAULT_SERVER))
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(matrix, indent=None) + "\n", encoding="utf-8")
    tmp.replace(CACHE)
    print(f"{len(matrix['locations'])} Stadionstandorte · {CACHE}")
