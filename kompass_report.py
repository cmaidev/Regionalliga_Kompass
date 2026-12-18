from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from statistics import mean, median
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

import pandas as pd
import requests
from lxml import html

from kompass_utils import ensure_parent_dir, haversine_km, load_verified_stadiums, normalize_text
from kompass_classic_regionalliga import MODEL_ID as CLASSIC_MODEL_ID
from kompass_history import build_history_report, export_history_report
from kompass_third_tier import BFV_PROPOSAL_URL, MODEL_ID as THIRD_TIER_MODEL_ID, compare_travel
from kompass_weekly import export_weekly_metrics, load_weekly_projections
from kompass_rules import dashboard_data

try:
    import folium
    from folium.utilities import JsCode
except Exception as exc:  # pragma: no cover
    raise RuntimeError(
        "folium is required for map output. Install with: pip install folium"
    ) from exc


OUTPUT_DIR = Path("outputs")
OUTPUT_CSV_DIR = OUTPUT_DIR / "csv"
OUTPUT_HTML_DIR = OUTPUT_DIR / "html"
OUTPUT_JSON_DIR = OUTPUT_DIR / "json"
PAGES_DOCS_DIR = Path("docs")
INPUT_CSV = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20.csv")
INPUT_CSV_INITIAL = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_initial.csv")
INPUT_CSV_INITIAL_AUTO = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_initial_auto.csv")
INPUT_CSV_INITIAL_MANUAL = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_initial_manual.csv")
INPUT_CSV_RANK2 = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_matrix_rank2.csv")
INPUT_CSV_RANK3 = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_matrix_rank3.csv")
INPUT_CSV_RANK5 = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_matrix_rank5.csv")
INPUT_CSV_RANK10 = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_matrix_rank10.csv")
INPUT_CSV_WORST = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_matrix_worst.csv")
INPUT_CSV_WISH_BEST = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_wish_best.csv")
INPUT_CSV_WISH_WORST = str(OUTPUT_CSV_DIR / "kompass_regionalliga_4x20_wish_worst.csv")
INPUT_CSV_CURRENT_REGIONALLIGA = str(OUTPUT_CSV_DIR / "kompass_current_regionalliga_after_transitions.csv")
MAP_HTML = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map.html")
MAP_HTML_INITIAL = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_initial.html")
MAP_HTML_INITIAL_AUTO = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_initial_auto.html")
MAP_HTML_INITIAL_MANUAL = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_initial_manual.html")
MAP_HTML_RANK2 = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_rank2.html")
MAP_HTML_RANK3 = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_rank3.html")
MAP_HTML_RANK5 = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_rank5.html")
MAP_HTML_RANK10 = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_rank10.html")
MAP_HTML_WORST = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_worst.html")
MAP_HTML_WISH_BEST = str(OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_wish_best.html")
MAP_HTML_CURRENT_REGIONALLIGA = str(OUTPUT_HTML_DIR / "kompass_current_regionalliga_after_transitions_map.html")
MAP_COMPARE_HTML_WISH = str(OUTPUT_HTML_DIR / "kompass_regionalliga_compare_wish.html")
MAP_COMPARE_HTML_RANK2 = str(OUTPUT_HTML_DIR / "kompass_regionalliga_compare_rank2.html")
MAP_COMPARE_HTML_INITIAL = str(OUTPUT_HTML_DIR / "kompass_regionalliga_compare_initial.html")
MAP_COMPARE_HTML_INITIAL_AUTO_MANUAL = str(OUTPUT_HTML_DIR / "kompass_regionalliga_compare_initial_auto_manual.html")
MAP_COMPARE_HTML_RANK3 = str(OUTPUT_HTML_DIR / "kompass_regionalliga_compare_rank3.html")
MAP_COMPARE_HTML_RANK5 = str(OUTPUT_HTML_DIR / "kompass_regionalliga_compare_rank5.html")
MAP_COMPARE_HTML_RANK10 = str(OUTPUT_HTML_DIR / "kompass_regionalliga_compare_rank10.html")
MAP_COMPARE_HTML_WORST = str(OUTPUT_HTML_DIR / "kompass_regionalliga_compare_worst.html")
INDEX_HTML = str(OUTPUT_HTML_DIR / "index.html")
CLUB_METRICS_CSV = str(OUTPUT_CSV_DIR / "kompass_away_metrics_per_club.csv")
LEAGUE_METRICS_CSV = str(OUTPUT_CSV_DIR / "kompass_away_metrics_per_league.csv")
LONGEST_TRIPS_CSV = str(OUTPUT_CSV_DIR / "kompass_longest_trips.csv")
MAP_COORDS_CSV = str(OUTPUT_CSV_DIR / "kompass_map_coordinates.csv")
STADIUM_MISSING_CSV = str(OUTPUT_CSV_DIR / "kompass_stadium_missing.csv")
STADIUM_SNAPSHOT_JSON = str(OUTPUT_JSON_DIR / "stadium_coords_snapshot.json")
SOLUTIONS_RANKED_JSON = str(OUTPUT_JSON_DIR / "kompass_solutions_ranked.json")
TRANSITIONS_JSON = "season_transitions.json"
CACHE_FILE = "club_coords_cache.json"
STADIUM_CACHE_FILE = "stadium_coords_cache.json"
STADIUM_OVERRIDES_FILE = "stadium_overrides.json"
USE_STADIUM_COORDS_FOR_MAP = True
USE_EUROPLAN_STADIUM_SOURCE = False
DISPLAY_MATRIX_RANKS = [1]
TEAMS_PER_LEAGUE = 20
MAP_MODELS = [
    {"id": "kompass", "title": "Kompassmodell", "structure": "4 Regionalligen · 4 × 20",
     "description": "Vier Staffeln mit je 20 Vereinen. Alle vier Meister steigen direkt auf."},
    {"id": "fourth_tier", "title": "Neue 4. Liga", "structure": "2 × 18 + fünf Regionalligen",
     "description": "Zwei Staffeln auf der vierten Ebene. Darunter liegen fünf Regionalligen auf der fünften Ebene; beide 2×18-Varianten teilen diesen Unterbau."},
    {"id": "third_tier", "title": "3. Liga", "switch_title": "22/5", "structure": "3. Liga · 20 oder 22 Teams",
     "description": "Der BFV schlägt vor, die 3. Liga von 20 auf 22 Teams zu erweitern. In der Übergangssaison steigen drei "
                    "Drittligisten ab und alle fünf Regionalliga-Meister auf. Danach sind fünf Absteiger pro Saison vorgesehen."},
    {"id": "current", "title": "Bestehende Struktur", "structure": "Fünf Regionalligen als Referenz",
     "description": "Fünf klassische Regionalligen mit den für die Folgesaison projizierten Auf- und Abstiegen."},
]

EUROPLAN_LEAGUE_IDS = {
    "Regionalliga Nord": 2900,
    "Regionalliga Nordost": 654,
    "Regionalliga West": 23,
    "Regionalliga Bayern": 640,
    "Regionalliga Suedwest": 24,
}
EUROPLAN_BASE = "https://www.europlan-online.de/"

TARGET_LEAGUE_COLORS = {
    "Nord": "#2563eb",
    "West": "#dc2626",
    "Ost": "#16a34a",
    "Sued": "#f59e0b",
    "Süd": "#f59e0b",
    "Südwest": "#f59e0b",
}

RL_ORIGIN_COLORS = {
    "Nord": "#2563eb",
    "Nordost": "#0f766e",
    "West": "#dc2626",
    "Bayern": "#8b5e34",
    "Südwest": "#f59e0b",
}


def html_asset_name(path: str) -> str:
    return Path(path).name


def sync_pages_docs(source_dir: Path, docs_dir: Path) -> int:
    docs_dir.mkdir(parents=True, exist_ok=True)
    source_files = sorted(source_dir.glob("*.html"))
    source_names = {p.name for p in source_files}

    for docs_html in docs_dir.glob("*.html"):
        if docs_html.name not in source_names:
            docs_html.unlink()

    for src in source_files:
        shutil.copy2(src, docs_dir / src.name)

    (docs_dir / ".nojekyll").write_text("", encoding="utf-8")
    return len(source_files)



def load_transitions(path: str, model_name: Optional[str] = None) -> Dict:
    p = Path(path)
    if not p.exists():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    if model_name:
        models = raw.get("models", {})
        if isinstance(models, dict) and isinstance(models.get(model_name), dict):
            raw = models[model_name]
        else:
            raw = {}
    out: Dict = {}
    if isinstance(raw.get("origins"), dict):
        out["origins"] = {normalize_text(team): normalize_text(origin) for team, origin in raw["origins"].items()}
    for key in ("source_season", "target_season", "is_projection", "source_priority", "forced_regionalliga_relegations",
                "leagues", "playoff_winner_assumption", "generated_at", "reform_qualification", "weekly_snapshot", "allocation_check"):
        if key in raw:
            out[key] = raw[key]
    for k in (
        "promoted_to_3liga",
        "relegated_from_regionalliga",
        "relegated_from_3liga",
        "promoted_from_oberliga",
    ):
        out[k] = [normalize_text(x) for x in raw.get(k, [])]
    pmap = raw.get("promoted_to_3liga_league", {})
    if isinstance(pmap, dict):
        out["promoted_to_3liga_league"] = {
            normalize_text(k): normalize_text(v) for k, v in pmap.items()
        }
    third_map = raw.get("relegated_from_3liga_league", {})
    if isinstance(third_map, dict):
        out["relegated_from_3liga_league"] = {
            normalize_text(k): normalize_text(v) for k, v in third_map.items()
        }
    rl_down_map = raw.get("relegated_from_regionalliga_league", {})
    if isinstance(rl_down_map, dict):
        out["relegated_from_regionalliga_league"] = {
            normalize_text(k): normalize_text(v) for k, v in rl_down_map.items()
        }
    rule_text = raw.get("reform_rule")
    if isinstance(rule_text, str) and rule_text.strip():
        out["reform_rule"] = normalize_text(rule_text)
    return out


def resolve_map_color_mode(
    variant: str,
    transitions: Dict,
) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str], str, List[Tuple[str, str]]]:
    if variant.startswith("fourth_tier_"):
        return {}, transitions.get("origins", {}), {"Staffel 1": "#dc2626", "Staffel 2": "#2563eb"}, "Bezugsregion", [
            ("Staffel 1", "Staffel 1"), ("Staffel 2", "Staffel 2"),
        ]
    if variant in {"current_regionalliga", "future_regionalliga"}:
        legend_items = [
            ("Nord", "Nord"),
            ("Nordost", "Nordost"),
            ("West", "West"),
            ("Bayern", "Bayern"),
            ("Südwest", "Südwest"),
        ]
        return {}, {}, RL_ORIGIN_COLORS, "Liga", legend_items
    legend_items = [
        ("Nord", "Nord"),
        ("West", "West"),
        ("Ost", "Ost"),
        ("Südwest", "Süd / Südwest"),
    ]
    return {}, {}, TARGET_LEAGUE_COLORS, "Liga", legend_items


def build_legend_html(
    legend_items: List[Tuple[str, str]],
    league_colors: Dict[str, str],
    legend_title: str = "Liga",
    oberliga_only: bool = False,
) -> str:
    league_lines = []
    for key, label in legend_items:
        color = league_colors.get(key)
        if not color:
            continue
        league_lines.append(f'<span style="color:{color};">●</span> {label}<br>')
    league_markup = "".join(league_lines)
    marker_markup = '<span style="color:#2f2f2f;">⬟</span> Zugang aus Oberliga (nur Form)' if oberliga_only else """
      <span style="color:gray;">◯</span> Absteiger RL<br>
      <span style="color:#ffd700;">▲</span> Aufsteiger in 3. Liga<br>
      <span style="color:#2f2f2f;">□</span> Absteiger aus 3. Liga (nur Form)<br>
      <span style="color:#2f2f2f;">⬟</span> Aufsteiger aus Oberliga (nur Form)<br>
      <span style="color:#111;">◯</span> Unterschied STD/MATRIX
    """
    return f"""
      <b>Farben: {legend_title}</b><br>
      {league_markup}
      <hr style="border:0;border-top:1px solid #d9e1eb;margin:8px 0;">
      {marker_markup}
    """


def load_cache_coords(path: str) -> Dict[str, Tuple[float, float]]:
    p = Path(path)
    if not p.exists():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    out: Dict[str, Tuple[float, float]] = {}
    for k, v in raw.items():
        if isinstance(v, list) and len(v) == 2:
            out[normalize_text(k)] = (float(v[0]), float(v[1]))
    return out


def load_stadium_cache(path: str) -> Dict[str, Dict]:
    p = Path(path)
    if not p.exists():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    out: Dict[str, Dict] = {}
    for k, v in raw.items():
        if isinstance(v, dict) and "lat" in v and "lon" in v:
            out[normalize_text(k)] = {
                "lat": float(v["lat"]),
                "lon": float(v["lon"]),
                "stadium": normalize_text(v.get("stadium", "")),
                "address": normalize_text(v.get("address", "")),
                "source": normalize_text(v.get("source", "")),
                "source_url": normalize_text(v.get("source_url", "")),
                "updated_at": normalize_text(v.get("updated_at", "")),
            }
    return out


def save_stadium_cache(path: str, cache: Dict[str, Dict]) -> None:
    payload: Dict[str, Dict] = {}
    for k, v in cache.items():
        payload[k] = {
            "lat": float(v["lat"]),
            "lon": float(v["lon"]),
            "stadium": v.get("stadium", ""),
            "address": v.get("address", ""),
            "source": v.get("source", ""),
            "source_url": v.get("source_url", ""),
            "updated_at": v.get("updated_at", ""),
        }
    ensure_parent_dir(path)
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_stadium_overrides(path: str) -> Dict[str, Dict]:
    from kompass import SEASON
    return load_verified_stadiums(SEASON, path)


def _extract_q_coords(href: str) -> Optional[Tuple[float, float]]:
    m = re.search(r"[?&]q=\(?\s*([0-9.+-]+)\s*,\s*([0-9.+-]+)\s*\)?", href)
    if not m:
        return None
    try:
        return float(m.group(1)), float(m.group(2))
    except Exception:
        return None


def _extract_address_from_stadium_html(raw_html: str) -> str:
    m = re.search(
        r"Anschrift\s*</h3>\s*([^<]+?)\s*<br\s*/?>\s*([^<]+?)\s*<br\s*/?>\s*([^<]+?)\s*<br",
        raw_html,
        flags=re.IGNORECASE,
    )
    if m:
        parts = [normalize_text(x) for x in m.groups() if normalize_text(x)]
        return ", ".join(parts[:3]).strip(", ")
    return ""


def fetch_europlan_stadium_index(session: requests.Session) -> Dict[str, Dict]:
    out: Dict[str, Dict] = {}
    for _, league_id in EUROPLAN_LEAGUE_IDS.items():
        url = f"{EUROPLAN_BASE}index.php?s=liga&id={league_id}"
        r = session.get(url, timeout=25)
        r.raise_for_status()
        doc = html.fromstring(r.text)
        rows = doc.xpath("//tr[.//a[contains(@href,'stadion-')]]")
        for row in rows:
            team = normalize_text(" ".join(row.xpath("./td[2]//span[1]//text()")))
            if not team:
                continue
            stadium = normalize_text(" ".join(row.xpath(".//a[contains(@href,'stadion-')][1]//text()")))
            rel_links = row.xpath(".//a[contains(@href,'stadion-')][1]/@href")
            if not rel_links:
                continue
            stadium_url = urljoin(EUROPLAN_BASE, rel_links[0])
            try:
                sr = session.get(stadium_url, timeout=25)
                sr.raise_for_status()
            except Exception:
                continue
            sdoc = html.fromstring(sr.text)
            map_links = sdoc.xpath(
                "//a[contains(@href,'maps.google') or contains(@href,'google.de/maps')]/@href"
            )
            coords = _extract_q_coords(map_links[0]) if map_links else None
            if not coords:
                continue
            out[team] = {
                "lat": coords[0],
                "lon": coords[1],
                "stadium": stadium,
                "address": _extract_address_from_stadium_html(sr.text),
                "source": "europlan",
                "source_url": stadium_url,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
    return out


def _wikidata_get_entity(session: requests.Session, qid: str) -> Dict:
    params = {
        "action": "wbgetentities",
        "format": "json",
        "ids": qid,
        "props": "claims|labels",
    }
    r = session.get("https://www.wikidata.org/w/api.php", params=params, timeout=25)
    r.raise_for_status()
    return r.json().get("entities", {}).get(qid, {})


def _wikidata_entity_label(entity: Dict) -> str:
    labels = entity.get("labels", {})
    for lang in ("de", "en"):
        val = labels.get(lang, {}).get("value")
        if val:
            return normalize_text(val)
    return ""


def _wiki_get_page_wikitext(session: requests.Session, title: str) -> Optional[str]:
    params = {
        "action": "query",
        "format": "json",
        "prop": "revisions",
        "titles": title,
        "redirects": "1",
        "rvprop": "content",
        "rvslots": "main",
    }
    r = session.get("https://de.wikipedia.org/w/api.php", params=params, timeout=25)
    r.raise_for_status()
    pages = r.json().get("query", {}).get("pages", {})
    if not pages:
        return None
    page = next(iter(pages.values()))
    revs = page.get("revisions", [])
    if not revs:
        return None
    return revs[0].get("slots", {}).get("main", {}).get("*")


def _extract_wikilink_target(value: str) -> Optional[str]:
    m = re.search(r"\[\[([^\]|#]+)", value)
    if m:
        return normalize_text(m.group(1))
    return None


def _extract_stadium_name_from_wikitext(wikitext: str) -> Optional[str]:
    keys = [
        "stadion",
        "spielstätte",
        "spielstaette",
        "heimspielstätte",
        "heimspielstaette",
        "ground",
    ]
    for key in keys:
        m = re.search(rf"^\|\s*{key}\s*=\s*(.+)$", wikitext, flags=re.IGNORECASE | re.MULTILINE)
        if not m:
            continue
        raw = m.group(1).strip()
        raw = re.split(r"<ref|<!--|<br\s*/?>", raw, maxsplit=1, flags=re.IGNORECASE)[0].strip()
        linked = _extract_wikilink_target(raw)
        if linked:
            return linked
        clean = re.sub(r"\{\{[^{}]*\}\}", "", raw).strip()
        clean = re.sub(r"\[[^\]]+\]", "", clean).strip()
        clean = re.sub(r"\s+", " ", clean).strip()
        if clean:
            return normalize_text(clean)
    return None


def resolve_stadium_from_wikipedia_infobox(session: requests.Session, team: str) -> Optional[Dict]:
    try:
        import kompass
    except Exception:
        return None

    try:
        club_title, _ = kompass.resolve_wikipedia_title(session, team)
        wikitext = _wiki_get_page_wikitext(session, club_title)
    except Exception:
        return None
    if not wikitext:
        return None

    stadium_hint = _extract_stadium_name_from_wikitext(wikitext)
    if not stadium_hint:
        return None

    try:
        stadium_title, _ = kompass.resolve_wikipedia_title(session, stadium_hint)
        coords, stage = kompass.wiki_get_coords_with_stage(session, stadium_title)
    except Exception:
        return None
    if not coords:
        return None

    return {
        "lat": float(coords[0]),
        "lon": float(coords[1]),
        "stadium": normalize_text(stadium_title),
        "address": "",
        "source": f"wikipedia.infobox.{club_title}->{stadium_title}.{stage}",
        "source_url": f"https://de.wikipedia.org/wiki/{stadium_title.replace(' ', '_')}",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def _wiki_get_page_links(session: requests.Session, title: str) -> List[str]:
    params = {
        "action": "parse",
        "format": "json",
        "page": title,
        "prop": "links",
        "redirects": "1",
    }
    r = session.get("https://de.wikipedia.org/w/api.php", params=params, timeout=25)
    r.raise_for_status()
    links = r.json().get("parse", {}).get("links", [])
    out: List[str] = []
    for lk in links:
        name = normalize_text(lk.get("*", ""))
        if name:
            out.append(name)
    return out


def resolve_stadium_from_wikipedia_links(session: requests.Session, team: str) -> Optional[Dict]:
    try:
        import kompass
    except Exception:
        return None

    try:
        club_title, _ = kompass.resolve_wikipedia_title(session, team)
        links = _wiki_get_page_links(session, club_title)
    except Exception:
        return None

    patterns = (r"\bstadion\b", r"\barena\b", r"\bsportpark\b", r"\bkampfbahn\b")
    candidates = [
        l for l in links if any(re.search(p, l, flags=re.IGNORECASE) for p in patterns)
    ]
    for cand in candidates[:20]:
        try:
            stadium_title, _ = kompass.resolve_wikipedia_title(session, cand)
            coords, stage = kompass.wiki_get_coords_with_stage(session, stadium_title)
        except Exception:
            continue
        if not coords:
            continue
        return {
            "lat": float(coords[0]),
            "lon": float(coords[1]),
            "stadium": normalize_text(stadium_title),
            "address": "",
            "source": f"wikipedia.links.{club_title}->{stadium_title}.{stage}",
            "source_url": f"https://de.wikipedia.org/wiki/{stadium_title.replace(' ', '_')}",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    return None


def resolve_stadium_from_wikidata(session: requests.Session, team: str) -> Optional[Dict]:
    try:
        import kompass
    except Exception:
        return None

    try:
        title, _ = kompass.resolve_wikipedia_title(session, team)
        qid = kompass._wiki_get_wikidata_qid(session, title)
    except Exception:
        return None
    if not qid:
        return None

    try:
        club_entity = _wikidata_get_entity(session, qid)
    except Exception:
        return None
    claims = club_entity.get("claims", {})
    venue_qids = kompass._extract_entity_ids(claims, "P115")
    for venue_qid in venue_qids:
        try:
            venue_entity = _wikidata_get_entity(session, venue_qid)
        except Exception:
            continue
        v_claims = venue_entity.get("claims", {})
        coords = kompass._extract_p625_from_claims(v_claims)
        if not coords:
            continue
        if not kompass.is_plausible_germany_coord(coords[0], coords[1]):
            continue
        return {
            "lat": float(coords[0]),
            "lon": float(coords[1]),
            "stadium": _wikidata_entity_label(venue_entity),
            "address": "",
            "source": f"wikidata.P115.{qid}->{venue_qid}.P625",
            "source_url": f"https://www.wikidata.org/wiki/{venue_qid}",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    return None


def resolve_map_coordinates(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, int]]:
    grounds = load_stadium_overrides(STADIUM_OVERRIDES_FILE)
    rows = []
    for _, row in df.iterrows():
        team = normalize_text(row["Verein"])
        ground = grounds.get(team)
        if ground is None:
            raise RuntimeError(f"Missing verified home ground: {team}")
        if haversine_km(float(row["lat"]), float(row["lon"]), ground["lat"], ground["lon"]) > 0.001:
            raise RuntimeError(f"Stale CSV coordinates for {team}; run kompass.py before kompass_report.py.")
        rows.append(dict(row, lat=ground["lat"], lon=ground["lon"],
                         stadium=ground["stadium"], stadium_address=ground.get("address", ""),
                         coord_source=ground["source"], stadium_source_url=ground["source_url"],
                         stadium_venue_source_url=ground["venue_source_url"],
                         stadium_verified_at=ground["verified_at"],
                         coordinate_precision=ground.get("coordinate_precision", "")))
    return pd.DataFrame(rows), {"total": len(rows), "stadium": len(rows), "fallback_club": 0}


def resolve_overlay_coords(df: pd.DataFrame, teams: List[str]) -> Tuple[Dict[str, Tuple[float, float]], List[str]]:
    grounds = load_stadium_overrides(STADIUM_OVERRIDES_FILE)
    coords = {}
    missing = []
    for team in teams:
        name = normalize_text(team)
        ground = grounds.get(name)
        if ground is None:
            missing.append(name)
        else:
            coords[name] = (ground["lat"], ground["lon"])
    return coords, missing


def map_context(variant: str) -> Dict[str, str]:
    labels = {"rank1": "Matrix · kürzeste Wege", "matrix": "Matrix · kürzeste Wege",
              "wish_best": "Wunschlisten-Optimierung",
              "worst": "Maximale Distanz", "matrix_worst": "Maximale Distanz",
              "initial": "Startverteilung", "initial_auto": "Automatische Startverteilung",
              "initial_manual": "Manuelle Startverteilung",
              "fourth_tier_fixed": "Feste Blöcke · 2 × 18", "fourth_tier_optimized": "Geografisch optimiert · 2 × 18",
              "future_regionalliga": "Fünf Regionalligen · Unterbau", "current_regionalliga": "Nach Auf- und Abstieg",
              "third_tier_20": "20 Teams · geltender Modus", "third_tier_22": "22 Teams · BFV-Übergang"}
    model_id = ("fourth_tier" if variant.startswith("fourth_tier_") or variant == "future_regionalliga" else
                "third_tier" if variant.startswith("third_tier_") else
                "current" if variant == "current_regionalliga" else "kompass")
    model = next(model for model in MAP_MODELS if model["id"] == model_id)
    label = labels.get(variant, f'Matrix · Rang {variant.removeprefix("matrix_").removeprefix("rank")}')
    level = "3. Ebene" if model_id == "third_tier" else "5. Ebene" if variant == "future_regionalliga" else "4. Ebene"
    return {"model_id": model_id, "model_title": model["title"], "map_label": label, "level": level}


def add_basemap(map_view):
    folium.TileLayer(
        tiles="https://{s}.tile.openstreetmap.de/{z}/{x}/{y}.png",
        attr='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        name="OpenStreetMap DE",
    ).add_to(map_view)


def add_map_layout(map_view, title: str, legend: str, note: str = "") -> None:
    root = map_view.get_root()
    root.header.add_child(folium.Element(f'<title>{escape(title)}</title>'))
    root.html.add_child(folium.Element("""
    <style>
      .kompass-map-heading, .map-legend {
        position: fixed; z-index: 1001; background: #fffffff5; color: #182e30;
        border: 1px solid #d9e1eb; border-radius: 8px; font: 13px/1.4 sans-serif;
        box-shadow: 0 2px 10px #0f172a14;
      }
      .kompass-map-heading {
        top: 12px; left: 50%; transform: translateX(-50%); width: max-content;
        max-width: 60%; padding: 8px 12px; text-align: center; pointer-events: none;
      }
      .map-legend { bottom: 24px; left: 16px; max-width: min(270px, 92vw); }
      .map-legend summary { display: list-item; padding: 8px 12px; color: #146454; font-weight: bold; cursor: pointer; }
      .map-legend div { padding: 0 12px 10px; max-height: 60vh; overflow-y: auto; }
      @media (max-width: 760px), (max-height: 420px) {
        .kompass-map-heading { top: 8px; max-width: calc(100% - 116px); padding: 5px 7px; font: 12px/1.25 sans-serif; }
        .map-legend { left: 8px; bottom: 26px; }
        .map-legend summary { padding: 12px 14px; }
        .leaflet-popup-content { max-width: calc(100vw - 70px); max-height: 46vh; overflow: auto; }
        .leaflet-control-attribution { font-size: 10px; }
      }
    </style>
    """ + f"""
    <div class="kompass-map-heading"><strong>{escape(title)}</strong>{'<br>' + escape(note) if note else ''}</div>
    <details class="map-legend" aria-label="Kartenlegende">
      <summary>Legende</summary><div>{legend}</div>
    </details>
    <script>
      document.addEventListener("DOMContentLoaded", () => {{
        const map = {map_view.get_name()};
        const heading = document.querySelector(".kompass-map-heading");
        const legend = document.querySelector(".map-legend");
        const compact = matchMedia("(max-width: 760px), (max-height: 420px)");
        const setLegend = () => {{ legend.open = !compact.matches; }};
        setLegend();
        compact.addEventListener("change", setLegend);
        const fit = () => {{
          if (!map.getContainer().clientWidth || !map.getContainer().clientHeight) return;
          map.fitBounds({json.dumps(map_view.get_bounds())}, {{
            paddingTopLeft: [22, heading.getBoundingClientRect().bottom + 18],
            paddingBottomRight: [22, compact.matches ? 86 : 32],
            maxZoom: 12, animate: false
          }});
        }};
        map.on("resize", fit);
        fit();
      }});
    </script>
    """))


def shared_stadium_marker(point: Tuple[float, float], clubs: List[Tuple[str, str, str]]) -> folium.Marker:
    colors, tooltips, popups = zip(*clubs)
    count = len(colors)
    background = colors[0]
    if len(set(colors)) > 1:
        stops = ", ".join(f"{color} {i / count}turn {(i + 1) / count}turn" for i, color in enumerate(colors))
        background = f"conic-gradient({stops})"
    icon = folium.DivIcon(
        class_name="shared-stadium", icon_size=(20, 20), icon_anchor=(10, 10),
        html=f'<div style="background:{background};border-radius:50%;padding:3px;'
             'box-shadow:0 0 0 1px white,0 1px 4px #0005">'
             '<div style="background:white;color:#172435;border-radius:50%;'
             f'font:bold 12px/14px sans-serif;text-align:center">{count}</div></div>',
    )
    return folium.Marker(
        location=point, icon=icon,
        tooltip="<br>".join(tooltips),
        popup=folium.Popup("<hr>".join(popups), min_width=220, max_width=310),
    )


def build_map(
    df: pd.DataFrame,
    out_html: str,
    transitions: Dict,
    changed_teams: Optional[Dict[str, Tuple[str, str]]] = None,
    variant: str = "std",
    changed_left_label: str = "STD",
    changed_right_label: str = "MATRIX",
    as_of_note: str = "",
) -> List[str]:
    team_color_lookup, team_info_lookup, league_colors, info_label, legend_items = resolve_map_color_mode(
        variant, transitions
    )
    center_lat = float(df["lat"].mean())
    center_lon = float(df["lon"].mean())
    m = folium.Map(location=[center_lat, center_lon], zoom_start=6, zoom_snap=0.25, tiles=None)
    context = map_context(variant)
    map_title = f'{context["model_title"]} · {context["map_label"]} · {context["level"]}'
    add_basemap(m)
    league_layers = {league: folium.FeatureGroup(name=f"Regionalliga {league}").add_to(m)
                     for league in sorted(df["Liga"].unique())} if variant == "future_regionalliga" else {}
    team_leagues = dict(zip(df["Verein"], df["Liga"]))
    stadiums = {}
    for _, row in df.iterrows():
        team = normalize_text(row["Verein"])
        liga = normalize_text(row["Liga"])
        color_key = team_color_lookup.get(team, liga)
        color = league_colors.get(color_key, "gray")
        info_value = team_info_lookup.get(team, "")
        stadium = normalize_text(row.get("stadium", ""))
        popup = f"{row['Verein']} ({liga})"
        if info_value and info_value != liga:
            popup += f"<br>{info_label}: {info_value}"
        if stadium:
            popup += f"<br>Stadion: {escape(stadium)}"
            for field, label in (("stadium_venue_source_url", "Heimspielstätte"), ("stadium_source_url", "Koordinaten")):
                if row.get(field):
                    popup += f'<br><a href="{escape(str(row[field]), quote=True)}" target="_blank" rel="noopener">Quelle: {label}</a>'
            if row.get("coordinate_precision") == "ground_complex":
                popup += "<br>Punkt innerhalb der Sportanlage"
            if row.get("stadium_verified_at"):
                popup += f'<br>Geprüft: {escape(str(row["stadium_verified_at"]))}'
        tooltip = f"{row['Verein']} | {liga}"
        if info_value and info_value != liga:
            tooltip += f" | {info_label}: {info_value}"
        point = (float(row["lat"]), float(row["lon"]))
        layer = league_layers.get(liga, m)
        stadiums.setdefault((point, layer), []).append((color, tooltip, popup))

    for (point, layer), clubs in stadiums.items():
        if len(clubs) > 1:
            shared_stadium_marker(point, clubs).add_to(layer)
            continue
        color, tooltip, popup = clubs[0]
        folium.CircleMarker(
            location=point,
            radius=6,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.8,
            popup=popup,
            tooltip=tooltip,
        ).add_to(layer)

    # Unterschiede zwischen Standard- und Matrix-Lösung sichtbar markieren.
    if changed_teams:
        for _, row in df.iterrows():
            team = normalize_text(row["Verein"])
            if team not in changed_teams:
                continue
            lat, lon = float(row["lat"]), float(row["lon"])
            liga_left, liga_right = changed_teams[team]
            folium.CircleMarker(
                location=[lat, lon],
                radius=12,
                color="#111111",
                weight=3,
                fill=False,
                tooltip=(
                    f"{team} | Unterschied {changed_left_label}:{liga_left}"
                    f" -> {changed_right_label}:{liga_right}"
                ),
                popup=(
                    f"{team} ({changed_left_label}: {liga_left} | "
                    f"{changed_right_label}: {liga_right})"
                ),
            ).add_to(m)

    overlay_teams = sorted(
        set(
            transitions.get("promoted_to_3liga", [])
            + transitions.get("relegated_from_regionalliga", [])
            + transitions.get("relegated_from_3liga", [])
            + transitions.get("promoted_from_oberliga", [])
        )
    )
    overlay_coords, unresolved = resolve_overlay_coords(df, overlay_teams)

    for team in transitions.get("relegated_from_regionalliga", []):
        t = normalize_text(team)
        if t not in overlay_coords:
            continue
        lat, lon = overlay_coords[t]
        folium.CircleMarker(
            location=[lat, lon],
            radius=10,
            color="gray",
            fill=False,
            weight=3,
            tooltip=f"{t} | Absteiger Regionalliga",
            popup=f"{t} (Absteiger Regionalliga)",
        ).add_to(m)

    for team in transitions.get("promoted_to_3liga", []):
        t = normalize_text(team)
        if t not in overlay_coords:
            continue
        lat, lon = overlay_coords[t]
        folium.RegularPolygonMarker(
            location=[lat, lon],
            number_of_sides=3,
            radius=11,
            color="#b8860b",
            fill_color="#ffd700",
            fill_opacity=0.9,
            tooltip=f"{t} | Aufsteiger in 3. Liga",
            popup=f"{t} (Aufsteiger in 3. Liga)",
        ).add_to(m)

    third_liga_assignment = transitions.get("relegated_from_3liga_league", {})
    for team in transitions.get("relegated_from_3liga", []):
        t = normalize_text(team)
        if t not in overlay_coords:
            continue
        lat, lon = overlay_coords[t]
        assigned_league = normalize_text(third_liga_assignment.get(t, ""))
        suffix = f" -> RL {assigned_league}" if assigned_league else ""
        folium.RegularPolygonMarker(
            location=[lat, lon],
            number_of_sides=4,
            radius=10,
            color="#2f2f2f",
            fill_color="#ffffff",
            fill_opacity=0.0,
            tooltip=f"{t} | Absteiger aus 3. Liga{suffix}",
            popup=f"{t} (Absteiger aus 3. Liga{suffix})",
        ).add_to(m)

    for team in transitions.get("promoted_from_oberliga", []):
        t = normalize_text(team)
        if t not in overlay_coords:
            continue
        lat, lon = overlay_coords[t]
        folium.RegularPolygonMarker(
            location=[lat, lon],
            number_of_sides=5,
            radius=14,
            color="#2f2f2f",
            weight=3,
            fill_color="#ffffff",
            fill_opacity=0.0,
            tooltip=f"{t} | Aufsteiger aus Oberliga",
            popup=f"{t} (Aufsteiger aus Oberliga)",
        ).add_to(league_layers.get(team_leagues.get(t), m))

    if league_layers:
        folium.LayerControl(collapsed=JsCode("window.innerWidth < 600")).add_to(m)
    legend_html = build_legend_html(legend_items, league_colors, info_label,
                                    oberliga_only=variant == "future_regionalliga")
    add_map_layout(m, map_title, legend_html, as_of_note)
    ensure_parent_dir(out_html)
    m.save(out_html)
    map_path = Path(out_html)
    map_path.write_text("\n".join(line.rstrip() for line in map_path.read_text(encoding="utf-8").splitlines()) + "\n", encoding="utf-8")
    return unresolved


def compute_metrics(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Calculate report distances for a round trip between stadiums."""
    clubs_rows: List[Dict] = []
    league_rows: List[Dict] = []
    trips_rows: List[Dict] = []

    for liga, g in df.groupby("Liga", sort=True):
        records = g.to_dict("records")
        n = len(records)
        all_away_distances: List[float] = []
        longest_von, longest_nach, longest_d = "", "", 0.0

        for i in range(n):
            club_i = records[i]
            dists_i: List[float] = []
            for j in range(n):
                if i == j:
                    continue
                club_j = records[j]
                d = 2 * haversine_km(
                    float(club_i["lat"]),
                    float(club_i["lon"]),
                    float(club_j["lat"]),
                    float(club_j["lon"]),
                )
                dists_i.append(d)
                all_away_distances.append(d)
                if i < j:
                    trips_rows.append(
                        {
                            "Liga": liga,
                            "Von": club_i["Verein"],
                            "Nach": club_j["Verein"],
                            "Distanz_km": round(d, 2),
                        }
                    )
                    if d > longest_d:
                        longest_von, longest_nach, longest_d = club_i["Verein"], club_j["Verein"], d

            clubs_rows.append(
                {
                    "Liga": liga,
                    "Verein": club_i["Verein"],
                    "Auswaerts_spiele": n - 1,
                    "Durchschnitt_Auswaerts_km": round(sum(dists_i) / len(dists_i), 2),
                    "Saison_Auswaerts_km": round(sum(dists_i), 2),
                    "Laengste_Einzelreise_km": round(max(dists_i), 2),
                }
            )

        league_avg = sum(all_away_distances) / len(all_away_distances) if all_away_distances else 0.0
        league_rows.append(
            {
                "Liga": liga,
                "Teams": n,
                "Durchschnitt_Auswaertsreise_km": round(league_avg, 2),
                "Laengste_Reise_Von": longest_von,
                "Laengste_Reise_Nach": longest_nach,
                "Laengste_Reise_km": round(longest_d, 2),
            }
        )

    club_df = pd.DataFrame(clubs_rows).sort_values(["Liga", "Verein"])
    league_df = pd.DataFrame(league_rows).sort_values("Liga")
    trips_df = pd.DataFrame(trips_rows).sort_values("Distanz_km", ascending=False)

    # Cross-Liga: kürzeste Paare aus verschiedenen Ligen
    all_records = df.to_dict("records")
    m = len(all_records)
    cross_rows: List[Dict] = []
    for i in range(m):
        for j in range(i + 1, m):
            if all_records[i]["Liga"] == all_records[j]["Liga"]:
                continue
            d = 2 * haversine_km(
                float(all_records[i]["lat"]),
                float(all_records[i]["lon"]),
                float(all_records[j]["lat"]),
                float(all_records[j]["lon"]),
            )
            cross_rows.append(
                {
                    "Liga_A": all_records[i]["Liga"],
                    "Liga_B": all_records[j]["Liga"],
                    "Von": all_records[i]["Verein"],
                    "Nach": all_records[j]["Verein"],
                    "Distanz_km": round(d, 2),
                }
            )
    cross_trips_df = pd.DataFrame(cross_rows).sort_values("Distanz_km", ascending=True) if cross_rows else pd.DataFrame(columns=["Liga_A", "Liga_B", "Von", "Nach", "Distanz_km"])

    return club_df, league_df, trips_df, cross_trips_df


def print_summary(club_df: pd.DataFrame, league_df: pd.DataFrame, trips_df: pd.DataFrame) -> None:
    max_season_row = club_df.loc[club_df["Saison_Auswaerts_km"].idxmax()]
    max_trip = trips_df.iloc[0]

    print("lat/lon sind geografische Koordinaten in Dezimalgrad:")
    print("lat = Breitengrad, lon = Laengengrad")
    print()
    print("Max Distanz pro Saison (Auswaerts-Summe eines Vereins):")
    print(
        f"- {max_season_row['Verein']} ({max_season_row['Liga']}): "
        f"{max_season_row['Saison_Auswaerts_km']:.2f} km"
    )
    print()
    print("Durchschnittliche Distanz pro Liga (Auswaertsfahrten):")
    for _, row in league_df.iterrows():
        print(f"- {row['Liga']}: {row['Durchschnitt_Auswaertsreise_km']:.2f} km")
    print()
    print("Laengste Einzelreise (gesamt):")
    print(
        f"- {max_trip['Von']} -> {max_trip['Nach']} ({max_trip['Liga']}): "
        f"{max_trip['Distanz_km']:.2f} km"
    )
    print()
    print("Laengste Reisen je Liga:")
    for _, row in league_df.iterrows():
        print(
            f"- {row['Liga']}: {row['Laengste_Reise_Von']} -> {row['Laengste_Reise_Nach']} "
            f"({row['Laengste_Reise_km']:.2f} km)"
        )


def load_ranked_solutions(path: str) -> Dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return raw if isinstance(raw, dict) else {}


def rank_csv_path(rank: int) -> str:
    mapping = {
        1: INPUT_CSV,
        2: INPUT_CSV_RANK2,
        3: INPUT_CSV_RANK3,
        5: INPUT_CSV_RANK5,
        10: INPUT_CSV_RANK10,
    }
    return mapping.get(
        int(rank),
        str(OUTPUT_CSV_DIR / f"kompass_regionalliga_4x20_matrix_rank{int(rank)}.csv"),
    )


def rank_map_path(rank: int) -> str:
    mapping = {
        1: MAP_HTML,
        2: MAP_HTML_RANK2,
        3: MAP_HTML_RANK3,
        5: MAP_HTML_RANK5,
        10: MAP_HTML_RANK10,
    }
    return mapping.get(
        int(rank),
        str(OUTPUT_HTML_DIR / f"kompass_regionalliga_4x20_map_rank{int(rank)}.html"),
    )


def rank_compare_path(rank: int) -> str:
    mapping = {
        2: MAP_COMPARE_HTML_RANK2,
        3: MAP_COMPARE_HTML_RANK3,
        5: MAP_COMPARE_HTML_RANK5,
        10: MAP_COMPARE_HTML_RANK10,
    }
    return mapping.get(
        int(rank),
        str(OUTPUT_HTML_DIR / f"kompass_regionalliga_compare_rank{int(rank)}.html"),
    )


def compute_changed_teams(df_left: pd.DataFrame, df_right: pd.DataFrame) -> Dict[str, Tuple[str, str]]:
    left_map = {
        normalize_text(r["Verein"]): normalize_text(r["Liga"])
        for _, r in df_left.iterrows()
    }
    right_map = {
        normalize_text(r["Verein"]): normalize_text(r["Liga"])
        for _, r in df_right.iterrows()
    }
    changed: Dict[str, Tuple[str, str]] = {}
    for team, liga_left in left_map.items():
        liga_right = right_map.get(team)
        if liga_right is not None and liga_right != liga_left:
            changed[team] = (liga_left, liga_right)
    return changed


def write_stadium_snapshot(df_map: pd.DataFrame, out_json: str) -> None:
    overrides = load_stadium_overrides(STADIUM_OVERRIDES_FILE)

    teams: List[Dict[str, Any]] = []
    for _, row in df_map.sort_values(["Liga", "Verein"]).iterrows():
        team = normalize_text(row["Verein"])
        source_from_row = normalize_text(row.get("coord_source", ""))
        source_data = overrides.get(team) or {}
        stadium = normalize_text(row.get("stadium", "")) or normalize_text(source_data.get("stadium", ""))
        address = normalize_text(row.get("stadium_address", "")) or normalize_text(source_data.get("address", ""))
        source = source_from_row or normalize_text(source_data.get("source", ""))
        teams.append(
            {
                "liga": normalize_text(row.get("Liga", "")),
                "verein": team,
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
                "stadium": stadium,
                "address": address,
                "source": source,
                "source_url": normalize_text(source_data.get("source_url", "")),
                "venue_source_url": source_data.get("venue_source_url", ""),
                "verified_season": source_data.get("verified_season", ""),
                "verified_at": source_data.get("verified_at", ""),
            }
        )

    fallback_count = sum(1 for t in teams if t["source"] == "club_fallback")
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(teams),
        "stadium_hits": len(teams) - fallback_count,
        "fallback_club": fallback_count,
        "teams": teams,
    }
    ensure_parent_dir(out_json)
    Path(out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def build_variant_payload(
    variant_id: str,
    title: str,
    map_html: str,
    df: pd.DataFrame,
    club_df: pd.DataFrame,
    league_df: pd.DataFrame,
    trips_df: pd.DataFrame,
    cross_trips_df: pd.DataFrame,
    rank_info: Optional[Dict[str, Any]] = None,
    show_club_list: bool = True,
    note: str = "",
) -> Dict[str, Any]:
    clubs_by_league: Dict[str, List[str]] = {}
    for liga, group in df.groupby("Liga", sort=True):
        clubs_by_league[normalize_text(liga)] = sorted(
            [normalize_text(v) for v in group["Verein"].tolist()],
            key=lambda x: x.lower(),
        )

    leagues: List[Dict[str, Any]] = []
    for _, row in league_df.iterrows():
        leagues.append(
            {
                "liga": normalize_text(row["Liga"]),
                "avg_km": float(row["Durchschnitt_Auswaertsreise_km"]),
                "longest_route": (
                    f"{normalize_text(row['Laengste_Reise_Von'])} -> "
                    f"{normalize_text(row['Laengste_Reise_Nach'])}"
                ),
                "longest_km": float(row["Laengste_Reise_km"]),
            }
        )

    top_trips: List[Dict[str, Any]] = []
    for idx, (_, row) in enumerate(trips_df.head(5).iterrows(), start=1):
        top_trips.append(
            {
                "index": idx,
                "route": f"{normalize_text(row['Von'])} \u2194 {normalize_text(row['Nach'])}",
                "km": float(row["Distanz_km"]),
            }
        )

    top_close_cross_trips: List[Dict[str, Any]] = []
    for idx, (_, row) in enumerate(cross_trips_df.head(5).iterrows(), start=1):
        top_close_cross_trips.append(
            {
                "index": idx,
                "route": f"{normalize_text(row['Von'])} \u2194 {normalize_text(row['Nach'])}",
                "liga_a": normalize_text(row["Liga_A"]),
                "liga_b": normalize_text(row["Liga_B"]),
                "km": float(row["Distanz_km"]),
            }
        )

    club_lookup: Dict[str, Dict[str, Any]] = {}
    for _, row in club_df.iterrows():
        team = normalize_text(row["Verein"])
        away_games = int(row["Auswaerts_spiele"])
        season_km = float(row["Saison_Auswaerts_km"])
        club_lookup[team] = {
            "liga": normalize_text(row["Liga"]),
            "away_games": away_games,
            "avg_km": season_km / away_games,
            "season_km": season_km,
            "longest_km": float(row["Laengste_Einzelreise_km"]),
            "longest_opponent": "",
        }

    for _, row in trips_df.iterrows():
        team_a = normalize_text(row["Von"])
        team_b = normalize_text(row["Nach"])
        km = float(row["Distanz_km"])
        if team_a in club_lookup and not club_lookup[team_a]["longest_opponent"]:
            club_lookup[team_a]["longest_opponent"] = team_b
            club_lookup[team_a]["longest_km"] = km
        if team_b in club_lookup and not club_lookup[team_b]["longest_opponent"]:
            club_lookup[team_b]["longest_opponent"] = team_a
            club_lookup[team_b]["longest_km"] = km

    closest_cross_by_club: Dict[str, Dict[str, Any]] = {}
    for _, row in cross_trips_df.iterrows():
        team_a = normalize_text(row["Von"])
        team_b = normalize_text(row["Nach"])
        item_a = {
            "opponent": team_b,
            "own_liga": normalize_text(row["Liga_A"]),
            "opponent_liga": normalize_text(row["Liga_B"]),
            "km": float(row["Distanz_km"]),
        }
        item_b = {
            "opponent": team_a,
            "own_liga": normalize_text(row["Liga_B"]),
            "opponent_liga": normalize_text(row["Liga_A"]),
            "km": float(row["Distanz_km"]),
        }
        closest_cross_by_club.setdefault(team_a, item_a)
        closest_cross_by_club.setdefault(team_b, item_b)

    out: Dict[str, Any] = {
        **map_context(variant_id),
        "id": variant_id,
        "title": title,
        "map_html": map_html,
        "overall_avg_km": mean(info["avg_km"] for info in club_lookup.values()),
        "team_count": int(len(df)),
        "league_count": int(df["Liga"].nunique()),
        "longest_trip_route": top_trips[0]["route"] if top_trips else "",
        "longest_trip_km": float(top_trips[0]["km"]) if top_trips else 0.0,
        "leagues": leagues,
        "top_trips": top_trips,
        "top_close_cross_trips": top_close_cross_trips,
        "club_lookup": club_lookup,
        "closest_cross_by_club": closest_cross_by_club,
        "clubs_by_league": clubs_by_league,
        "show_club_list": bool(show_club_list),
        "note": normalize_text(note),
    }
    if rank_info:
        out["rank"] = int(rank_info.get("rank", 0))
        out["rank_label"] = normalize_text(rank_info.get("rank_label", ""))
        out["score_avg_away_km"] = float(rank_info.get("score_avg_away_km", 0.0))
        out["gap_to_best_km"] = float(rank_info.get("gap_to_best_km", 0.0))
    return out


def _variant_by_id(variants: List[Dict[str, Any]], variant_id: str) -> Optional[Dict[str, Any]]:
    for variant in variants:
        if variant.get("id") == variant_id:
            return variant
    return None


def _short_variant_label(variant: Dict[str, Any]) -> str:
    mapping = {
        "rank1": "Matrix",
        "wish_best": "Wunschliste",
        "current_regionalliga": "Aktuelle RL",
        "worst": "Worst-Case",
    }
    return mapping.get(str(variant.get("id", "")), normalize_text(variant.get("title", "")))


def _format_metric_km(value: Any) -> str:
    try:
        return format_travel_km(float(value))
    except Exception:
        return "-"


def _assignment_lookup(variant: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    groups = variant.get("clubs_by_league", {})
    if not isinstance(groups, dict):
        return out
    for league_name, teams in groups.items():
        if not isinstance(teams, list):
            continue
        for team in teams:
            out[normalize_text(team)] = normalize_text(league_name)
    return out


def _changed_assignments_count(left: Dict[str, Any], right: Dict[str, Any]) -> int:
    left_lookup = _assignment_lookup(left)
    right_lookup = _assignment_lookup(right)
    common = set(left_lookup) & set(right_lookup)
    return sum(1 for team in common if left_lookup[team] != right_lookup[team])


def build_model_cards(variants: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    rank1 = _variant_by_id(variants, "rank1")
    wish = _variant_by_id(variants, "wish_best")
    current_rl = _variant_by_id(variants, "current_regionalliga")

    cards: List[Dict[str, str]] = []
    if rank1:
        cards.append(
            {
                "title": "Matrix",
                "target_variant": "rank1",
                "avg_label": _format_metric_km(rank1.get("overall_avg_km")),
                "longest_label": _format_metric_km(rank1.get("longest_trip_km")),
                "best_for": "kürzeste 4x20-Distanzen",
            }
        )
    if wish:
        cards.append(
            {
                "title": "Wunschliste",
                "target_variant": "wish_best",
                "avg_label": _format_metric_km(wish.get("overall_avg_km")),
                "longest_label": _format_metric_km(wish.get("longest_trip_km")),
                "best_for": "möglichst viele Nähe-Duelle",
            }
        )
    if current_rl:
        cards.append(
            {
                "title": current_rl["title"],
                "target_variant": "current_regionalliga",
                "avg_label": _format_metric_km(current_rl.get("overall_avg_km")),
                "longest_label": _format_metric_km(current_rl.get("longest_trip_km")),
                "best_for": "5 Staffeln nach Auf-/Abstieg",
            }
        )
    for variant in variants:
        if variant.get("model_id") == "third_tier":
            cards.append({"title": variant["title"], "target_variant": variant["id"],
                          "avg_label": _format_metric_km(variant["overall_avg_km"]),
                          "longest_label": _format_metric_km(variant["longest_trip_km"]),
                          "best_for": f'3. Liga · {variant["team_count"] - 1} Auswärtsspiele je Verein'})
        elif variant["id"].startswith("fourth_tier_"):
            cards.append({"title": variant["title"], "target_variant": variant["id"],
                          "avg_label": _format_metric_km(variant["overall_avg_km"]),
                          "longest_label": _format_metric_km(variant["longest_trip_km"]),
                          "best_for": "Neue 4. Liga · gemeinsamer 36er-Pool"})
        elif variant["id"] == "future_regionalliga":
            cards.append({"title": variant["title"], "target_variant": variant["id"],
                          "avg_label": _format_metric_km(variant["overall_avg_km"]),
                          "longest_label": _format_metric_km(variant["longest_trip_km"]),
                          "best_for": "Fünfte Ebene · feste Oberliga-Zuordnung"})
    return cards


def build_chart_groups(rank1_df: pd.DataFrame, variants: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    chart_variant_ids = [
        "rank1",
        "current_regionalliga",
        "wish_best",
    ]
    chart_variants = [
        v for vid in chart_variant_ids for v in [_variant_by_id(variants, vid)] if v is not None
    ]

    avg_items = [
        {
            "label": _short_variant_label(v),
            "value": float(v.get("overall_avg_km", 0.0)),
            "detail": _format_metric_km(v.get("overall_avg_km")),
            "target_variant": str(v.get("id", "")),
        }
        for v in chart_variants
    ]
    longest_items = [
        {
            "label": _short_variant_label(v),
            "value": float(v.get("longest_trip_km", 0.0)),
            "detail": _format_metric_km(v.get("longest_trip_km")),
            "target_variant": str(v.get("id", "")),
        }
        for v in chart_variants
    ]

    coverage_items = build_wish_coverage_items(rank1_df, variants)
    groups = [
        {"title": "Ø Auswärts-km", "unit": "km", "items": avg_items},
        {"title": "Längste Reise", "unit": "km", "items": longest_items},
        {"title": "Anteil der 19 nächsten Gegner", "unit": "%", "items": coverage_items},
    ]
    fourth = [variant for variant in variants if variant["id"].startswith("fourth_tier_")]
    for title, key in (("Neue 4. Liga: Ø Auswärts-km", "overall_avg_km"),
                       ("Neue 4. Liga: längste Reise", "longest_trip_km")):
        if fourth:
            groups.append({"title": title, "unit": "km", "items": [
                {"label": variant["title"].split(": ", 1)[-1], "value": variant[key],
                 "detail": _format_metric_km(variant[key]), "target_variant": variant["id"]}
                for variant in fourth]})
    return groups


def build_wish_coverage_items(rank1_df: pd.DataFrame, variants: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    records = []
    for row in rank1_df.to_dict("records"):
        records.append(
            {
                "team": normalize_text(row["Verein"]),
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
            }
        )
    base_teams = {r["team"] for r in records}
    if not records:
        return []

    wish_table: Dict[str, List[str]] = {}
    for a in records:
        distances = []
        for b in records:
            if a["team"] == b["team"]:
                continue
            d = haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
            distances.append((d, b["team"]))
        distances.sort(key=lambda item: item[0])
        wish_table[a["team"]] = [team for _, team in distances[: TEAMS_PER_LEAGUE - 1]]

    max_score = len(base_teams) * (TEAMS_PER_LEAGUE - 1)
    items: List[Dict[str, Any]] = []
    for variant in variants:
        if variant.get("id") in {"current_regionalliga", "worst"}:
            continue
        assignment = _assignment_lookup(variant)
        if set(assignment) != base_teams:
            continue
        score = 0
        for team, wishes in wish_table.items():
            league = assignment.get(team)
            score += sum(1 for wish in wishes if assignment.get(wish) == league)
        pct = (score / max_score * 100.0) if max_score else 0.0
        items.append(
            {
                "label": _short_variant_label(variant),
                "value": pct,
                "detail": f"{score}/{max_score}",
                "target_variant": str(variant.get("id", "")),
            }
        )
    return items


def build_key_takeaways(variants: List[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    rank1 = _variant_by_id(variants, "rank1")
    wish = _variant_by_id(variants, "wish_best")
    current_rl = _variant_by_id(variants, "current_regionalliga")
    worst = _variant_by_id(variants, "worst")

    if rank1 and wish:
        changed = _changed_assignments_count(rank1, wish)
        if changed == 0:
            out.append("Matrix und Wunschlisten-Optimierung liefern aktuell dieselbe 4x20-Aufteilung.")
        else:
            out.append(f"Wunschlisten-Optimierung verschiebt {changed} Teams gegenüber der Matrix-Lösung.")
    if current_rl:
        out.append(current_rl["note"])
    if worst and rank1:
        diff = float(worst.get("overall_avg_km", 0.0)) - float(rank1.get("overall_avg_km", 0.0))
        out.append(f"Benchmark: Der Worst-Case liegt bei Ø {format_travel_km(diff, signed=True)} gegenüber Matrix.")
    return out


def render_recalculation_history(report: Dict[str, Any]) -> str:
    title = '<section class="card" id="projection-history"><h2>Archiv einzelner Berechnungsläufe</h2>'
    if not report.get("available"):
        message = (
            "Für die angezeigte Lösung liegt noch kein passender Verlauf vor."
            if report.get("reason") == "stale" else
            "Der erste erfolgreiche Berechnungslauf legt den Ausgangsstand für den Verlauf an."
        )
        return title + f"<p>{message} Ab dem nächsten Lauf werden Änderungen verglichen.</p></section>"

    def timestamp(value):
        return f'<time class="history-time" datetime="{escape(value)}">{escape(value)}</time>'

    def table(headers, rows, date_column=False):
        head = "".join(f"<th>{escape(header)}</th>" for header in headers)
        body = "".join(
            "<tr>" + "".join(
                f"<td>{timestamp(str(value)) if date_column and index == 0 else escape(str(value))}</td>"
                for index, value in enumerate(row)
            ) + "</tr>" for row in rows
        )
        return f'<div class="history-scroll"><table class="league-table history-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    intro = (
        f'<p>Kompassmodell (Rank 1), Quellsaison {escape(report["source_season"])} → '
        f'Reform {escape(report["target_season"])}. Aufzeichnung seit {timestamp(report["baseline_at"])}.</p>'
    )
    latest = report.get("latest")
    if latest is None:
        return title + intro + (
            "<p>Erster gespeicherter Lauf: Ausgangsstand festgehalten. "
            "Wechsel lassen sich ab der nächsten erfolgreichen Neuberechnung zählen; frühere Wochen sind nicht erfasst.</p></section>"
        )
    percent = str(latest["switch_percent"]).replace(".", ",") if latest["switch_percent"] is not None else "–"
    cards = [
        ("Gespeicherte Läufe", report["snapshot_count"]),
        ("Wechsel seit letztem Lauf", f'{latest["switch_count"]} / {latest["shared_count"]} ({percent} %)'),
        ("Wechsel insgesamt", report["switch_total"]),
        ("Veränderte Aufteilungen", f'{report["allocation_changes"]} / {report["comparison_count"]} Vergleiche'),
    ]
    summary = '<div class="meta">' + "".join(
        f"<div><strong>{escape(label)}</strong>{escape(str(value))}</div>" for label, value in cards
    ) + "</div>"
    latest_text = (
        f'<p>Letzter Vergleich: {timestamp(latest["previous_at"])} → {timestamp(latest["captured_at"])}. '
        f'Unverändert zugeordnet: {latest["shared_count"] - latest["switch_count"]}; '
        f'neu im Pool: {len(latest["entered"])}; aus dem Pool: {len(latest["left"])}.</p>'
    )
    notes = (
        "<p>Wechsel zählen nur für Vereine, die in beiden Läufen im Pool stehen. "
        "Staffeln werden nach größter Mitgliederüberschneidung zugeordnet; reine Umbenennungen zählen nicht als Wechsel. "
        "Auch bei gleichen Tabellen kann eine andere gefundene Optimierung die Aufteilung ändern.</p>"
    )
    moves = table(["Verein", "Vorher", "Nachher"], [
        [row["team"], row["from_league"], row["to_league"] + (
            f' (zuvor {row["to_previous_league"]})' if row["to_league"] != row["to_previous_league"] else ""
        )] for row in latest["switched"]
    ]) if latest["switched"] else "<p>Keine Staffelwechsel im letzten Vergleich.</p>"
    for key, label in (("entered", "Neu im Pool"), ("left", "Aus dem Pool")):
        if latest[key]:
            moves += f'<p><strong>{label}:</strong> {escape(", ".join(latest[key]))}</p>'
    leagues = table(["Staffel", "Vergleichsstaffel zuvor", "Zugänge", "Abgänge"], [
        [row["league"], row["previous_league"], row["added"], row["removed"]]
        for row in latest["league_changes"]
    ])
    comparison_rows = []
    for row in reversed(report["comparisons"]):
        status = {True: "Tabellen geändert", False: "Tabellen gleich", None: "Tabellenstand unbekannt"}[row["tables_changed"]]
        if row["settings_changed"]:
            status += "; Einstellungen geändert"
        comparison_rows.append([row["captured_at"], status, row["shared_count"], row["switch_count"],
                                len(row["entered"]), len(row["left"])])
    comparisons = table(["Berechnung", "Datenvergleich", "Gemeinsame Vereine", "Wechsel", "Neu", "Raus"],
                        comparison_rows, date_column=True)
    teams = table(["Verein", "Staffel aktuell", "Wechsel", "Läufe im Pool", "Pool-Eintritte", "Pool-Austritte"], [
        [row["team"], row["current_league"], row["switch_count"], row["appearances"], row["entries"], row["exits"]]
        for row in report["teams"]
    ])
    details = "".join(f'<details><summary>{label}</summary>{content}</details>' for label, content in (
        ("Änderungen beim letzten Lauf", moves + leagues),
        ("Verlauf der Neuberechnungen", comparisons), ("Wechsel je Verein", teams),
    ))
    return title + intro + summary + latest_text + notes + details + "</section>"


def build_stability_map(history, grounds, path):
    snapshots = history["snapshots"]
    current = snapshots[-1]["assignments"]
    map_view = folium.Map(location=[51, 10], zoom_start=6, zoom_snap=0.25, tiles=None)
    add_basemap(map_view)
    markers = {}
    legend = [("#146454", "Kein Wechsel"), ("#c4780c", "1–2 Wechsel"), ("#b62d48", "Ab 3 Wechseln"),
              ("#757d89", "Kein Wochenpaar")]
    for item in history["summary"]["teams"]:
        team = item["team"]
        if team not in current:
            continue
        count = item["switch_count"]
        comparable = sum(team in a["assignments"] and team in b["assignments"] for a, b in zip(snapshots, snapshots[1:]))
        color = legend[3 if not comparable else 0 if count == 0 else 1 if count <= 2 else 2][0]
        label = f'{escape(team)} · {count} Wechsel'
        text = f'<b>{label}</b><br>{comparable} vergleichbare Wochenpaare<br>Aktuell {escape(current[team])}'
        point = (grounds[team]["lat"], grounds[team]["lon"])
        markers.setdefault(point, []).append((color, label, text))
    for point, clubs in markers.items():
        if len(clubs) > 1:
            shared_stadium_marker(point, clubs).add_to(map_view)
        else:
            color, label, text = clubs[0]
            folium.CircleMarker(location=point, radius=7, color="white", weight=1,
                                fill=True, fill_color=color, fill_opacity=0.95, tooltip=label, popup=text).add_to(map_view)
    add_map_layout(map_view, "Staffelwechsel · aktueller 80er-Pool",
                   "<br>".join(f'<span style="color:{color}">●</span> {label}' for color, label in legend))
    map_view.save(str(path))
    path.write_text("\n".join(line.rstrip() for line in path.read_text(encoding="utf-8").splitlines()) + "\n", encoding="utf-8")


def render_weekly_history(payload: Dict[str, Any]) -> str:
    if not payload:
        return ('<section class="card" id="weekly-history"><h2>Stabilität der Prognose</h2>'
                '<p>Sobald alle 20 Quellligen gestartet sind, beginnt der Vergleich abgeschlossener Sonntage. '
                'Der nächste reguläre Berechnungslauf holt fehlende Wochen nach.</p></section>')
    snapshots, summary = payload["snapshots"], payload["summary"]
    dates = [snapshot["as_of"] for snapshot in snapshots]
    qualification = snapshots[-1].get("transitions", {}).get("reform_qualification", {})
    stability = (
        '<details class="details-section"><summary>Staffelwechsel auf der Karte</summary><div class="details-body">'
        '<p>Die Farben zeigen, wie oft die heutigen 80 Vereine zwischen aufeinanderfolgenden Wochen ihre Staffel '
        'gewechselt haben. Ein- und Austritte zählen separat. Die Häufigkeiten sind keine Prognosewahrscheinlichkeiten.</p>'
        '<iframe class="map-frame" loading="lazy" src="kompass_stability.html" title="Karte der Staffelwechsel"></iframe>'
        '</div></details>' if payload.get("stability_map") else ""
    )
    quota_note = (
        f'<p class="caption">DFB-Startkontingente, Modellannahme: Der gemeinsame Oberliga-Platz '
        f'Bayern/Nordost geht in jedem Wochenstand an {escape(qualification["shared_oberliga_slot"])}.</p>'
        if qualification else ""
    )
    latest = summary["latest"]
    stable = f'{100 - latest["switch_percent"]:.1f} %'.replace(".", ",") if latest and latest["switch_percent"] is not None else "–"
    metrics = render_stat_cards([
        ("Zuordnung beibehalten", stable, "der Vereine in beiden Wochen"),
        ("Staffelwechsel", latest["switch_count"] if latest else "–", f'von {latest["shared_count"]} gemeinsamen Vereinen' if latest else "Erste Woche ist der Ausgangsstand"),
        ("Neu im Pool", len(latest["entered"]) if latest else "–", "gegenüber dem vorherigen Sonntag"),
        ("Wochenstände", len(snapshots), f'seit {format_week_date(dates[0])}'),
    ])
    rows = []
    chart = []
    maximum = max([change["switch_count"] for change in summary["comparisons"]] + [1])
    for index, snapshot in enumerate(snapshots):
        change = summary["comparisons"][index - 1] if index else None
        values = ([change["switch_count"], len(change["entered"]), len(change["left"])] if change else ["–", "–", "–"])
        cells = "".join(f"<td>{value}</td>" for value in values)
        rows.append(f'<tr><td><button type="button" class="weekly-date" data-week="{escape(snapshot["as_of"])}">'
                    f'{format_week_date(snapshot["as_of"])}</button></td>{cells}'
                    f'<td>{format_travel_km(2 * snapshot["score_avg_away_km"])}</td></tr>')
        count = change["switch_count"] if change else 0
        title = f'{format_week_date(snapshot["as_of"])}: {count} Staffelwechsel' if change else "Ausgangsstand"
        chart.append(f'<button type="button" class="week-bar" data-week="{snapshot["as_of"]}" '
                     f'aria-label="{title}" title="{title}"><strong>{count if change else "–"}</strong>'
                     f'<span class="week-bar-track"><span style="height:{max(3, count / maximum * 100):.1f}%"></span></span>'
                     f'<span>{format_week_date(snapshot["as_of"])[:5]}</span></button>')
    options = "".join(f'<option value="{value}"{" selected" if value == dates[-1] else ""}>Sonntag, {format_week_date(value)}</option>' for value in dates)
    leagues = "".join(f'<option value="{escape(table["name"])}">{escape(table["name"])}</option>' for table in snapshots[0]["tables"])
    team_rows = "".join(f'<tr><td>{escape(row["team"])}</td><td>{row["switch_count"]}</td>'
                        f'<td>{row["entries"]}</td><td>{row["exits"]}</td></tr>' for row in summary["teams"])
    correction_rows = [
        f'<li>{format_week_date(match["kickoff"])}: {escape(match["home"])} – {escape(match["away"])} '
        f'(<a href="{escape(source["source_url"], quote=True)}" target="_blank" rel="noopener">{escape(source["league"])}</a>)</li>'
        for source in payload.get("source_corrections", []) for match in source["matches"]
    ]
    corrections = (
        '<details class="details-section" id="weekly-source-corrections"><summary>Korrigierte Quelltabellen '
        f'({len(correction_rows)} abgesagte Spiele)</summary><div class="details-body">'
        '<p>FuPa zählt diese abgesagten Spiele mit einem 0:0-Platzhalter in der Tabelle. '
        'Im Wochenverlauf zählen sie weder als Spiel noch als Punkt. Andere Tabellenabweichungen werden nicht übernommen.</p>'
        '<ul>' + "".join(correction_rows) + '</ul></div></details>'
    ) if correction_rows else ""
    return (
        '<section id="weekly-history"><div class="section-heading"><div><p class="eyebrow">WOCHENVERGLEICH</p>'
        '<h2>Stabilität der Prognose</h2></div>'
        f'<span class="status-pill">Bis Sonntag, {format_week_date(dates[-1])}</span></div>'
        '<p class="section-intro">Verglichen werden rekonstruierte Tabellenstände abgeschlossener Sonntage, jeweils 23:59 Uhr in Berlin. '
        'Fehlende Wochen werden beim nächsten Lauf nachgeholt – auch wenn du erst unter der Woche startest.</p>'
        + quota_note + metrics + stability + corrections + '<div class="card"><div class="section-heading"><div><h3>Staffelwechsel im Verlauf</h3>'
        '<p>Ein Klick auf eine Woche öffnet ihren Stand.</p></div>'
        f'<span class="status-pill">{summary["switch_total"]} Wechsel insgesamt</span></div>'
        '<div class="weekly-chart" aria-label="Staffelwechsel pro Woche">' + "".join(chart) + '</div>'
        '<p class="caption">Gezählt werden Vereine, die in beiden Wochen im Pool sind. Neue und ausgeschiedene Vereine zählen separat.</p>'
        '<details><summary>Alle Wochen als Tabelle</summary><div class="history-scroll"><table class="league-table history-table"><thead><tr><th>Sonntag</th>'
        '<th>Staffelwechsel</th><th>Neu im Pool</th><th>Aus dem Pool</th><th>Ø Auswärtsfahrt (Hin und Rück)</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table></div></details></div>'
        '<section class="card" id="weekly-explorer"><div class="weekly-controls" id="week-picker">'
        '<button type="button" class="step-button" id="weekly-prev" aria-label="Vorheriger Sonntag">Zurück</button>'
        '<label>Wochenstand <select id="weekly-date">' + options + '</select></label>'
        '<button type="button" class="step-button" id="weekly-next" aria-label="Nächster Sonntag">Weiter</button></div>'
        '<p id="weekly-description" aria-live="polite"></p>'
        '<div class="switch" aria-label="Ansicht der Woche"><button type="button" data-week-panel="map" class="active">Karte</button>'
        '<button type="button" data-week-panel="source">Quelltabellen</button>'
        '<button type="button" data-week-panel="assignment">80-Team-Zuordnung</button></div>'
        '<div data-week-content="map"><p aria-live="polite"><strong>Ø Auswärtsfahrt (Hin und Rück): '
        '<span id="weekly-avg-distance"></span></strong><span id="weekly-distance-change"></span></p>'
        '<p class="map-links"><a id="weekly-map-link" href="#" target="_blank" rel="noopener">Wochenkarte öffnen</a>'
        '<a href="#fahrtdistanz">Fahrtdistanz vergleichen</a></p>'
        '<iframe id="weekly-map" class="map-frame" src="" loading="lazy" title="Rekonstruierte Wochenkarte"></iframe></div>'
        '<div data-week-content="source" hidden><div class="weekly-controls"><label>Quellliga <select id="weekly-league">' + leagues + '</select></label>'
        '<a id="weekly-source-link" href="#" target="_blank" rel="noopener">FuPa-Ergebnisquelle</a></div>'
        '<div class="history-scroll table-window"><table class="league-table history-table" id="weekly-source-table"></table></div></div>'
        '<div data-week-content="assignment" hidden><div class="history-scroll table-window"><table class="league-table history-table" id="weekly-assignment-table"></table></div></div>'
        '<div class="weekly-changes" id="weekly-changes"></div></section>'
        '<details class="details-section"><summary>Wechsel je Verein über alle Wochen</summary><div class="details-body history-scroll"><table class="league-table history-table">'
        '<thead><tr><th>Verein</th><th>Staffelwechsel</th><th>Pool-Eintritte</th><th>Pool-Austritte</th></tr></thead><tbody>'
        + team_rows + '</tbody></table></div></details>'
        '<details class="details-section"><summary>Datengrundlage und Vergleichsmethode</summary><div class="details-body">'
        f'<p>Beginn am {format_week_date(dates[0])}, nachdem alle 20 Quellligen mindestens ein Spiel abgeschlossen hatten. '
        f'Einheitliches Suchprofil: {payload["search_profile"]["phase1_runs"]} Startläufe je Woche mit gleichen Startwerten.</p>'
        f'<p>{escape(payload["valuation_note"])}</p>'
        '<p>Staffeln werden nach größter Mitgliederüberschneidung verglichen. Vollständig gleiche Tabellenwerte '
        'werden alphabetisch geordnet und markiert.</p>'
        '</div></details></section>'
    )


def format_week_date(value: str) -> str:
    return datetime.fromisoformat(value).strftime("%d.%m.%Y")


def render_kompass_qualification(qualification: Dict[str, Any], source_season: str) -> str:
    if not qualification:
        return (
            '<p>Reformregel 12+4+14+2: zwölf Regionalligisten je Staffel ab Platz 2, vier Drittliga-Absteiger, '
            '14 Oberliga-Meister und zwei zusätzliche Regionalligisten aus Bayern und Nordost.</p>'
        )
    oberliga_slots = qualification["oberliga_slots"]
    rows = "".join(
        f'<tr><th scope="row">{escape(region)}</th><td>{total - oberliga_slots[region]}</td>'
        f'<td>{oberliga_slots[region]}</td><td>{total}</td></tr>'
        for region, total in qualification["regional_start_slots"].items()
    )
    return (
        f'<p>Die DFB-Startkontingente für {escape(qualification["launch_season"])} werden hier auf die Quellsaison '
        f'{escape(source_season)} angewandt. Die offizielle Qualifikationssaison ist '
        f'{escape(qualification["qualification_season"])}. Vier Drittliga-Absteiger kommen zu den 76 Regionalplätzen hinzu.</p>'
        '<p>Für den Start wird die vorgeschlagene spätere Oberliga-Verteilung angenommen. Der gemeinsame Platz '
        f'Bayern/Nordost geht durchgehend an {escape(qualification["shared_oberliga_slot"])}. Die Aufstiegsrunden werden '
        'nach Punktequotient projiziert. Für erste Mannschaften außerhalb der 20 Quellligen wird die '
        'Lizenzligenzugehörigkeit angenommen. Die Projektion setzt die spätere Zulassung voraus.</p>'
        '<div class="history-scroll"><table class="league-table"><thead><tr><th>Verbandsgebiet</th>'
        '<th>Regionalliga</th><th>Oberliga</th><th>Gesamt</th></tr></thead><tbody>'
        + rows + '</tbody></table></div>'
        f'<p><a href="{escape(qualification["proposal_url"], quote=True)}">DFB-Antrag zur Qualifikation</a></p>'
    )


def render_regionalliga_transition(transition: Dict[str, Any]) -> str:
    rows, rosters, feeders = [], [], []
    for name, league in transition["leagues"].items():
        feeders.append(f'<tr><td>{escape(name)}</td><td>'
                       + escape(", ".join(league["oberliga_quotas"])) + '</td></tr>')
        rows.append(f'<tr><td>{escape(name)}</td><td>{league["current_size"]}</td>'
                    f'<td>{len(league["to_3liga"])}</td><td>{len(league["to_new_fourth_tier"])}</td>'
                    f'<td>{league["retained"]}</td><td>{league["oberliga_additions"]}</td><td>{league["target_size"]}</td></tr>')
        clubs = "".join(f'<tr><td>{escape(row["team"])}</td><td>{escape(row["entry"])}</td>'
                        f'<td>{escape(row["source_competition"])}</td><td>{row["source_rank"]}</td></tr>'
                        for row in league["teams"])
        quotas = ", ".join(f'{competition}: {count}' for competition, count in league["oberliga_quotas"].items())
        rosters.append(f'<details class="details-section" data-regionalliga="{escape(name, quote=True)}">'
                       f'<summary>Regionalliga {escape(name)}: {league["target_size"]} Vereine, '
                       f'davon {league["oberliga_additions"]} aus der Oberliga</summary><div class="details-body">'
                       f'<p>Oberliga-Plätze: {escape(quotas)}.</p><div class="history-scroll">'
                       '<table class="league-table history-table"><thead><tr><th>Verein</th><th>Zugang aus</th>'
                       '<th>Quellstaffel</th><th>Platz in der Quelltabelle</th></tr></thead><tbody>'
                       + clubs + '</tbody></table></div></div></details>')
    return (
        '<section class="card" id="fourth-tier-regionalligen"><h2>Die fünf Regionalligen nach Einführung der neuen 4. Liga</h2>'
        '<p>Die Regionalligen bilden künftig die fünfte Ebene. Oberliga-Vereine kommen in diese Regionalligen, '
        'nicht direkt in die neue 4. Liga. Beide 2×18-Varianten haben dieselben Regionalliga-Kader.</p>'
        '<p><a class="button-link" href="kompass_future_regionalliga_map.html" target="_blank" rel="noopener">Karte separat öffnen</a></p>'
        '<p>Die Zuordnung folgt den bestehenden Oberliga-Einzugsgebieten. Jeder Oberliga-Verein hat damit '
        'eine feste Ziel-Regionalliga; geografische Optimierung oder die Staffel der neuen 4. Liga ändern sie nicht. '
        'Die Kader hängen weiterhin davon ab, welche Vereine sich für die oberen Ebenen qualifizieren.</p>'
        '<div class="history-scroll"><table class="league-table" id="fourth-tier-rl-feeders">'
        '<thead><tr><th>Regionalliga (5. Ebene)</th><th>Zugehörige Oberligen</th></tr></thead><tbody>'
        + "".join(feeders) + '</tbody></table></div>'
        '<p>Einmalige Übergangsregel: Die bisherigen Staffelgrößen bleiben erhalten. Alle Vereine außerhalb der '
        'Qualifikation zur 3. oder neuen 4. Liga bleiben in ihrer Regionalliga; regulärer RL-Abstieg wird in diesem '
        'Szenario ausgesetzt. Saisonale erzwungene Abstiegs-Overrides bleiben gültig. Freie Plätze werden mit den '
        'bestplatzierten Oberliga-Vereinen aufgefüllt, möglichst gleichmäßig über die zugehörigen Oberligen verteilt. '
        'Restplätze rotieren nach dem Startjahr der Quellsaison. Die Listen sind Kader, keine prognostizierten Abschlusstabellen.</p>'
        + render_stat_cards([
            ("Bisherige RL-Vereine", transition["current_teams"], "Staffelgrößen bleiben erhalten"),
            ("Verbleiben in der RL", transition["retained"], "Nach Qualifikation der oberen Ebenen"),
            ("Oberliga-Zugänge insgesamt", transition["oberliga_additions"], "Zum Auffüllen aller fünf Regionalligen"),
            ("Zusätzlich zu den Ersten", transition["additional_beyond_leaders"],
             f'Neben {transition["oberliga_leaders"]} ausgewählten Oberliga-Tabellenführern'),
        ])
        + '<div class="history-scroll"><table class="league-table history-table" id="fourth-tier-rl-balance">'
        '<thead><tr><th>Regionalliga</th><th>Bisher</th><th>Zur 3. Liga</th><th>Zur neuen 4. Liga</th>'
        '<th>Verbleib</th><th>Aus Oberliga</th><th>Neue Größe</th></tr></thead><tbody>'
        + "".join(rows) + '</tbody></table></div>'
        f'<p>Insgesamt wechseln {transition["to_3liga"]} RL-Vereine zur 3. Liga und '
        f'{transition["to_new_fourth_tier"]} in die neue 4. Liga. Die {transition["oberliga_additions"]} '
        f'Oberliga-Zugänge enthalten die {transition["oberliga_leaders"]} Tabellenführer bereits.</p>'
        + "".join(rosters) + '</section>'
    )


def round_trip_fourth_tier_metrics(metrics: Dict[str, Any]) -> Dict[str, Any]:
    return dict(metrics, **{key: 2 * metrics[key] for key in
                           ("avg_away_km", "mean_season_km", "longest_trip_km", "gap_to_optimized_km")})


def render_fourth_tier(payload: Dict[str, Any]) -> str:
    if not payload:
        return ""
    qualification = payload["qualification"]
    rows = []
    for model, variant in payload["models"].items():
        metrics = round_trip_fourth_tier_metrics(variant["metrics"])
        previous = (f'{metrics["switches_since_previous"]} / {metrics["shared_with_previous"]}'
                    if metrics["switches_since_previous"] is not None else "Ausgangsstand")
        rows.append(f'<tr><td><a href="kompass_{escape(model)}_map.html" target="_blank" rel="noopener">'
                    f'{escape(variant["title"])}</a></td><td>{format_travel_km(metrics["avg_away_km"])}</td>'
                    f'<td>{format_travel_km(metrics["longest_trip_km"])}</td><td>{len(metrics["changed_from_fixed"])}</td>'
                    f'<td>{metrics["nearby_pairs_kept"]} / {metrics["nearby_pairs_total"]}</td><td>{previous}</td></tr>')
    quotas = ", ".join(f"{league}: {count}" for league, count in qualification["quotas"].items())
    promoted = ", ".join(qualification["promoted_to_3liga"])
    teams = "".join(f'<tr><td>{escape(row["team"])}</td><td>{escape(row["origin"])}</td>'
                    f'<td>{row["rank"] if row["rank"] is not None else "–"}</td><td>{escape(row["entry"])}</td>'
                    f'<td>{escape(row["division"])}</td></tr>' for row in qualification["qualification"])
    settings = payload["settings"]
    return (
        '<section class="card" id="new-fourth-tier"><h2>Neue 4. Liga: zwei Varianten mit 2 × 18 Vereinen</h2>'
        '<p>Eigenständiges Vergleichsszenario: Zwischen 3. Liga und den fünf bisherigen Regionalligen entsteht eine neue Ebene. '
        'Beide Varianten verwenden dieselben 36 Vereine und jeweils 17 Auswärtsgegner. '
        'Die Auswahl unterscheidet sich vom 80er-Kompassmodell.</p>'
        '<p><strong>Feste Blöcke:</strong> Staffel 1 = West + Südwest; Staffel 2 = Nord + Nordost + Bayern. '
        'Jeder Block erhält 18 Plätze einschließlich seiner Drittliga-Absteiger. Die übrigen Plätze werden möglichst gleich '
        'auf die Regionalligen verteilt; Restplätze rotieren nach dem Startjahr der Quellsaison.</p>'
        f'<p><strong>Qualifikationsplätze aus der RL:</strong> {escape(quotas)}. Reserve-/U-Teams sind zugelassen.</p>'
        f'<p><strong>Projektion zur 3. Liga:</strong> {escape(promoted)}. '
        f'Für das offene Playoff wird ein Sieg des Vertreters aus {escape(qualification["playoff_winner_assumption"])} angenommen. '
        'Das ist eine veränderbare Szenarioannahme.</p>'
        '<div class="history-scroll"><table class="league-table history-table"><thead><tr><th>Variante</th>'
        '<th>Ø Auswärtsfahrt (Hin und Rück)</th><th>Längste Reise</th><th>Abweichungen vom festen Block</th>'
        f'<th>Nähe-Duelle bis {2 * settings["nearby_km"]:g} km Hin und Rück</th><th>Wechsel / gemeinsame Vereine seit vorherigem Stand</th>'
        '</tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>'
        '<p>Nähe-Duelle sind geografische Nachbarpaare, keine nachgewiesenen Derbys. '
        'Die geografische Variante zeigt die beste gefundene Lösung des dokumentierten Suchprofils ohne Optimalitätsgarantie. '
        'Feste Grenzen können in Folgejahren unterschiedliche Abstiegszahlen oder vorübergehend andere Staffelgrößen erfordern; '
        'dieser Vergleich berechnet die aktuelle Qualifikation und Einteilung.</p>'
        '<details><summary>Qualifikation aller 36 Vereine</summary><div class="history-scroll">'
        '<table class="league-table history-table"><thead><tr><th>Verein</th><th>Bezugsregion</th><th>RL-Platz</th>'
        '<th>Zugang aus</th><th>Fester Block</th></tr></thead><tbody>' + teams + '</tbody></table></div></details></section>'
    ) + render_regionalliga_transition(payload["regionalligen"])


def format_travel_km(value: Optional[float], signed: bool = False) -> str:
    if value is None:
        return "–"
    value = 0.0 if abs(value) < 0.05 else value
    pattern = "+,.1f" if signed and value else ",.1f"
    return format(value, pattern).translate(str.maketrans(",.", ".,")) + " km"


def render_travel_differences(season_differences, trip_differences) -> str:
    cards = []
    for label, differences in (("Ø Mehrkilometer je Saison", season_differences),
                               ("Ø Mehrkilometer je Auswärtsfahrt", trip_differences)):
        middle = format_travel_km(median(differences), signed=True)
        minimum = format_travel_km(min(differences), signed=True)
        maximum = format_travel_km(max(differences), signed=True)
        cards.append((label, format_travel_km(mean(differences), signed=True),
                      f"Median {middle} · Spanne {minimum} bis {maximum}"))
    return render_stat_cards(cards)


def build_regionalliga_travel_comparison(
    kompass: pd.DataFrame, classic: pd.DataFrame, source_season: str, target_season: str,
) -> Dict[str, Any]:
    columns = {
        "Verein": "team", "Liga": "division", "Auswaerts_spiele": "away_games",
        "Saison_Auswaerts_km": "season_km",
    }
    kompass = kompass[list(columns)].rename(columns=columns)
    classic = classic[list(columns)].rename(columns=columns)
    clubs = classic.merge(kompass, on="team", suffixes=("_classic", "_kompass"), validate="one_to_one")
    if clubs.empty:
        return {}
    for model in ("classic", "kompass"):
        clubs[f"avg_trip_km_{model}"] = clubs[f"season_km_{model}"] / clubs[f"away_games_{model}"]
    clubs["extra_season_km"] = clubs["season_km_kompass"] - clubs["season_km_classic"]
    clubs["extra_trip_km"] = clubs["avg_trip_km_kompass"] - clubs["avg_trip_km_classic"]
    clubs = clubs.sort_values(["extra_season_km", "team"], ascending=[False, True])
    OUTPUT_CSV_DIR.mkdir(parents=True, exist_ok=True)
    clubs.assign(source_season=source_season, target_season=target_season).to_csv(
        OUTPUT_CSV_DIR / "kompass_regionalliga_travel_comparison.csv", index=False, encoding="utf-8", float_format="%.2f",
    )
    return {
        "clubs": clubs.to_dict("records"), "kompass_count": len(kompass), "classic_count": len(classic),
        "extra_season_km": float(clubs["extra_season_km"].mean()),
        "extra_trip_km": float(clubs["extra_trip_km"].mean()),
        "target_season": target_season,
    }


def render_classic_regionalliga(classic: Dict[str, Any]) -> str:
    if not classic.get("leagues"):
        return ""
    rows = []
    playoffs = []
    for name, league in classic["leagues"].items():
        cells = "".join(f'<td>{escape(", ".join(league[key])) or "–"}</td>'
                        for key in ("to_3liga", "from_3liga", "from_oberliga", "to_oberliga"))
        rows.append(f'<tr><th scope="row"><a href="{escape(league["rules_url"])}">{escape(name)}</a></th>'
                    f'<td>{league["target_size"]}</td>{cells}</tr>')
        if league["playoff_note"]:
            candidates = ", ".join(row["team"] for row in league["playoff_candidates"])
            winners = ", ".join(league["playoff_winners"])
            playoffs.append(f'<li><strong>{escape(name)}</strong> {escape(league["playoff_note"])} '
                            f'Teilnehmer: {escape(candidates)}. Angenommene Qualifikation: {escape(winners) or "keine"}.</li>')
    winner = escape(classic["playoff_winner_assumption"])
    west = classic["leagues"]["West"]
    west_note = (
        f'<p>West kommt auf {west["target_size"]} Vereine. Bei {len(west["from_3liga"])} Zugängen aus der 3. Liga '
        f'steigen nach dem <a href="{escape(west["rules_url"])}">WDFV-Regelwerk</a> vier Mannschaften in die Oberligen ab.</p>'
        if west["target_size"] > 18 else ""
    )
    return (
        '<section class="card jump-target" id="classic-regionalliga">'
        '<h2>Auf- und Abstieg in den fünf klassischen Regionalligen</h2>'
        f'<p>Projektion aus den Tabellen der Saison {escape(classic["source_season"])} '
        f'(Stand {format_week_date(classic["generated_at"][:10])}). Für das Duell um den vierten Aufstieg in die 3. Liga '
        f'wird ein Sieg der Regionalliga {winner} angenommen. Die Projektion setzt die Zulassung der sportlich '
        'qualifizierten Mannschaften voraus und berücksichtigt bekannte Abstiegs-Overrides.</p>'
        '<div class="history-scroll"><table class="league-table history-table"><thead><tr><th>Staffel</th>'
        '<th>Teams</th><th>Aufstieg in die 3. Liga</th><th>Abstieg aus der 3. Liga</th>'
        '<th>Aufstieg aus der Oberliga</th><th>Abstieg in die Oberliga</th></tr></thead><tbody>'
        + "".join(rows) + '</tbody></table></div>' + west_note +
        '<details><summary>Annahmen für Aufstiegsrunden und Relegation</summary><ul>'
        + "".join(playoffs) + '</ul></details></section>'
    )


def render_regionalliga_travel_comparison(comparison: Dict[str, Any]) -> str:
    if not comparison:
        return ""
    clubs = sorted(comparison["clubs"], key=lambda row: (-row["extra_trip_km"], row["team"]))
    count = len(clubs)
    pool = (f'Dieselben {count} Vereine spielen in beiden Modellen.'
            if count == comparison["kompass_count"] == comparison["classic_count"]
            else f'Der Vergleich umfasst {count} gemeinsame Vereine aus {comparison["kompass_count"]} Kompass-'
                 f' und {comparison["classic_count"]} klassischen Regionalligisten.')
    rows = []
    for row in clubs:
        rows.append(
            f'<tr><th scope="row">{escape(row["team"])}</th>'
            f'<td>{escape(row["division_classic"])} → {escape(row["division_kompass"])}</td>'
            f'<td>{row["away_games_classic"]} → {row["away_games_kompass"]}</td>'
            f'<td>{format_travel_km(row["season_km_classic"])}</td>'
            f'<td>{format_travel_km(row["season_km_kompass"])}</td>'
            f'<td>{format_travel_km(row["extra_season_km"], signed=True)}</td>'
            f'<td>{format_travel_km(row["avg_trip_km_classic"])}</td>'
            f'<td>{format_travel_km(row["avg_trip_km_kompass"])}</td>'
            f'<td>{format_travel_km(row["extra_trip_km"], signed=True)}</td></tr>'
        )
    cards = render_travel_differences([row["extra_season_km"] for row in clubs],
                                      [row["extra_trip_km"] for row in clubs])
    return (
        '<section class="card jump-target" id="regionalliga-travel"><h3>Kompassmodell und klassische Regionalliga</h3>'
        f'<p>Vier Kompassstaffeln (Rank 1) und fünf klassische Regionalligen in der Projektion '
        f'{escape(comparison["target_season"])}. {pool}</p>'
        '<p>Jede Fahrt zählt als Hin- und Rückweg auf Basis der Stadionluftlinie. Die Saisondifferenz enthält '
        'die unterschiedlichen Spielzahlen. Die Differenz pro Fahrt vergleicht die durchschnittliche Strecke '
        'bei gleicher Gewichtung je Verein. Die Differenz ist Kompassmodell minus klassische Regionalliga.</p>' + cards +
        f'<details><summary>Reisedistanzen aller {count} Vereine</summary><div class="history-scroll">'
        '<table class="league-table history-table"><thead><tr><th>Verein</th><th>Staffel klassisch → Kompass</th>'
        '<th>Auswärtsspiele klassisch → Kompass</th><th>Saison klassisch</th><th>Saison Kompass</th>'
        '<th>Δ Saison</th><th>Ø Fahrt klassisch</th><th>Ø Fahrt Kompass</th><th aria-sort="descending">Δ je Fahrt</th>'
        '</tr></thead><tbody>' + "".join(rows) + '</tbody></table></div></details></section>'
    )


def build_third_tier_map(teams, grounds, variant, out_path: Path) -> None:
    stadiums = {}
    for row in teams:
        ground = grounds[row["team"]]
        stadiums.setdefault((ground["lat"], ground["lon"]), []).append(row)

    size = variant["teams"]
    title = f'3. Liga · {variant["title"]} · 3. Ebene'
    center = [sum(point[axis] for point in stadiums) / len(stadiums) for axis in (0, 1)]
    map_view = folium.Map(location=center, zoom_start=6, zoom_snap=0.25, tiles=None)
    add_basemap(map_view)

    shared_color = "#2459a6"
    added_color = "#b54812"
    additional_legend = (f'<br><span aria-hidden="true" style="color:{added_color}">●</span> Nur bei 22 Teams'
                         if size == 22 else "")
    legend = f'<span aria-hidden="true" style="color:{shared_color}">●</span> In beiden Kadern{additional_legend}'

    for point, clubs in stadiums.items():
        club_details = []
        for club in clubs:
            total = club[f"season_{size}_km"]
            if total is None:
                continue
            is_addition = club["season_20_km"] is None
            color = added_color if is_addition else shared_color
            label = escape(club["team"]) + (" · nur bei 22 Teams" if is_addition else "")
            detail = (
                f'<strong>{label}</strong><br>{escape(club["stadium"])}<br>{escape(club["origin"])}'
                f'<br>Saisondistanz: {format_travel_km(total)}'
                f'<br>Ø Auswärtsfahrt: {format_travel_km(club[f"avg_trip_{size}_km"])}'
            )
            if size == 22 and not is_addition:
                detail += f'<br>Mehrkilometer: {format_travel_km(club["extra_km"], signed=True)}'
            club_details.append((color, label, detail))
        if len(club_details) > 1:
            shared_stadium_marker(point, club_details).add_to(map_view)
        elif club_details:
            color, label, detail = club_details[0]
            folium.CircleMarker(
                location=point, radius=8 if color == added_color else 6, color=color,
                fill=True, fill_color=color, fill_opacity=0.9,
                popup=folium.Popup(detail, max_width=300),
                tooltip=label,
            ).add_to(map_view)
    add_map_layout(map_view, title, legend)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    map_view.save(str(out_path))
    out_path.write_text("\n".join(line.rstrip() for line in out_path.read_text(encoding="utf-8").splitlines()) + "\n",
                        encoding="utf-8")


def build_third_tier_report(source_season: str) -> Dict[str, Any]:
    path = Path(TRANSITIONS_JSON)
    if not path.exists():
        return {}
    projection = json.loads(path.read_text(encoding="utf-8")).get("models", {}).get(THIRD_TIER_MODEL_ID, {})
    if projection.get("source_season") != source_season:
        return {}
    if "unavailable" in projection:
        return projection
    grounds = load_verified_stadiums(source_season)
    missing = [row["team"] for row in projection["standard"] + projection["additions"] if row["team"] not in grounds]
    if missing:
        print(f"[Warnung] Drittliga-Vergleich ohne bestätigte Heimstadien für: {', '.join(missing)}")
        return {"unavailable": "Heimstadien fehlen für " + ", ".join(missing)}
    comparison = compare_travel(projection, grounds)
    comparison["map_href"] = "kompass_third_tier_map.html"
    comparison["map_variants"] = []
    for variant in comparison["variants"]:
        size = variant["teams"]
        variant_id = f"third_tier_{size}"
        map_name = f"kompass_{variant_id}_map.html"
        build_third_tier_map(comparison["teams"], grounds, variant, OUTPUT_HTML_DIR / map_name)
        frame = pd.DataFrame([
            {"Verein": row["team"], "Liga": "3. Liga", "lat": grounds[row["team"]]["lat"],
             "lon": grounds[row["team"]]["lon"]}
            for row in comparison["teams"] if row[f"season_{size}_km"] is not None
        ])
        map_variant = build_variant_payload(
            variant_id, f'3. Liga · {variant["title"]}', map_name, frame, *compute_metrics(frame),
            note=f'{variant["away_games"]} Auswärtsspiele je Verein. '
                 'Die Karten-Popups und der Reisevergleich enthalten Hin- und Rückwege.',
        )
        for row in comparison["teams"]:
            if row["team"] in map_variant["club_lookup"]:
                map_variant["club_lookup"][row["team"]].update(
                    season_km=row[f"season_{size}_km"], avg_km=row[f"avg_trip_{size}_km"],
                )
        map_variant["overall_avg_km"] = variant["avg_trip_km"]
        comparison["map_variants"].append(map_variant)
    baseline, expanded = comparison["map_variants"]
    create_compare_html(baseline["map_html"], expanded["map_html"], str(OUTPUT_HTML_DIR / comparison["map_href"]),
                        baseline["map_label"], expanded["map_label"])
    OUTPUT_CSV_DIR.mkdir(parents=True, exist_ok=True)
    for key, name in (("teams", "per_club"), ("variants", "summary")):
        frame = pd.DataFrame(comparison[key]).assign(source_season=source_season)
        frame.to_csv(OUTPUT_CSV_DIR / f"kompass_third_tier_{name}.csv",
                     index=False, encoding="utf-8", float_format="%.2f")
    return comparison


def render_third_tier_rules(comparison: Dict[str, Any]) -> str:
    if not comparison or "unavailable" in comparison:
        return ""
    kept, promoted = (escape(row["team"]) for row in comparison["additions"])
    return (
        '<section class="card"><h2>3. Liga mit 20 oder 22 Teams</h2>'
        f'<p>Beide Kader sind Projektionen aus den Tabellen der Saison {escape(comparison["source_season"])} '
        f'(Stand {format_week_date(comparison["generated_at"][:10])}). In beiden Fällen kommen zwei Absteiger '
        f'aus der <a href="{escape(comparison["second_bundesliga_source"])}">2. Bundesliga</a> in die 3. Liga '
        'und zwei Drittligisten steigen auf. Der Zweitligist hält in der Relegation die Klasse.</p>'
        f'<p>Im geltenden Modus steigen vier Drittligisten ab und vier Regionalligisten auf. Für das Aufstiegsduell '
        f'wird ein Sieg von Regionalliga {escape(comparison["playoff_winner_assumption"])} angenommen. '
        f'Der <a href="{BFV_PROPOSAL_URL}">BFV-Antrag</a> sieht zum Sommer 2028 drei Absteiger und fünf direkte '
        f'Aufsteiger vor. In dieser Simulation kommen so <strong>{kept}</strong> (Platz 17) und '
        f'<strong>{promoted}</strong> (fünfter Regionalliga-Aufsteiger) hinzu. Danach sind fünf Absteiger pro Saison vorgesehen.</p>'
        f'<p><a href="{escape(comparison["map_href"])}" target="_blank" rel="noopener">Kartenvergleich öffnen</a></p>'
        '</section>'
    )


def render_third_tier(comparison: Dict[str, Any]) -> str:
    if not comparison:
        return ""
    section = '<section class="card jump-target" id="third-tier"><h3>3. Liga mit 20 oder 22 Teams</h3>'
    if "unavailable" in comparison:
        return section + f'<p>Vergleich nicht verfügbar. {escape(comparison["unavailable"])}</p></section>'

    variants = []
    for row in comparison["variants"]:
        variants.append(
            f'<tr><th scope="row">{escape(row["title"])}</th><td>{row["away_games"]}</td>'
            f'<td>{format_travel_km(row["league_km"])}</td><td>{format_travel_km(row["avg_season_km"])}</td>'
            f'<td>{format_travel_km(row["avg_trip_km"])}</td></tr>'
        )
    team_distances = [
        (row, row["avg_trip_22_km"] - row["avg_trip_20_km"] if row["avg_trip_20_km"] is not None else None)
        for row in comparison["teams"]
    ]
    team_distances.sort(key=lambda item: (item[1] is None, -(item[1] or 0), item[0]["team"]))
    teams, season_differences, trip_differences = [], [], []
    for row, trip_difference in team_distances:
        origin = escape(row["origin"])
        if row.get("rank") is not None:
            origin += f' · Platz {row["rank"]}'
        if row["extra_km"] is None:
            origin += " · nur bei 22 Teams"
        if trip_difference is not None:
            season_differences.append(row["extra_km"])
            trip_differences.append(trip_difference)
        teams.append(
            f'<tr><th scope="row">{escape(row["team"])}</th><td>{origin}</td><td>{escape(row["stadium"])}</td>'
            f'<td>{format_travel_km(row["season_20_km"])}</td><td>{format_travel_km(row["season_22_km"])}</td>'
            f'<td>{format_travel_km(row["extra_km"], signed=True)}</td><td>{format_travel_km(row["avg_trip_20_km"])}</td>'
            f'<td>{format_travel_km(row["avg_trip_22_km"])}</td>'
            f'<td>{format_travel_km(trip_difference, signed=True)}</td></tr>'
        )
    return (
        section +
        '<p>Jede Auswärtsfahrt entspricht der doppelten Luftlinie zwischen den Heimstadien der Quellsaison. '
        'Die Saisonwerte summieren alle 19 bzw. 21 Fahrten pro Team.</p>'
        f'<p>Die Mehrkilometer beziehen sich auf die {len(season_differences)} Teams in beiden Kadern.</p>'
        + render_travel_differences(season_differences, trip_differences) +
        '<div class="history-scroll"><table class="league-table history-table"><thead><tr><th>Variante</th>'
        '<th>Auswärtsspiele je Team</th><th>Gesamtdistanz Liga</th><th>Ø Saisondistanz je Team</th>'
        '<th>Ø Auswärtsfahrt</th></tr></thead><tbody>' + "".join(variants) + '</tbody></table></div>'
        '<details><summary>Reisedistanzen je Verein</summary><div class="history-scroll">'
        '<table class="league-table history-table"><thead><tr><th>Verein</th><th>Herkunft</th><th>Heimstadion</th>'
        '<th>Saison · 20 Teams</th><th>Saison · 22 Teams</th><th>Mehrkilometer</th><th>Ø Fahrt · 20 Teams</th>'
        '<th>Ø Fahrt · 22 Teams</th><th aria-sort="descending">Δ je Fahrt</th></tr></thead><tbody>'
        + "".join(teams) + '</tbody></table></div></details></section>'
    )


def render_stat_cards(cards) -> str:
    return '<div class="summary-grid">' + "".join(
        f'<div class="summary-card"><span>{escape(str(label))}</span><strong>{escape(str(value))}</strong>'
        f'<small>{escape(str(note))}</small></div>' for label, value, note in cards
    ) + '</div>'


def render_overview(page_data: Dict[str, Any]) -> str:
    scenarios = (
        ("3. Ebene", (
            ("third_tier_20", "Klassische 3. Liga · 20 Teams"),
            ("third_tier_22", "3. Liga im 22/5-Modell"),
        )),
        ("4. Ebene", (
            ("current_regionalliga", "Klassische Regionalligen"),
            ("rank1", "Kompassmodell · 4 × 20"),
            ("fourth_tier_fixed", "Neue 4. Liga · feste Blöcke"),
            ("fourth_tier_optimized", "Neue 4. Liga · geografisch optimiert"),
        )),
        ("5. Ebene", (
            ("future_regionalliga", "Regionalligen unter der neuen 4. Liga"),
        )),
    )
    variants = {variant["id"]: variant for variant in page_data.get("variants", [])}
    groups = []
    for level, items in scenarios:
        rows = []
        for variant_id, label in items:
            variant = variants.get(variant_id)
            if not variant:
                continue
            games = sorted({club["away_games"] for club in variant.get("club_lookup", {}).values()})
            away_games = "–" if not games else str(games[0]) if len(games) == 1 else f"{games[0]}–{games[-1]}"
            rows.append(
                f'<tr><th scope="row"><button type="button" class="overview-scenario-link" data-variant="{variant_id}">'
                f'{escape(label)}</button></th><td>{away_games}</td>'
                f'<td><strong>{format_travel_km(variant["overall_avg_km"])}</strong></td></tr>'
            )
        if rows:
            groups.append(f'<tbody><tr class="overview-tier"><th scope="rowgroup" colspan="3">{level}</th></tr>'
                          + "".join(rows) + '</tbody>')
    if not groups:
        return ""
    return (
        '<details class="details-section" id="overview-travel"><summary>Ø Auswärtsfahrt nach Modell vergleichen</summary>'
        '<div class="details-body">'
        '<p>Hin und zurück auf Basis der Stadionluftlinie. Die Werte mitteln die Vereinsdurchschnitte.</p>'
        '<div class="history-scroll"><table class="league-table"><thead><tr>'
        '<th scope="col">Szenario</th><th scope="col">Auswärtsspiele je Verein</th>'
        '<th scope="col">Ø km je Fahrt</th></tr></thead>' + "".join(groups) +
        '</table></div></div></details>'
    )


def create_index_html(page_data: Dict[str, Any], out_html: str) -> None:
    client_data = {key: value for key, value in page_data.items()
                   if key not in {"third_tier", "regionalliga_travel", "classic_regionalliga"}}
    variants = page_data.get("variants", [])
    archived = [v for v in variants if v.get("model_id") in {"third_tier", "fourth_tier"}]
    primary = [v for v in variants if v["id"] in {"rank1", "current_regionalliga"}]
    benchmarks = [v for v in variants if v not in primary + archived]
    client_data["variants"] = primary
    client_data.pop("fourth_tier", None)
    payload = json.dumps(client_data, ensure_ascii=False).replace("<", "\\u003c")
    html = """<!doctype html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Regionalliga-Kompass · Projektion und Qualifikation</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet@1.9.3/dist/leaflet.css">
  <script defer src="https://cdn.jsdelivr.net/npm/leaflet@1.9.3/dist/leaflet.js"></script>
  <script>
    (() => {
      const goatCounterSite = "https://cmaidev.goatcounter.com";
      const path = "/Regionalliga_Kompass/";
      if (!goatCounterSite || location.origin !== "https://cmaidev.github.io" ||
          ![path, path + "index.html"].includes(location.pathname) || window.self !== window.top) return;

      window.goatcounter = { path };
      const script = document.createElement("script");
      script.dataset.goatcounter = goatCounterSite + "/count";
      script.src = "https://gc.zgo.at/count.js";
      script.async = true;
      document.head.appendChild(script);
    })();
  </script>
  <style>
    :root {
      --bg: #f3f5f4;
      --card: #ffffff;
      --text: #182e30;
      --muted: #526667;
      --accent: #146454;
      --border: #dce5e1;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", Tahoma, Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.6;
    }
    main {
      max-width: 1280px;
      margin: 0 auto;
      padding: 28px 28px 36px;
    }
    h1, h2, h3 {
      margin: 0 0 10px;
      line-height: 1.2;
    }
    h1 { font-size: clamp(2rem, 4vw, 3.2rem); letter-spacing: -0.045em; }
    h2 { font-size: 1.45rem; letter-spacing: -0.025em; }
    h3 { font-size: 1.05rem; }
    p { margin: 0 0 14px; color: var(--muted); }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 24px;
      margin-bottom: 20px;
      box-shadow: 0 3px 16px #182e3004;
    }
    .score-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
    }
    .score-card,
    .model-item,
    .chart-row {
      font: inherit;
      color: inherit;
    }
    .score-card {
      width: 100%;
      text-align: left;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px;
      background: #fff;
      cursor: pointer;
    }
    .score-card.active,
    .model-item.active {
      border-color: var(--model-color, var(--accent));
      box-shadow: 0 0 0 1px var(--model-color, var(--accent));
    }
    .score-card h3 {
      font-size: 1rem;
      margin-bottom: 8px;
    }
    .score-card .best-for {
      min-height: 2.6em;
      margin-bottom: 10px;
    }
    .metric-row {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      border-top: 1px solid var(--border);
      padding-top: 7px;
      margin-top: 7px;
      color: var(--muted);
      font-size: 0.9rem;
    }
    .metric-row strong {
      color: var(--text);
      text-align: right;
    }
    .map-frame {
      width: 100%;
      height: 65vh;
      min-height: 440px;
      max-height: 760px;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: #fff;
    }
    .map-model { --model-color: #146454; --model-soft: #edf5f1; }
    .map-model[data-model="fourth_tier"] { --model-color: #2459a6; --model-soft: #eff5ff; }
    .map-model[data-model="third_tier"] { --model-color: #7c4328; --model-soft: #fcf1e9; }
    .map-model[data-model="current"] { --model-color: #586575; --model-soft: #f1f4f7; }
    .model-switch { display: grid; grid-template-columns: repeat(auto-fit, minmax(145px, 1fr)); gap: 10px; margin-bottom: 16px; }
    .model-switch button { border: 1px solid var(--border); border-top: 3px solid var(--model-color); border-radius: 10px; padding: 13px; background: white; color: var(--text); text-align: left; font: inherit; cursor: pointer; }
    .model-switch strong, .model-switch small { display: block; }
    .model-switch small { color: var(--muted); font-size: 0.76rem; margin-top: 4px; }
    .model-switch button[aria-pressed="true"] { background: var(--model-soft); border-color: var(--model-color); box-shadow: 0 0 0 1px var(--model-color); }
    .variant-panel { padding: 10px 12px; border: 1px solid var(--border); border-radius: 10px; background: #fafcfb; margin-bottom: 10px; }
    .variant-level { display: flex; align-items: baseline; flex-wrap: wrap; gap: 10px; margin-top: 10px; }
    .variant-level:first-child { margin-top: 0; }
    .variant-level > strong { min-width: 75px; font-size: 0.8rem; color: var(--muted); }
    .variant-level .switch { margin-bottom: 0; flex: 1; }
    .active-map { border-left: 3px solid var(--model-color); padding-left: 14px; margin: 14px 0; }
    .active-map h3 { margin: 8px 0 4px; font-size: 1.15rem; }
    .active-map p { margin: 0; font-size: 0.8rem; }
    .model-tag { display: inline-block; color: var(--model-color); background: var(--model-soft); padding: 3px 8px; border-radius: 5px; font-size: 0.73rem; font-weight: 700; }
    .level-tag { color: var(--muted); font-size: 0.73rem; margin-left: 8px; }
    .score-card .model-tag, .model-item .model-tag { margin-bottom: 10px; }
    #active-map-distance { margin-bottom: 8px; color: var(--text); font-size: 0.88rem; font-weight: 600; }
    #map-section .map-heading { margin-bottom: 10px; }
    #variant-note, #active-model-description { font-size: 0.86rem; }
    #variant-note:empty { display: none; }
    .map-links { display: flex; flex-wrap: wrap; gap: 8px 18px; font-size: 0.88rem; }
    .map-links p { margin: 0; }
    .switch {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 10px;
    }
    .switch button {
      border: 1px solid var(--border);
      background: #fff;
      color: var(--text);
      border-radius: 999px;
      padding: 6px 12px;
      cursor: pointer;
      font-size: 0.92rem;
    }
    .switch button.active {
      background: var(--model-color, var(--accent));
      color: #fff;
      border-color: var(--model-color, var(--accent));
    }
    .switch button.benchmark {
      color: var(--muted);
      border-style: dashed;
    }
    .switch button.benchmark.active {
      color: #fff;
      border-style: solid;
    }
    .meta {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 10px;
    }
    .meta div {
      background: #fff;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 12px;
      color: var(--muted);
    }
    .meta strong {
      display: block;
      color: var(--text);
      margin-bottom: 4px;
    }
    .selection ul {
      margin: 0;
      padding-left: 18px;
    }
    .selection li {
      margin-bottom: 4px;
      color: var(--muted);
    }
    .model-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }
    .model-item {
      width: 100%;
      text-align: left;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px;
      background: #fff;
      cursor: pointer;
    }
    .model-item h3 {
      margin-bottom: 8px;
      font-size: 1rem;
    }
    .model-item p:last-child {
      margin-bottom: 0;
    }
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
      gap: 12px;
    }
    .chart-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr));
      gap: 12px;
    }
    .chart-row {
      width: 100%;
      display: grid;
      grid-template-columns: 104px 1fr 74px;
      gap: 8px;
      align-items: center;
      border: 0;
      background: transparent;
      padding: 5px 0;
      text-align: left;
      cursor: pointer;
      color: var(--muted);
    }
    .chart-row.active {
      color: var(--text);
      font-weight: 600;
    }
    .bar-track {
      height: 9px;
      border-radius: 999px;
      background: #e7edf5;
      overflow: hidden;
    }
    .bar-fill {
      height: 100%;
      border-radius: inherit;
      background: var(--accent);
    }
    .takeaways ul {
      margin: 0;
      padding-left: 18px;
    }
    .takeaways li {
      margin-bottom: 6px;
      color: var(--muted);
    }
    .club-search {
      display: grid;
      grid-template-columns: minmax(220px, 360px) 1fr;
      gap: 12px;
      align-items: start;
    }
    .club-search input {
      width: 100%;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 12px;
      font: inherit;
      color: var(--text);
      background: #fff;
    }
    .club-result {
      color: var(--muted);
    }
    .club-result h3 {
      color: var(--text);
      margin-bottom: 6px;
    }
    .club-result table {
      margin-top: 8px;
    }
    .club-assignment-groups {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 210px), 1fr));
      gap: 8px;
      margin-top: 10px;
    }
    .club-assignment-group {
      padding: 8px 10px;
      border-left: 3px solid var(--model-color);
      border-radius: 6px;
      background: var(--model-soft);
    }
    .club-assignment-group h4 {
      margin: 0 0 3px;
      color: var(--model-color);
    }
    .club-assignment-group ul {
      list-style: none;
      margin: 0;
      padding: 0;
      font-size: 0.88rem;
    }
    .club-assignment-group li {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      column-gap: 8px;
    }
    .club-assignment-group li strong { color: var(--text); }
    .clubs-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr));
      gap: 12px;
    }
    .details-section {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      margin-top: 14px;
    }
    .details-section > summary {
      cursor: pointer;
      padding: 14px;
      font-weight: 600;
      color: var(--text);
    }
    .details-section[open] > summary {
      border-bottom: 1px solid var(--border);
    }
    .details-body {
      padding: 0 14px 14px;
    }
    .details-body h2 {
      margin-top: 18px;
    }
    .league-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.94rem;
    }
    .league-table th,
    .league-table td {
      border-bottom: 1px solid var(--border);
      padding: 10px 12px;
      text-align: left;
      color: var(--muted);
      vertical-align: top;
    }
    .league-table th {
      color: var(--text);
      font-weight: 600;
    }
    .league-table td:first-child,
    .league-table th:first-child {
      width: 34px;
    }
    .history-scroll { overflow-x: auto; margin: 10px 0 16px; }
    .stats-grid .history-scroll { margin: 0; }
    .history-table td:first-child,
    .history-table th:first-child { width: auto; min-width: 170px; }
    #projection-history details { margin-top: 12px; }
    #projection-history summary { cursor: pointer; font-weight: 600; }
    #projection-history .meta { margin-bottom: 14px; }
    #weekly-history details { margin-top: 12px; }
    #weekly-history summary { cursor: pointer; font-weight: 600; }
    #weekly-history .meta { margin-bottom: 14px; }
    .weekly-controls { display: flex; flex-wrap: wrap; gap: 18px; margin: 14px 0; }
    .weekly-controls select { display: block; padding: 9px 12px; font: inherit; max-width: 100%; border: 1px solid var(--border); border-radius: 9px; background: white; color: var(--text); }
    .weekly-date { border: 0; background: none; color: var(--accent); cursor: pointer; font: inherit; padding: 0; }
    .weekly-picked { background: #edf5f1; }
    [hidden] { display: none !important; }
    html { scroll-behavior: smooth; scroll-padding-top: 88px; }
    button, input, select, a { -webkit-tap-highlight-color: transparent; }
    button:focus-visible, input:focus-visible, select:focus-visible, a:focus-visible, summary:focus-visible {
      outline: 3px solid #d28c40; outline-offset: 3px;
    }
    button { touch-action: manipulation; }
    .page-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 28px; margin-bottom: 18px; }
    .page-header #subtitle { max-width: 680px; margin: 12px 0 0; }
    .eyebrow { font-size: 0.72rem; font-weight: 700; letter-spacing: 0.14em; color: var(--accent); margin-bottom: 10px; }
    .season-badge { border-left: 3px solid var(--accent); padding: 8px 0 8px 18px; white-space: nowrap; }
    .season-badge strong { display: block; font-size: 1.15rem; }
    .season-badge small { color: var(--muted); }
    .page-nav { position: sticky; top: 10px; z-index: 1001; display: flex; gap: 5px; width: fit-content; max-width: 100%; margin: 0 0 18px; padding: 5px; border: 1px solid var(--border); border-radius: 12px; background: #fffffff5; box-shadow: 0 5px 20px #182e3008; }
    .page-nav a { padding: 9px 20px; border-radius: 8px; color: var(--muted); font-weight: 600; font-size: 0.9rem; white-space: nowrap; }
    .page-nav a[aria-current="page"] { background: var(--text); color: white; }
    .page-nav a:hover { text-decoration: none; background: #eaf0ed; }
    .page-nav a[aria-current="page"]:hover { background: var(--text); }
    .jump-target { scroll-margin-top: 85px; }
    .travel-links { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }
    #regionalliga-travel .summary-grid, #third-tier .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    #club-share-link { margin-top: 12px; }
    #club-share-link[hidden] { display: none; }
    .section-heading { display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 18px; }
    .section-heading h2, .section-heading h3, .section-heading p { margin-bottom: 0; }
    .section-heading .eyebrow { margin-bottom: 6px; }
    .section-intro { max-width: 800px; margin-bottom: 24px; }
    .status-pill { display: inline-block; border-radius: 7px; padding: 5px 10px; background: #e8f1ed; color: var(--accent); font-size: 0.8rem; font-weight: 600; white-space: nowrap; }
    .summary-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 22px; }
    .summary-card { display: flex; flex-direction: column; gap: 9px; background: white; border: 1px solid var(--border); border-radius: 14px; padding: 21px; }
    .summary-card > span { color: var(--muted); font-size: 0.82rem; font-weight: 600; }
    .summary-card > strong { font-size: clamp(1.4rem, 2.4vw, 2rem); line-height: 1.2; letter-spacing: -0.04em; font-variant-numeric: tabular-nums; }
    .summary-card > small { color: var(--muted); font-size: 0.76rem; margin-top: auto; }
    #overview-travel { margin: 0 0 20px; }
    #overview-travel > .details-body { padding-top: 12px; }
    #overview-travel .overview-tier th { background: #e8f0ec; color: var(--accent); }
    #overview-travel td { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
    #overview-travel th[scope="col"]:not(:first-child) { text-align: right; }
    .overview-scenario-link { padding: 0; border: 0; background: none; color: var(--accent); font: inherit; text-align: left; cursor: pointer; }
    .overview-scenario-link:hover { text-decoration: underline; }
    .weekly-callout { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 20px 24px; background: #e8f0ec; border-radius: 14px; margin: 20px 0 0; }
    .weekly-callout p { margin: 3px 0 0; font-size: 0.88rem; }
    .button-link, .step-button { display: inline-block; padding: 9px 14px; border: 1px solid var(--border); border-radius: 9px; background: white; color: var(--accent); font: inherit; font-weight: 600; cursor: pointer; white-space: nowrap; }
    .button-link:hover, .step-button:hover { background: #f4f8f5; text-decoration: none; }
    .step-button:disabled { opacity: 0.4; cursor: default; }
    .caption { font-size: 0.82rem; margin-top: 12px; }
    .weekly-chart { display: flex; align-items: stretch; gap: 8px; overflow-x: auto; padding: 12px 0; }
    .week-bar { flex: 1 0 62px; display: flex; flex-direction: column; align-items: center; gap: 8px; border: 1px solid transparent; border-radius: 10px; padding: 8px; background: transparent; color: var(--muted); font: inherit; font-size: 0.78rem; cursor: pointer; }
    .week-bar strong { font-size: 1rem; color: var(--text); }
    .week-bar:hover, .week-bar[aria-pressed="true"] { border-color: var(--border); background: #eff5f1; }
    .week-bar-track { height: 110px; width: 28px; display: flex; align-items: end; border-radius: 6px; background: #edf2ef; }
    .week-bar-track > span { width: 100%; border-radius: 5px; background: #70a695; min-height: 3px; }
    .week-bar[aria-pressed="true"] .week-bar-track > span { background: var(--accent); }
    .weekly-controls { align-items: end; gap: 12px; }
    .weekly-controls label { color: var(--muted); font-size: 0.8rem; font-weight: 600; min-width: 0; }
    #weekly-source-table td:first-child, #weekly-source-table th:first-child { min-width: 48px; width: 48px; }
    #weekly-source-table td:nth-child(2) { min-width: 180px; }
    .table-window { max-height: 560px; }
    .table-window thead th { position: sticky; top: 0; background: #f4f7f5; z-index: 1; }
    .weekly-changes { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 22px; }
    .change-list { background: #f5f8f6; border-radius: 10px; padding: 16px; font-size: 0.85rem; }
    .change-list ul { margin: 8px 0 0; padding-left: 17px; color: var(--muted); }
    .change-list small { display: block; color: var(--muted); }
    .details-section { margin-bottom: 20px; }
    .details-section > summary { padding: 18px 22px; }
    .details-body { padding: 16px 22px 22px; }
    details summary { cursor: pointer; font-weight: 600; }
    .model-intro { margin-bottom: 22px; }
    .map-heading a { font-size: 0.86rem; white-space: nowrap; }
    .note { background: transparent; border: 0; padding: 12px 0 0; font-size: 0.76rem; }
    @media (max-width: 980px) { .summary-grid, .model-switch { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    @media (max-width: 720px) {
      main { padding: 16px 12px; overflow-wrap: anywhere; }
      .card, .details-body, .details-section > summary { padding: 14px; }
      .card, .club-result, .meta > div { min-width: 0; }
      .meta { grid-template-columns: 1fr; }
      .page-header { flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
      .page-header .eyebrow { display: none; }
      .page-header #subtitle { margin-top: 6px; font-size: 0.88rem; line-height: 1.35; }
      .season-badge { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 6px; padding: 0 0 0 8px; line-height: 1.25; }
      .page-nav { width: 100%; justify-content: stretch; top: 4px; margin-bottom: 14px; background: white; }
      .page-nav a { display: grid; place-items: center; flex: 1; white-space: normal; text-align: center; padding: 6px 4px; font-size: 0.82rem; }
      .page-nav a, button, .button-link, .weekly-controls select { min-height: 44px; }
      .button-link, .status-pill { white-space: normal; }
      .summary-grid { gap: 8px; }
      .summary-card { padding: 12px; }
      .weekly-callout { align-items: flex-start; flex-direction: column; }
      .section-heading { flex-wrap: wrap; }
      .weekly-changes { grid-template-columns: 1fr; }
      .weekly-controls { gap: 8px; }
      .weekly-controls label { max-width: 100%; }
      .weekly-controls select { font-size: 1rem; padding: 8px; }
      .step-button { padding: 8px; }
      .week-bar { flex-basis: 54px; padding: 6px; }
      .map-frame { display: block; height: 58vh; height: 58svh; min-height: 350px; }
      .model-switch { gap: 6px; margin-bottom: 8px; }
      .model-switch button { padding: 7px 8px; font-size: 0.86rem; }
      .model-switch small { display: none; }
      .variant-panel { padding: 6px 8px; }
      .switch button { flex: 1 1 110px; padding: 6px 8px; border-radius: 12px; font-size: 0.85rem; }
      .variant-level { display: block; }
      .variant-level > strong { display: block; margin-bottom: 7px; }
      .history-scroll { overscroll-behavior-x: contain; }
      .history-scroll:has(.history-table) { max-height: 65vh; max-height: 65svh; }
      .history-table thead { --row-color: #f4f7f5; }
      .history-table thead th { position: sticky; top: 0; z-index: 1; background: var(--row-color); }
      .history-table tbody tr:nth-child(even) { --row-color: #f8faf9; background: var(--row-color); }
      .league-table { font-size: 0.86rem; overflow-wrap: normal; font-variant-numeric: tabular-nums; }
      .league-table th, .league-table td { padding: 8px; }
      .history-table :is(td, th):first-child, #weekly-source-table td:nth-child(2) { min-width: min(36vw, 150px); }
      .history-table:not(#weekly-source-table) tr > :first-child:not([colspan]),
      #weekly-source-table tr > :nth-child(2) {
        position: sticky; left: 0; background: var(--row-color, white); box-shadow: 1px 0 var(--border);
        max-width: 40vw; overflow-wrap: anywhere;
      }
      .history-table thead tr > :first-child, #weekly-source-table thead tr > :nth-child(2) { z-index: 2; }
      .history-table tbody tr.weekly-picked { --row-color: #edf5f1; background: var(--row-color); }
      #overall-table tr > :first-child, #overview-travel tr > :first-child { width: auto; }
      .stats-grid .card { padding: 10px; }
      .stats-grid .league-table td:nth-child(2) { min-width: 90px; }
    }
    @media (max-width: 840px) {
      .page-nav { width: 100%; }
      .page-nav a { padding-inline: 5px; flex: 1; text-align: center; }
    }
    @media (max-width: 680px) {
      .page-nav { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .page-nav a { font-size: clamp(0.73rem, 3.2vw, 0.85rem); padding-inline: 0; }
      html { scroll-padding-top: 120px; }
    }
    @media (max-width: 600px) {
      .jump-target { scroll-margin-top: 0; }
      .weekly-controls label:has(#weekly-date) { order: -1; flex-basis: 100%; }
      .step-button, #weekly-date { flex: 1; width: 100%; }
      #regionalliga-travel .summary-grid, #third-tier .summary-grid { grid-template-columns: 1fr; }
    }
    .dashboard-controls { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin: 12px 0 16px; }
    .dashboard-controls label { flex: 1 1 180px; min-width: 0; font-size: .86rem; font-weight: 600; }
    .dashboard-controls select, .primary-action { display: block; width: 100%; min-height: 44px; margin-top: 5px;
      border: 1px solid var(--border); padding: 9px; border-radius: 9px; font: 1rem "Segoe UI", sans-serif;
      background: white; color: var(--text); }
    .primary-action { width: auto; background: var(--accent); color: white; cursor: pointer; padding: 10px 18px; }
    .timeline { display: flex; gap: 3px; margin: 10px 0; }
    .timeline span { flex: 1; height: 18px; border-radius: 3px; background: #dce5e1; }
    .timeline [data-group="Nord"] { background: #2563eb; }
    .timeline [data-group="Ost"] { background: #16a34a; }
    .timeline [data-group="Süd"] { background: #e48b0a; }
    .timeline [data-group="West"] { background: #dc2626; }
    .outcome { display: inline-block; padding: 3px 8px; border-radius: 6px; background: #edf2f0; font-weight: 600; }
    .outcome.in { background: #d8f0e5; color: #14503d; }
    .outcome.up { background: #deebff; color: #184588; }
    .outcome.out { background: #fbe5e1; color: #873527; }
    .qual-table tr > :nth-child(2) { min-width: 84px; }
    .qual-table tr > :last-child { min-width: 120px; }
    .club-result { min-width: 0; }
    .club-result .league-table th:first-child { width: auto; }
    .club-result h4 { margin: 18px 0 6px; }
    .club-result details { margin: 14px 0; }
    .club-result .caption { margin-top: 6px; }
    #sim-output { margin-top: 12px; }
    #sim-output:empty { display: none; }
    #simulator h4 { margin: 18px 0 6px; }
    #simulator button { min-height: 44px; }
    #simulator .primary-action:disabled { opacity: .5; cursor: default; }
    #pair-examples { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 10px; }
    .sim-filter, #pair-examples label { display: flex; align-items: center; gap: 10px; cursor: pointer; font-size: .92rem; }
    .sim-filter { min-height: 44px; }
    #pair-examples label { padding: 12px; border: 1px solid var(--border); border-radius: 10px; }
    #derby-picker input { width: 18px; height: 18px; flex: none; margin: 0; accent-color: var(--accent); }
    #pair-examples label:has(:checked) { border-color: var(--accent); background: #e7f5ee; }
    #pair-examples small { display: block; color: var(--muted); font-size: .85rem; margin-top: 5px; }
    #pair-selection { font-size: .92rem; }
    #pair-selection div, .sim-map-tools, .sim-map-tools > div, .sim-key {
      display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    #pair-selection div, .sim-map-tools { justify-content: space-between; }
    #pair-selection div { border-bottom: 1px solid var(--border); }
    #pair-selection span { flex: 1 1 170px; }
    #pair-selection button, .sim-map-tools button { background: white; border: 0; color: var(--accent);
      cursor: pointer; font: inherit; font-weight: 600; }
    .sim-map-tools { margin: 12px 0; }
    .sim-map-tools button { padding: 6px 12px; border: 1px solid var(--border); font-size: .9rem; border-radius: 9px; }
    .sim-map-tools button[aria-pressed=true] { color: white; background: var(--accent); }
    .scenario-map { height: clamp(320px, 52vh, 550px); width: 100%; isolation: isolate; border-radius: 12px; }
    .sim-pin span { display: grid; place-items: center; box-sizing: border-box; width: 100%; height: 100%;
      border-radius: 50%; border-style: solid; box-shadow: 0 0 0 2px white, 0 1px 5px #0007;
      font: bold 12px/1 "Segoe UI", sans-serif; color: #141f22; text-shadow: 0 0 3px white; }
    .sim-pin b { position: absolute; top: 50%; transform: translateY(-50%); pointer-events: none;
      background: #fffffff2; padding: 3px 6px; border-radius: 4px; white-space: nowrap; color: #182e31;
      box-shadow: 0 1px 4px #0003; font: 600 12px/1.3 "Segoe UI", sans-serif; }
    .sim-pin b[data-side="right"] { left: calc(100% + 5px); }
    .sim-pin b[data-side="left"] { right: calc(100% + 5px); }
    .sim-key { gap: 6px 14px; margin: 12px 0 0; font-size: .88rem; }
    .sim-key i { display: inline-block; height: 11px; width: 11px; margin-right: 5px; border-radius: 50%; }
    .rank-links { display: flex; gap: 6px 20px; flex-wrap: wrap; font-size: .9rem; }
    .rank-pickers label { flex-basis: 110px; }
    .rank-grid { display: grid; grid-template-columns: minmax(0, .85fr) minmax(0, 1.15fr); gap: 20px; }
    .rank-move { border-top: 1px solid var(--border); padding: 8px 0; font-size: .93rem; }
    .rank-grid .sim-map-tools { margin-top: 0; }
    .rank-grid button { min-height: 44px; }
    .rank-grid .scenario-map { height: clamp(320px, 42vh, 455px); }
    #objectives .objective-table td, #objectives .objective-table th { font-variant-numeric: tabular-nums; }
    #objectives .objective-table tr > :not(:first-child) { text-align: right; white-space: nowrap; }
    #objectives .objective-table tr > :first-child { width: auto; min-width: 90px; }
    #objectives .objective-table .optimal { background: #e4f4ec; color: #15583f; font-weight: 600; }
    .objective-moves { max-height: clamp(210px, 36vh, 360px); overflow-y: auto; padding-right: 8px; margin-bottom: 12px; }
    @media (max-width: 460px) {
      #objectives .objective-table :is(td,th) { padding: 8px 3px; font-size: .79rem; }
      #objectives .objective-table tr > :first-child { min-width: 68px; }
    }
    #top10 details { padding: 14px 0; border-top: 1px solid var(--border); }
    #top10 summary { cursor: pointer; font-weight: 600; color: var(--accent); }
    #top10 .history-scroll { max-height: 500px; }
    .rank-table th { position: sticky; top: 0; z-index: 1; background: #f4f7f5; }
    .rank-table :is(td,th):not(:first-child) { text-align: center; white-space: nowrap; padding: 7px; }
    .rank-table tr > :first-child { position: sticky; left: 0; background: var(--row-color, white); }
    .rank-table thead tr > :first-child { z-index: 2; background: #f4f7f5; }
    #rank-trips .rank-table tr > :first-child { min-width: 52px; }
    .rank-cell { display: block; padding: 3px 6px; border-radius: 6px; font-size: .85rem; }
    .rank-cell[data-group="Nord"] { background: #deebff; color: #184588; }
    .rank-cell[data-group="Ost"] { background: #dcf4df; color: #165a2c; }
    .rank-cell[data-group="Süd"] { background: #ffedce; color: #754400; }
    .rank-cell[data-group="West"] { background: #fbe5e1; color: #873527; }
    @media (max-width: 850px) { .rank-grid { display: block; } }
    @media (max-width: 700px) {
      #simulator .dashboard-controls label, #add-pair { flex-basis: 100%; }
    }
    @media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }
    .repo-link { margin-top: 8px; font-size: 0.95rem; }
    .note {
      margin-top: 18px;
      padding: 12px 0 0;
      border: 0;
      border-radius: 10px;
      background: transparent;
      color: var(--muted);
      font-size: 0.76rem;
    }
    a {
      color: var(--accent);
      text-decoration: none;
    }
    a:hover { text-decoration: underline; }
    @media (max-width: 980px) {
      .score-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
    }
    @media (max-width: 720px) {
      .score-grid,
      .model-grid {
        grid-template-columns: 1fr;
      }
      .club-search {
        grid-template-columns: 1fr;
      }
    }
  </style>
</head>
<body>
  <main>
    <header class="page-header"><div>
      <p class="eyebrow">REGIONALLIGA AB 2028/29</p>
      <h1>Regionalliga-Kompass</h1>
      <p id="subtitle"></p>
    </div><div class="season-badge">__SEASON_BADGE__</div></header>
    <nav class="page-nav" aria-label="Bereiche">
      <a href="#overview" data-view-link="overview" aria-current="page">Übersicht</a>
      <a href="#club" data-view-link="club">Mein Verein</a>
      <a href="#qualification" data-view-link="qualification">Qualifikation</a>
      <a href="#weekly" data-view-link="weekly">Wochenverlauf</a>
      <a href="#fahrtdistanz" data-view-link="fahrtdistanz">Fahrtdistanz</a>
      <a href="#travel" data-view-link="travel">Analyse</a>
    </nav>
    <noscript><p>Bitte JavaScript aktivieren, um Karten und Tabellen auszuwählen.</p></noscript>
    <section id="overview" data-view-panel aria-label="Übersicht">
    <section class="card" id="map-section">
      <div class="section-heading map-heading"><div><p class="eyebrow">__MAP_PROJECTION_LABEL__</p>
      <h2>Staffeln im Vergleich</h2></div></div>
      <div class="model-switch" id="model-switch" role="group" aria-label="Ligamodell wählen"></div>
      <div id="variant-switch"></div>
      <p id="active-map-distance" aria-live="polite"></p>
      <iframe id="map-frame" class="map-frame" src="" title="Kompass-Regionalliga Karte"></iframe>
      <div class="active-map map-model" id="active-map" aria-live="polite">
        <span class="model-tag" id="active-model-label"></span><span class="level-tag" id="active-level-label"></span>
        <h3 id="active-map-title"></h3><p id="active-map-scope"></p>
      </div>
      <p id="active-model-description"></p>
      <p id="variant-note"></p>
      <div class="map-links">
        <a id="map-link" href="#" target="_blank" rel="noopener">Karte separat öffnen</a>
        <a id="rank-link" href="#top10" hidden>Top 10 vergleichen</a>
        <a id="objective-link" href="#fahrtdistanz">Luftlinie, Straße und Fahrzeit</a>
        <a href="#simulator">Wunschduell testen</a>
        <p id="third-tier-details-link" hidden><a href="#third-tier">Reisevergleich je Verein</a></p>
        <p id="regionalliga-travel-link" hidden><a href="#regionalliga-travel">Kompass und klassische Regionalliga vergleichen</a></p>
      </div>
    </section>

    <details class="details-section" id="clubs-section">
      <summary>Alle Vereine nach Staffel</summary>
      <div class="details-body"><div class="clubs-grid" id="clubs-grid"></div></div>
    </details>
    __OVERVIEW__
    <div class="weekly-callout"><div><strong>Was ändert sich für deinen Verein?</strong>
      <p>Staffel, Gegner und Auswärtsfahrten im Vergleich.</p></div>
      <a class="button-link" href="#club">Verein auswählen</a>
    </div>
    </section>
    <section id="club" data-view-panel aria-label="Mein Verein" hidden>
    <section class="card jump-target" id="club-comparison">
      <h2>Mein Verein</h2>
      <div class="club-search">
        <div>
          <label for="club-search-input" class="eyebrow">VEREIN FINDEN</label>
          <input id="club-search-input" list="club-options" type="search" placeholder="Zum Beispiel: SC Fortuna Köln">
          <datalist id="club-options"></datalist>
          <a class="button-link" id="club-share-link" hidden>Vereinslink öffnen</a>
        </div>
        <div class="club-result" id="club-result" aria-live="polite">Verein auswählen, um seine Auswärtsspiele und Reisekilometer zu vergleichen.</div>
      </div>
    </section>

    </section>
    <section id="qualification" data-view-panel aria-label="Qualifikation" hidden>
      <h2>Qualifikation</h2>
      <div id="qualifier"></div>
      <details class="details-section"><summary>Startplätze und Annahmen</summary>
        <div class="details-body">__KOMPASS_SELECTION_RULES__<p id="forced-relegations" hidden></p></div>
      </details>
    </section>

    <section id="weekly" data-view-panel aria-label="Wochenverlauf" hidden>
      __WEEKLY_HISTORY__
    </section>

    <section id="fahrtdistanz" data-view-panel aria-label="Fahrtdistanz" hidden>
      <h2>Fahrtdistanz</h2>
      <div class="card" id="distance-comparison">
        <div id="objectives">Für diesen Sonntag liegen noch keine vollständigen Berechnungen aller drei Ziele vor.</div>
      </div>
      <div id="road-report"></div>
    </section>

    <section id="travel" data-view-panel aria-label="Analyse" hidden>
      <h2>Analyse</h2>
      <div id="top10"></div>
      <div id="rule-check"></div>
      <div id="simulator"></div>
      <h2>Reisedistanzen</h2>
      <p>Alle Reisekilometer zählen Hin- und Rückwege. Grundlage ist die Luftlinie zwischen den Heimstadien.</p>
      <nav class="travel-links" aria-label="Reisevergleiche">
        __TRAVEL_LINKS__
        <a class="button-link" href="#club-comparison">Verein vergleichen</a>
        <a class="button-link" href="#travel-models">Kartenvergleich</a>
      </nav>
      __REGIONALLIGA_TRAVEL__
      <section class="card jump-target" id="travel-models">
        <h3>Reisewerte nach Kartenvariante</h3>
        <div class="score-grid" id="model-score-grid"></div>
      </section>
      <details class="details-section">
        <summary>Diagramme zum Modellvergleich</summary>
        <div class="details-body"><div class="chart-grid" id="mini-chart-grid"></div></div>
      </details>
      <details class="details-section">
        <summary>Reisestatistiken der gewählten Karte</summary>
        <div class="details-body">
          <div class="stats-grid">
            <div class="card">
              <h3>Gesamt</h3>
              <div class="history-scroll"><table class="league-table" id="overall-table"></table></div>
            </div>
            <div class="card">
              <h3>Pro Liga</h3>
              <div class="history-scroll"><table class="league-table" id="league-table"></table></div>
            </div>
            <div class="card">
              <h3>Top 5 längste Reisen (gesamt)</h3>
              <div class="history-scroll"><table class="league-table" id="trip-table"></table></div>
            </div>
            <div class="card">
              <h3>Top 5 kürzeste verpasste Duelle (verschiedene Ligen)</h3>
              <div class="history-scroll"><table class="league-table" id="cross-trip-table"></table></div>
            </div>
          </div>
        </div>
      </details>
    <details id="models" class="details-section">
      <summary>Archiv der Reformvorschläge · Neue 4. Liga und 22/5</summary>
      <div class="details-body">
        <p>Beide Anträge wurden vor der Abstimmung zurückgezogen. Die folgenden Modellrechnungen dienen dem historischen Vergleich.</p>
        __ARCHIVE_LINKS__
        __FOURTH_TIER__
        __THIRD_TIER_RULES____THIRD_TIER__
      </div>
    </details>
    <details class="details-section">
      <summary>Weitere Berechnungen und Distanzrekorde</summary>
      <div class="details-body">__BENCHMARK_LINKS__</div>
    </details>
    <details class="details-section">
      <summary>Auf- und Abstieg in der klassischen Regionalliga</summary>
      <div class="details-body">__CLASSIC_REGIONALLIGA_RULES__</div>
    </details>
    <section class="card">
      <h2>So entstehen die Karten</h2>
      <div class="model-grid" id="model-explanations"></div>
    </section>
    <section class="card takeaways">
      <h2>Was die Ergebnisse zeigen</h2>
      <ul id="takeaways-list"></ul>
    </section>
    <details class="details-section">
      <summary>Daten, Regeln und Analyse</summary>
      <div class="details-body">
        <section>
          <h2>Datenstand</h2>
          <div class="meta" id="meta-grid"></div>
        </section>

        <section>
          <h2>Optimierung</h2>
          <div class="meta" id="search-grid"></div>
        </section>

        <section class="card">
          <h2>Einfach Erklärt</h2>
          <p id="simple-explanation"></p>
        </section>
      </div>
    </details>

    <details class="details-section">
      <summary>Archiv einzelner Berechnungsläufe</summary>
      <div class="details-body"><p>Dieses Archiv dokumentiert persönliche Neuberechnungen. Die Stabilitätskennzahlen im Wochenverlauf beziehen sich auf feste Sonntagsstände.</p>
        __RECALCULATION_HISTORY__
      </div>
    </details>
    </section>

    <p class="repo-link"><a id="repo-link" href="#" hidden>Zum GitHub-Repository</a></p>
    <p class="note">
      Dieses Projekt wurde mit Hilfe von <strong>GPT-5.3-Codex</strong> erstellt und weiterentwickelt.
    </p>
  </main>

  <script>
    const PAGE_DATA = __PAGE_DATA__;
    __DASHBOARD_JS__

    function showView(id) {
      const name = document.getElementById(id)?.hasAttribute("data-view-panel") ? id : "overview";
      document.querySelectorAll("[data-view-panel]").forEach(panel => { panel.hidden = panel.id !== name; });
      const picker = document.getElementById("week-picker");
      if (picker && (name === "weekly" || name === "fahrtdistanz")) {
        const host = document.getElementById(name === "weekly" ? "weekly-explorer" : "distance-comparison");
        if (picker.parentElement !== host) host.prepend(picker);
      }
      document.querySelectorAll("[data-view-link]").forEach(link => {
        if (link.dataset.viewLink === name) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      });
    }

    function setupViews(renderObjectives) {
      const update = () => {
        const [hash, query] = window.location.hash.slice(1).split("?", 2);
        const legacyDistance = hash === "weekly-explorer" && new URLSearchParams(query).get("view") === "objectives";
        const target = document.getElementById(legacyDistance ? "fahrtdistanz" : hash);
        const panel = target?.closest("[data-view-panel]");
        showView(panel?.id || hash);
        if (panel?.id === "fahrtdistanz") renderObjectives?.();
        if (hash === "club-comparison" && query) {
          const team = new URLSearchParams(query).get("club");
          if (team) {
            document.getElementById("club-search-input").value = team;
            renderClubSearch();
          }
        }
        if (panel && target !== panel) {
          for (let node = target; node && node !== panel; node = node.parentElement) {
            if (node.tagName === "DETAILS") node.open = true;
          }
          target.scrollIntoView();
        }
        else window.scrollTo(0, 0);
      };
      window.addEventListener("hashchange", update);
      update();
    }

    function esc(value) {
      return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }

    function fmtKm(value, signed = false) {
      if (!Number.isFinite(value)) return "–";
      const number = Math.abs(value) < 0.05 ? 0 : value;
      return number.toLocaleString("de-DE", {minimumFractionDigits: 1, maximumFractionDigits: 1,
                                            signDisplay: signed ? "exceptZero" : "auto"}) + " km";
    }

    function renderCards(containerId, cards) {
      const el = document.getElementById(containerId);
      if (!el) return;
      el.innerHTML = (cards || [])
        .map(card => `<div><strong>${esc(card.label)}</strong>${esc(card.value)}</div>`)
        .join("");
    }

    function renderModelExplanations(items) {
      const el = document.getElementById("model-explanations");
      if (!el) return;
      el.innerHTML = (items || []).map(item => [
        `<button type="button" class="model-item map-model${item.target_variant === activeId ? " active" : ""}" data-model="${esc(findVariant(item.target_variant).model_id)}" data-variant="${esc(item.target_variant || "")}">`,
        modelBadge(item.target_variant),
        `<h3>${esc(item.title)}</h3>`,
        `<p>${esc(item.text)}</p>`,
        '</button>',
      ].join("")).join("");
      el.querySelectorAll("[data-variant]").forEach(btn => {
        btn.addEventListener("click", function () {
          navigateToVariant(this.getAttribute("data-variant") || "", true);
        });
      });
    }

    function renderModelCards(cards) {
      const el = document.getElementById("model-score-grid");
      if (!el) return;
      el.innerHTML = (cards || []).map(card => [
        `<button type="button" class="score-card map-model${card.target_variant === activeId ? " active" : ""}" data-model="${esc(findVariant(card.target_variant).model_id)}" data-variant="${esc(card.target_variant || "")}">`,
        modelBadge(card.target_variant),
        `<h3>${esc(card.title)}</h3>`,
        `<p class="best-for">${esc(card.best_for)}</p>`,
        '<div class="metric-row"><span>Ø Auswärts-km</span>',
        `<strong>${esc(card.avg_label)}</strong></div>`,
        '<div class="metric-row"><span>Längste Reise</span>',
        `<strong>${esc(card.longest_label)}</strong></div>`,
        '</button>',
      ].join("")).join("");
      el.querySelectorAll("[data-variant]").forEach(btn => {
        btn.addEventListener("click", function () {
          navigateToVariant(this.getAttribute("data-variant") || "", true);
        });
      });
    }

    function renderTakeaways(items) {
      const el = document.getElementById("takeaways-list");
      if (!el) return;
      el.innerHTML = (items || []).map(item => `<li>${esc(item)}</li>`).join("");
    }

    function renderCharts(groups) {
      const el = document.getElementById("mini-chart-grid");
      if (!el) return;
      el.innerHTML = (groups || []).map((group, groupIndex) => {
        const items = group.items || [];
        const maxValue = Math.max(1, ...items.map(item => Number(item.value) || 0));
        const rows = items.map(item => {
          const value = Number(item.value) || 0;
          const width = Math.max(2, Math.min(100, value / maxValue * 100));
          return [
            `<button type="button" class="chart-row${item.target_variant === activeId ? " active" : ""}" data-variant="${esc(item.target_variant || "")}">`,
            `<span>${esc(item.label)}</span>`,
            '<span class="bar-track">',
            `<span class="bar-fill" style="width:${width.toFixed(2)}%"></span>`,
            '</span>',
            `<span>${esc(item.detail)}</span>`,
            '</button>',
          ].join("");
        }).join("");
        return [
          '<div class="card">',
          `<h3>${esc(group.title)}</h3>`,
          `<div id="chart-${groupIndex}">${rows}</div>`,
          '</div>',
        ].join("");
      }).join("");
      el.querySelectorAll("[data-variant]").forEach(btn => {
        btn.addEventListener("click", function () {
          navigateToVariant(this.getAttribute("data-variant") || "", true);
        });
      });
    }

    const variants = PAGE_DATA.variants || [];
    const modelGroups = (PAGE_DATA.map_models || []).map(model => ({
      ...model, variants: variants.filter(variant => variant.model_id === model.id)
    })).filter(model => model.variants.length);
    const selectedVariantsByModel = {};
    let activeId = variants.length ? variants[0].id : "";

    function findVariant(id) {
      return variants.find(v => v.id === id) || variants[0];
    }

    function modelBadge(id) {
      const variant = findVariant(id);
      return `<span class="model-tag">${esc(variant.model_title)}</span><span class="level-tag">${esc(variant.level)}</span>`;
    }

    function comparisonText(variant) {
      if (!variant) return "";
      if (variant.id.startsWith("fourth_tier_")) {
        const gap = Number(variant.fourth_tier_metrics.gap_to_optimized_km);
        return fmtKm(gap, true) + " vs geografische 2×18-Variante · gleicher 36er-Pool";
      }
      if (variant.id === "rank1") return "Referenzmodell";
      if (variant.id === "future_regionalliga") return "5. Ebene · feste Oberliga-Einzugsgebiete · gleicher Unterbau für beide 2×18-Varianten";
      if (variant.id === "current_regionalliga") return "";
      if (variant.id === "worst") return "Benchmark: maximale gefundene Distanz";
      const gap = Number(variant.gap_to_best_km);
      if (!Number.isFinite(gap)) return "";
      if (Math.abs(gap) < 0.005) return "wie Matrix";
      return fmtKm(gap, true) + " vs Matrix";
    }

    function navigateToVariant(id, scrollToMap) {
      if (!id || !findVariant(id)) return;
      showView("overview");
      window.history.replaceState(null, "", "#overview");
      activeId = id;
      selectedVariantsByModel[findVariant(id).model_id] = id;
      renderSwitch();
      renderModelCards(PAGE_DATA.model_cards || []);
      renderModelExplanations(PAGE_DATA.model_explanations || []);
      renderCharts(PAGE_DATA.chart_groups || []);
      renderVariant(findVariant(activeId));
      if (scrollToMap) {
        const mapSection = document.getElementById("map-section");
        if (mapSection) mapSection.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }

    function renderVariant(variant) {
      if (!variant) return;
      const mapFrame = document.getElementById("map-frame");
      const mapLink = document.getElementById("map-link");
      const note = document.getElementById("variant-note");
      document.getElementById("active-map-distance").textContent =
        `Ø Auswärtsfahrt ${fmtKm(variant.overall_avg_km)} · Hin und zurück`;
      document.getElementById("active-model-description").textContent =
        modelGroups.find(model => model.id === variant.model_id)?.description || "";
      mapFrame.src = variant.map_html;
      mapFrame.title = variant.model_title + " · " + variant.map_label + " · " + variant.level;
      mapLink.href = variant.map_html;
      document.getElementById("active-map").dataset.model = variant.model_id;
      document.getElementById("active-model-label").textContent = variant.model_title;
      document.getElementById("active-level-label").textContent = variant.level;
      document.getElementById("active-map-title").textContent = variant.map_label;
      const divisions = variant.league_count === 1 ? "Staffel" : "Staffeln";
      document.getElementById("active-map-scope").textContent =
        `${variant.league_count} ${divisions} · ${variant.team_count} Vereine · Saison ${PAGE_DATA.target_season}`;
      document.getElementById("third-tier-details-link").hidden = variant.model_id !== "third_tier";
      document.getElementById("regionalliga-travel-link").hidden =
        !document.getElementById("regionalliga-travel") || !["rank1", "current_regionalliga"].includes(variant.id);

      const rankBits = [];
      const comparison = comparisonText(variant);
      if (comparison) {
        rankBits.push(comparison);
      }
      if (variant.note) {
        rankBits.push(String(variant.note));
      }
      note.textContent = rankBits.join(" | ");

      const overall = document.getElementById("overall-table");
      overall.innerHTML = [
        "<tbody>",
        "<tr><th>Kennzahl</th><th>Wert</th></tr>",
        `<tr><td>Durchschnitt pro Team</td><td>${esc(fmtKm(variant.overall_avg_km))}</td></tr>`,
        "</tbody>"
      ].join("");
      if (variant.fourth_tier_metrics) {
        const metrics = variant.fourth_tier_metrics;
        const additional = [
          ["Auswärts-km pro Team und Saison", fmtKm(metrics.mean_season_km)],
          ["Abweichungen vom festen Block", metrics.changed_from_fixed.length],
          ["Reserve-/U-Teams", metrics.reserve_teams + " / " + variant.team_count],
          ["Erhaltene Nähe-Duelle", metrics.nearby_pairs_kept + " / " + metrics.nearby_pairs_total],
          ["Wechsel / gemeinsame Vereine seit vorherigem Stand", metrics.switches_since_previous === null ? "Ausgangsstand" : metrics.switches_since_previous + " / " + metrics.shared_with_previous]
        ];
        overall.querySelector("tbody").insertAdjacentHTML("beforeend", additional.map(([label, value]) => `<tr><td>${esc(label)}</td><td>${esc(value)}</td></tr>`).join(""));
      }

      const leagues = variant.leagues || [];
      const leagueRows = leagues.map(l => (
        `<tr><td>${esc(l.liga)}</td><td>${esc(fmtKm(l.avg_km))}</td>` +
        `<td>${esc(l.longest_route)} (${esc(fmtKm(l.longest_km))})</td></tr>`
      )).join("");
      document.getElementById("league-table").innerHTML = [
        "<thead><tr><th>Liga</th><th>Ø Distanz</th><th>Längste Reise</th></tr></thead>",
        `<tbody>${leagueRows}</tbody>`
      ].join("");

      const trips = variant.top_trips || [];
      const tripRows = trips.map(t => (
        `<tr><td>${esc(t.index)}</td><td>${esc(t.route)}</td><td>${esc(fmtKm(t.km))}</td></tr>`
      )).join("");
      document.getElementById("trip-table").innerHTML = [
        "<thead><tr><th>#</th><th>Begegnung</th><th>Distanz</th></tr></thead>",
        `<tbody>${tripRows}</tbody>`
      ].join("");

      const crossTrips = variant.top_close_cross_trips || [];
      const crossTripRows = crossTrips.map(t => (
        `<tr><td>${esc(t.index)}</td><td>${esc(t.route)}</td>` +
        `<td>${esc(t.liga_a)} / ${esc(t.liga_b)}</td><td>${esc(fmtKm(t.km))}</td></tr>`
      )).join("");
      document.getElementById("cross-trip-table").innerHTML = [
        "<thead><tr><th>#</th><th>Begegnung</th><th>Ligen</th><th>Distanz</th></tr></thead>",
        `<tbody>${crossTripRows}</tbody>`
      ].join("");

      const clubsByLeague = variant.clubs_by_league || {};
      const leaguesOrdered = Object.keys(clubsByLeague).sort();
      const clubsSection = document.getElementById("clubs-section");
      if (clubsSection) {
        clubsSection.hidden = variant.show_club_list === false;
      }
      document.getElementById("clubs-grid").innerHTML = leaguesOrdered.map(liga => {
        const clubs = clubsByLeague[liga] || [];
        const rows = clubs.map((team, idx) => `<tr><td>${idx + 1}</td><td>${esc(team)}</td></tr>`).join("");
        return [
          '<div class="card">',
          `<h3>${esc(liga)}</h3>`,
          '<table class="league-table">',
          '<thead><tr><th>#</th><th>Verein</th></tr></thead>',
          `<tbody>${rows}</tbody>`,
          '</table>',
          '</div>',
        ].join("");
      }).join("");
    }

    function allClubNames() {
      const names = new Set();
      variants.forEach(variant => {
        Object.keys(variant.club_lookup || {}).forEach(name => names.add(name));
      });
      for (const table of latestWeek?.tables || []) {
        for (const row of table.rows) names.add(row.team);
      }
      return Array.from(names).sort((a, b) => a.localeCompare(b, "de"));
    }

    function setupClubSearch() {
      const input = document.getElementById("club-search-input");
      const options = document.getElementById("club-options");
      if (options) {
        options.innerHTML = allClubNames().map(name => `<option value="${esc(name)}"></option>`).join("");
      }
      if (!input) return;
      input.addEventListener("input", renderClubSearch);
      renderClubSearch();
    }

    function findClubName(query) {
      const q = String(query || "").trim().toLowerCase();
      if (!q) return "";
      const names = allClubNames();
      return (
        names.find(name => name.toLowerCase() === q) ||
        names.find(name => name.toLowerCase().startsWith(q)) ||
        names.find(name => name.toLowerCase().includes(q)) ||
        ""
      );
    }

    function renderClubComparison(team, heading, [leftId, leftLabel], [rightId, rightLabel] = []) {
      const left = variants.find(variant => variant.id === leftId)?.club_lookup?.[team];
      const right = variants.find(variant => variant.id === rightId)?.club_lookup?.[team];
      if (!left && !right) return "";
      const columns = rightId ? [leftLabel, rightLabel, "Differenz"] : [leftLabel];
      const rows = [
        ["Liga / Staffel", left?.liga || "Nicht im Kader", right?.liga || "Nicht im Kader", "–"],
        ["Auswärtsspiele", left?.away_games ?? "–", right?.away_games ?? "–",
          left && right ? (right.away_games - left.away_games).toLocaleString("de-DE", {signDisplay: "exceptZero"}) : "–"],
        ["Saisonkilometer", fmtKm(left?.season_km), fmtKm(right?.season_km),
          left && right ? fmtKm(right.season_km - left.season_km, true) : "–"],
        ["Ø Auswärtsfahrt", fmtKm(left?.avg_km), fmtKm(right?.avg_km),
          left && right ? fmtKm(right.avg_km - left.avg_km, true) : "–"],
      ];
      return [
        `<h4>${esc(heading)}</h4><div class="history-scroll"><table class="league-table">`,
        '<thead><tr><th scope="col">Kennzahl</th>',
        ...columns.map(label => `<th scope="col">${esc(label)}</th>`),
        "</tr></thead><tbody>",
        ...rows.map(([label, ...cells]) => `<tr><th scope="row">${esc(label)}</th>${cells.slice(0, columns.length).map(value => `<td>${esc(value)}</td>`).join("")}</tr>`),
        "</tbody></table></div>",
      ].join("");
    }

    function renderClubSearch() {
      const input = document.getElementById("club-search-input");
      const result = document.getElementById("club-result");
      if (!input || !result) return;
      const team = findClubName(input.value);
      const share = document.getElementById("club-share-link");
      share.hidden = !team;
      if (!team) {
        result.textContent = input.value.trim() ? "Kein passender Verein gefunden." :
          "Verein auswählen, um seine Auswärtsspiele und Reisekilometer zu vergleichen.";
        return;
      }
      share.href = "#club-comparison?club=" + encodeURIComponent(team);
      const comparisons = renderClubComparison(team, "Regionalliga",
        ["current_regionalliga", "Klassische Regionalliga"], ["rank1", "Kompassmodell"]);
      result.innerHTML = [
        `<h3>${esc(team)}</h3>`, clubProfile(team),
        comparisons ? '<p>Hin und zurück auf Basis der Stadionluftlinie. Die Differenz zeigt Kompass minus klassische Regionalliga.</p>' : "",
        comparisons,
        clubTrips(team),
      ].join("");
    }

    function renderSwitch() {
      const el = document.getElementById("variant-switch");
      if (!el) return;
      const active = findVariant(activeId);
      const modelSwitch = document.getElementById("model-switch");
      modelSwitch.innerHTML = modelGroups.map(model => (
        `<button type="button" class="map-model" data-model="${esc(model.id)}" aria-pressed="${model.id === active.model_id}">` +
        `<strong>${esc(model.switch_title || model.title)}</strong><small>${esc(model.structure)}</small></button>`
      )).join("");
      modelSwitch.querySelectorAll("button[data-model]").forEach(button => {
        button.addEventListener("click", () => {
          const model = modelGroups.find(model => model.id === button.dataset.model);
          navigateToVariant(selectedVariantsByModel[model.id] || model.variants[0].id, false);
        });
      });
      el.hidden = true;
    }

    function setupWeeklyHistory() {
      const history = PAGE_DATA.weekly_history;
      const dateSelect = document.getElementById("weekly-date");
      const leagueSelect = document.getElementById("weekly-league");
      if (!history || !dateSelect || !leagueSelect) return;
      const previousButton = document.getElementById("weekly-prev");
      const nextButton = document.getElementById("weekly-next");
      const renderObjectives = setupObjectives(history, dateSelect);
      const dateLabel = value => value.split("-").reverse().join(".");
      const table = (headers, rows) => '<thead><tr>' + headers.map(h => `<th>${esc(h)}</th>`).join("") +
        '</tr></thead><tbody>' + rows.map(row => '<tr>' + row.map(value => `<td>${esc(value)}</td>`).join("") + '</tr>').join("") + '</tbody>';
      function render() {
        const index = history.snapshots.findIndex(week => week.as_of === dateSelect.value);
        const week = history.snapshots[index];
        if (!week) return;
        const source = week.tables.find(league => league.name === leagueSelect.value) || week.tables[0];
        const change = index > 0 ? history.summary.comparisons[index - 1] : null;
        const selected = new Set(week.teams);
        document.getElementById("weekly-description").textContent = `Sonntag, ${dateLabel(week.as_of)}, 23:59 Uhr. ` +
          (change ? `Vergleich mit ${dateLabel(history.snapshots[index - 1].as_of)}: ${change.switch_count} Staffelwechsel bei ${change.shared_count} gemeinsamen Vereinen.` : "Erster Wochenstand – Ausgangspunkt für den Vergleich.") +
          (week.selection_ties.length ? " Gleichstand an einer Auswahlgrenze. Die Reihenfolge folgt dem Alphabet." : "") +
          (week.allocation_check?.adjusted ? " Die Gebietsregel verändert die Ø Auswärtsfahrt um " +
            fmtKm(week.allocation_check.extra_round_trip_km, true) + "." : "") +
          (week.allocation_check?.review?.length ? " Prüffall bei zweiten Mannschaften in " +
            week.allocation_check.review.join(", ") + "." : "");
        previousButton.disabled = index === 0;
        nextButton.disabled = index === history.snapshots.length - 1;
        document.querySelectorAll("button[data-week]").forEach(button => {
          button.setAttribute("aria-pressed", String(button.dataset.week === week.as_of));
        });
        const averageDistance = 2 * week.score_avg_away_km;
        const previousWeek = history.snapshots[index - 1];
        document.getElementById("weekly-avg-distance").textContent = fmtKm(averageDistance);
        document.getElementById("weekly-distance-change").textContent = previousWeek ?
          ` · ${fmtKm(averageDistance - 2 * previousWeek.score_avg_away_km, true)} zur Vorwoche` : "";
        document.getElementById("weekly-map-link").href = week.map_href;
        renderObjectives();
        document.getElementById("weekly-source-link").href = source.source_url;
        const frame = document.getElementById("weekly-map");
        if (frame.getAttribute("src") !== week.map_href) frame.src = week.map_href;
        document.getElementById("weekly-source-table").innerHTML = table(
          ["Platz", "Verein", "Spiele", "Tore", "Diff.", "Punkte", "Im Pool", "Gleichstand"],
          source.rows.map(row => [row.rank, row.team, row.games, `${row.goals_for}:${row.goals_against}`,
            row.goal_difference, row.points, selected.has(row.team) ? "Ja" : "", row.ranking_tie.length ? "Ja" : ""]));
        document.getElementById("weekly-assignment-table").innerHTML = table(["Verein", "Staffel"],
          Object.entries(week.assignments).sort((a, b) => a[0].localeCompare(b[0], "de")).map(([team, league]) => [team, league]));
        const list = (title, items, empty) => '<div class="change-list"><h3>' + esc(title) + '</h3>' +
          (items.length ? '<ul>' + items.map(value => '<li>' + esc(value) + '</li>').join("") + '</ul>' : '<small>' + esc(empty) + '</small>') + '</div>';
        document.getElementById("weekly-changes").innerHTML = change ?
          list(`${change.switch_count} Staffelwechsel`, change.switched.map(row => `${row.team}: ${row.from_league} → ${row.to_league}`), "Keine Staffelwechsel.") +
          list(`${change.entered.length} neu im Pool`, change.entered, "Keine neuen Vereine.") +
          list(`${change.left.length} aus dem Pool`, change.left, "Keine ausgeschiedenen Vereine.") :
          '<p class="caption">Der Ausgangsstand hat noch keinen Wochenvergleich.</p>';
      }
      dateSelect.addEventListener("change", render);
      leagueSelect.addEventListener("change", render);
      document.querySelectorAll("button[data-week]").forEach(button => button.addEventListener("click", () => {
        dateSelect.value = button.dataset.week;
        render();
        document.getElementById("weekly-explorer").scrollIntoView({behavior: "smooth", block: "start"});
      }));
      previousButton.addEventListener("click", () => {
        const index = history.snapshots.findIndex(week => week.as_of === dateSelect.value);
        if (index > 0) { dateSelect.value = history.snapshots[index - 1].as_of; render(); }
      });
      nextButton.addEventListener("click", () => {
        const index = history.snapshots.findIndex(week => week.as_of === dateSelect.value);
        if (index < history.snapshots.length - 1) { dateSelect.value = history.snapshots[index + 1].as_of; render(); }
      });
      document.querySelectorAll("[data-week-panel]").forEach(button => button.addEventListener("click", () => {
        document.querySelectorAll("[data-week-content]").forEach(panel => { panel.hidden = panel.dataset.weekContent !== button.dataset.weekPanel; });
        document.querySelectorAll("[data-week-panel]").forEach(item => {
          const selected = item === button;
          item.classList.toggle("active", selected);
          item.setAttribute("aria-pressed", String(selected));
        });
      }));
      render();
      return renderObjectives;
    }

    (function bootstrap() {
      const renderObjectives = setupWeeklyHistory();
      setupDashboard();
      setupViews(renderObjectives);
      document.querySelectorAll("#overview-travel [data-variant]").forEach(button => {
        button.addEventListener("click", () => navigateToVariant(button.dataset.variant, true));
      });
      document.querySelectorAll(".history-time").forEach(el => {
        const date = new Date(el.dateTime);
        if (Number.isFinite(date.getTime())) {
          el.textContent = date.toLocaleString("de-DE", { timeZone: "Europe/Berlin", dateStyle: "short", timeStyle: "short" });
        }
      });
      const subtitle = document.getElementById("subtitle");
      if (subtitle) subtitle.textContent = PAGE_DATA.subtitle || "";
      const forcedRelegations = document.getElementById("forced-relegations");
      if (forcedRelegations && PAGE_DATA.forced_relegations_note) {
        forcedRelegations.textContent = PAGE_DATA.forced_relegations_note;
        forcedRelegations.hidden = false;
      }
      const simpleExplanation = document.getElementById("simple-explanation");
      if (simpleExplanation) simpleExplanation.textContent = PAGE_DATA.simple_explanation || "";
      renderModelCards(PAGE_DATA.model_cards || []);
      renderModelExplanations(PAGE_DATA.model_explanations || []);
      renderTakeaways(PAGE_DATA.takeaways || []);
      renderCards("meta-grid", PAGE_DATA.meta_cards || []);
      renderCards("search-grid", PAGE_DATA.search_cards || []);
      renderCharts(PAGE_DATA.chart_groups || []);
      setupClubSearch();
      renderSwitch();
      renderVariant(findVariant(activeId));

      const link = document.getElementById("repo-link");
      const host = window.location.hostname;
      if (!link || !host.endsWith("github.io")) return;
      const user = host.replace(".github.io", "");
      const repo = window.location.pathname.split("/").filter(Boolean)[0];
      if (!user || !repo) return;
      link.href = "https://github.com/" + user + "/" + repo;
      link.hidden = false;
    })();
  </script>
</body>
</html>"""
    ensure_parent_dir(out_html)
    html = html.replace("__DASHBOARD_JS__", Path(__file__).with_name("kompass_dashboard.js").read_text(encoding="utf-8"))
    html = html.replace("__OVERVIEW__", render_overview(client_data))
    for section, items in (("ARCHIVE", archived), ("BENCHMARK", benchmarks)):
        links = "".join(f'<p><a href="{escape(v["map_html"])}" target="_blank" rel="noopener">{escape(v["title"])} · '
                        f'Ø {format_travel_km(v["overall_avg_km"])}</a></p>' for v in items)
        if section == "BENCHMARK" and any(v["id"] == "worst" for v in items):
            links += '<p><a href="kompass_regionalliga_compare_worst.html">Maximale Distanz und Kompass vergleichen</a></p>'
        if section == "ARCHIVE" and page_data.get("third_tier", {}).get("unavailable"):
            if all((Path(out_html).parent / f"kompass_third_tier{suffix}_map.html").is_file()
                   for suffix in ("", "_20", "_22")):
                links += '<p><a href="kompass_third_tier_map.html">22/5 · ältere Karten ohne aktuellen Sonntagsbezug</a></p>'
        html = html.replace(f"__{section}_LINKS__", links or "<p>Keine weiteren Karten vorhanden.</p>")
    sunday = page_data.get("weekly_snapshot", {}).get("as_of")
    projection_label = f"SONNTAGSSTAND VOM {format_week_date(sunday)}" if sunday else "KOMPASS-PROJEKTION"
    html = html.replace("__MAP_PROJECTION_LABEL__", projection_label)
    launch = page_data.get("reform_qualification", {}).get("launch_season", page_data.get("target_season", "–"))
    html = html.replace("__SEASON_BADGE__", f'<small>Reformstart</small><strong>{escape(launch)}</strong>'
                        f'<small>Quellsaison {escape(page_data.get("source_season", "–"))}</small>')
    html = html.replace("__RECALCULATION_HISTORY__", render_recalculation_history(page_data.get("recalculation_history", {})))
    html = html.replace("__WEEKLY_HISTORY__", render_weekly_history(page_data.get("weekly_history", {})))
    html = html.replace("__KOMPASS_SELECTION_RULES__", render_kompass_qualification(
        page_data.get("reform_qualification", {}), page_data.get("source_season", "–"),
    ))
    regionalliga_travel = page_data.get("regionalliga_travel", {})
    third_tier = page_data.get("third_tier", {})
    travel_links = []
    if regionalliga_travel:
        travel_links.append('<a class="button-link" href="#regionalliga-travel">Regionalliga</a>')

    html = html.replace("__TRAVEL_LINKS__", "".join(travel_links))
    html = html.replace("__REGIONALLIGA_TRAVEL__", render_regionalliga_travel_comparison(regionalliga_travel))
    html = html.replace("__THIRD_TIER__", render_third_tier(third_tier))
    html = html.replace("__CLASSIC_REGIONALLIGA_RULES__", render_classic_regionalliga(page_data.get("classic_regionalliga", {})))
    html = html.replace("__THIRD_TIER_RULES__", render_third_tier_rules(third_tier))
    html = html.replace("__FOURTH_TIER__", render_fourth_tier(page_data.get("fourth_tier", {})))
    Path(out_html).write_text(html.replace("__PAGE_DATA__", payload), encoding="utf-8")


def create_compare_html(
    left_map: str,
    right_map: str,
    out_html: str,
    left_title: str = "Hauptkarte",
    right_title: str = "Vergleich",
) -> None:
    html = f"""<!doctype html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kompass Vergleich</title>
  <style>
    body {{ margin: 0; font-family: Arial, sans-serif; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; height: 100vh; }}
    .pane {{ display: flex; flex-direction: column; min-width: 0; min-height: 0; }}
    .head {{ padding: 8px 10px; background: #f1f3f5; border-bottom: 1px solid #ccc; font-weight: 600; }}
    iframe {{ flex: 1; border: 0; width: 100%; min-height: 0; }}
    @media (max-width: 720px) {{
      .grid {{ grid-template-columns: 1fr; grid-template-rows: repeat(2, minmax(340px, 1fr)); height: 100svh; }}
      .head {{ font-size: 14px; padding: 10px 12px; }}
    }}
  </style>
</head>
<body>
  <div class="grid">
    <div class="pane">
      <div class="head">{left_title}</div>
      <iframe src="{left_map}" title="{escape(left_title)}"></iframe>
    </div>
    <div class="pane">
      <div class="head">{right_title}</div>
      <iframe src="{right_map}" title="{escape(right_title)}"></iframe>
    </div>
  </div>
</body>
</html>"""
    ensure_parent_dir(out_html)
    Path(out_html).write_text(html, encoding="utf-8")


def build_future_regionalliga_variant(payload):
    transition = payload["regionalligen"]
    grounds = load_verified_stadiums(payload["source_season"], STADIUM_OVERRIDES_FILE)
    rows, additions = [], []
    for name, league in transition["leagues"].items():
        if len(league["teams"]) != league["target_size"]:
            raise ValueError(f"Incomplete future Regionalliga roster: {name}")
        for club in league["teams"]:
            team = club["team"]
            if team not in grounds:
                raise ValueError(f"Missing verified future Regionalliga home ground: {team}")
            rows.append({"Liga": name, "Verein": team, "lat": grounds[team]["lat"], "lon": grounds[team]["lon"],
                         "Zugang_aus": club["entry"], "Quellstaffel": club["source_competition"],
                         "Quelltabellenplatz": club["source_rank"]})
            if club["entry"] == "Oberliga":
                additions.append(team)
    frame = pd.DataFrame(rows)
    upper = set(payload["qualification"]["teams"]) | set(payload["qualification"]["promoted_to_3liga"])
    if (len(frame) != transition["current_teams"] or frame["Verein"].duplicated().any()
            or set(frame["Verein"]) & upper or len(additions) != transition["oberliga_additions"]):
        raise ValueError("Future Regionalliga rosters do not match the independent fifth-tier pool")
    mapped, _ = resolve_map_coordinates(frame)
    map_name = "kompass_future_regionalliga_map.html"
    unresolved = build_map(mapped, str(OUTPUT_HTML_DIR / map_name), {"promoted_from_oberliga": additions},
                           variant="future_regionalliga",
                           as_of_note="Gleicher Unterbau für beide 2×18-Varianten")
    if unresolved:
        raise ValueError("Missing future Regionalliga marker coordinates: " + ", ".join(unresolved))
    frame.to_csv(OUTPUT_CSV_DIR / "kompass_future_regionalliga.csv", index=False, encoding="utf-8")
    club_df, league_df, trips_df, cross_df = compute_metrics(frame)
    club_df.to_csv(OUTPUT_CSV_DIR / "kompass_future_regionalliga_away_metrics_per_club.csv", index=False, encoding="utf-8")
    league_df.to_csv(OUTPUT_CSV_DIR / "kompass_future_regionalliga_away_metrics_per_league.csv", index=False, encoding="utf-8")
    return build_variant_payload(
        "future_regionalliga", "Künftige Regionalligen (5. Ebene)", map_name,
        frame, club_df, league_df, trips_df, cross_df,
        note="Fünf Regionalligen mit festen Oberliga-Einzugsgebieten. Staffeln einzeln über die Kartenebenen einblenden; "
             "Fünfecke markieren Oberliga-Zugänge. Kader und Auffüllquoten unter Modelle & Details.",
    )


def add_fourth_tier_variants(variants, compare_links, source_season):
    path = OUTPUT_JSON_DIR / "kompass_fourth_tier.json"
    if not path.exists():
        return {}
    from kompass_fourth_tier import TITLES, DIVISION_SIZE, POOL_SIZE
    payload = json.loads(path.read_text(encoding="utf-8"))
    if (payload.get("source_season") != source_season or set(payload.get("models", {})) != set(TITLES)
            or payload.get("format") != {"divisions": 2, "teams_per_division": DIVISION_SIZE}):
        raise ValueError("New fourth-tier outputs are incomplete or belong to another source season")
    expected = set(payload["qualification"]["teams"])
    frames = {}
    for model in TITLES:
        item = payload["models"][model]
        frame = pd.read_csv(OUTPUT_CSV_DIR / item["csv"])
        if (len(frame) != POOL_SIZE or set(frame["Verein"]) != expected
                or sorted(frame.groupby("Liga").size().tolist()) != [DIVISION_SIZE, DIVISION_SIZE]
                or dict(zip(frame["Verein"], frame["Liga"])) != item["assignments"]):
            raise ValueError(f"Invalid shared fourth-tier pool: {model}")
        transitions = load_transitions(TRANSITIONS_JSON, model_name=model)
        if (transitions.get("source_season") != source_season
                or set(transitions.get("promoted_to_3liga", [])) != set(payload["qualification"]["promoted_to_3liga"])
                or set(transitions.get("relegated_from_3liga", [])) != set(payload["qualification"]["relegated_from_3liga"])):
            raise ValueError(f"Fourth-tier transition markers do not match the qualified pool: {model}")
        mapped, _ = resolve_map_coordinates(frame)
        map_name = f"kompass_{model}_map.html"
        changes = compute_changed_teams(frames["fourth_tier_fixed"], frame) if model != "fourth_tier_fixed" else {}
        unresolved = build_map(mapped, str(OUTPUT_HTML_DIR / map_name), transitions, changed_teams=changes,
                               variant=model, changed_left_label="Feste Blöcke", changed_right_label=item["title"],
                               as_of_note="Gemeinsamer 36er-Pool für beide Varianten")
        if unresolved:
            raise ValueError("Missing fourth-tier marker coordinates: " + ", ".join(unresolved))
        club_df, league_df, trips_df, cross_df = compute_metrics(frame)
        club_df.to_csv(OUTPUT_CSV_DIR / f"kompass_{model}_away_metrics_per_club.csv", index=False, encoding="utf-8")
        league_df.to_csv(OUTPUT_CSV_DIR / f"kompass_{model}_away_metrics_per_league.csv", index=False, encoding="utf-8")
        trips_df.to_csv(OUTPUT_CSV_DIR / f"kompass_{model}_trips.csv", index=False, encoding="utf-8")
        variant = build_variant_payload(model, item["title"], map_name, frame, club_df, league_df, trips_df, cross_df,
                                        note="Neue Ebene über fünf Regionalligen; eigener 36er-Pool. Regeln und RL-Kader unter Modelle & Details.")
        variant["fourth_tier_metrics"] = round_trip_fourth_tier_metrics(item["metrics"])
        variants.append(variant)
        frames[model] = frame
        if model != "fourth_tier_fixed":
            compare_name = f"kompass_fourth_tier_compare_{model.removeprefix('fourth_tier_')}.html"
            create_compare_html("kompass_fourth_tier_fixed_map.html", map_name,
                                str(OUTPUT_HTML_DIR / compare_name),
                                left_title=TITLES["fourth_tier_fixed"], right_title=item["title"])
            compare_links.append({"href": compare_name, "label": "Neue 4. Liga: feste Blöcke vs " + item["title"].split(": ", 1)[-1]})
    variants.append(build_future_regionalliga_variant(payload))
    return payload


def main() -> None:
    OUTPUT_CSV_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_HTML_DIR / "kompass_regionalliga_4x20_map_wish_worst.html").unlink(missing_ok=True)
    for filename in (
        "kompass_fourth_tier_border_map.html", "kompass_fourth_tier_compare_border.html",
        "kompass_bayern_meisterrunde_map.html", "kompass_bayern_abstiegsrunde_map.html",
        "kompass_bayern_compare_meisterrunde.html", "kompass_bayern_compare_split.html",
        "kompass_regionalliga_4x20_map_regionenmodell.html", "kompass_regionalliga_compare_regionenmodell.html",
    ):
        (OUTPUT_HTML_DIR / filename).unlink(missing_ok=True)
    for filename in ("kompass_fourth_tier_border.csv", "kompass_fourth_tier_border_away_metrics_per_club.csv",
                     "kompass_fourth_tier_border_away_metrics_per_league.csv", "kompass_fourth_tier_border_trips.csv",
                     "kompass_bayern_meisterrunde.csv", "kompass_bayern_abstiegsrunde.csv",
                     "kompass_regionalliga_4x20_regionenmodell.csv"):
        (OUTPUT_CSV_DIR / filename).unlink(missing_ok=True)

    def load_solution_csv(path: Path) -> pd.DataFrame:
        data = pd.read_csv(path)
        for col in ("Liga", "Verein"):
            data[col] = data[col].map(normalize_text)
        data["lat"] = pd.to_numeric(data["lat"], errors="raise")
        data["lon"] = pd.to_numeric(data["lon"], errors="raise")
        return data

    in_path = Path(INPUT_CSV)
    if not in_path.exists():
        raise FileNotFoundError(f"CSV not found: {INPUT_CSV}")
    df_rank1 = load_solution_csv(in_path)

    transitions = load_transitions(TRANSITIONS_JSON)
    source_season = transitions.get("source_season", "-")
    target_season = transitions.get("target_season", "-")
    weekly_snapshot = transitions.get("weekly_snapshot", {})
    weekly_history = load_weekly_projections(source_season, target_season) if source_season != "-" and target_season != "-" else {}
    if weekly_history.get("search_results") or weekly_snapshot:
        latest = weekly_history.get("snapshots", [])[-1] if weekly_history.get("snapshots") else {}
        if (not latest or weekly_snapshot.get("id") != latest["id"]
                or transitions.get("allocation_check") != latest.get("allocation_check")
                or weekly_snapshot.get("standings_hash") != latest["standings_hash"]
                or dict(zip(df_rank1["Verein"], df_rank1["Liga"])) != latest["assignments"]):
            raise RuntimeError("Hauptkarte und Sonntagsarchiv unterscheiden sich. Zuerst python kompass.py ausführen.")
    ranked_payload = load_ranked_solutions(SOLUTIONS_RANKED_JSON)
    ranked_entries_raw = ranked_payload.get("solutions", [])
    ranked_entries = ranked_entries_raw if isinstance(ranked_entries_raw, list) else []
    rank_meta: Dict[int, Dict[str, Any]] = {}
    for entry in ranked_entries:
        if not isinstance(entry, dict):
            continue
        try:
            rank_no = int(entry.get("rank", 0))
        except Exception:
            continue
        if rank_no > 0:
            rank_meta[rank_no] = entry
    best_score = rank_meta.get(1, {}).get("score_avg_away_km")
    best_score = 2 * float(best_score) if best_score is not None else None

    rank_data: Dict[int, Dict[str, Any]] = {}
    for rank in DISPLAY_MATRIX_RANKS:
        csv_path = Path(rank_csv_path(rank))
        if not csv_path.exists():
            continue
        df_rank = load_solution_csv(csv_path)
        rank_data[rank] = {"df": df_rank, "csv": str(csv_path)}

    if 1 not in rank_data:
        rank_data[1] = {"df": df_rank1, "csv": INPUT_CSV}

    worst_data: Optional[Dict[str, Any]] = None
    worst_csv_path = Path(INPUT_CSV_WISH_WORST)
    if worst_csv_path.exists():
        try:
            df_worst = load_solution_csv(worst_csv_path)
            worst_data = {"df": df_worst, "csv": str(worst_csv_path)}
        except Exception:
            worst_data = None
    wish_best_data: Optional[Dict[str, Any]] = None
    from kompass import (
        WISH_SA_ENABLED, Club, build_wish_table, compute_distance_matrix_km,
        wish_solution_is_acceptable,
    )
    wish_best_csv_path = Path(INPUT_CSV_WISH_BEST)
    if WISH_SA_ENABLED and wish_best_csv_path.exists():
        try:
            df_wish_best = load_solution_csv(wish_best_csv_path)
            if set(df_wish_best["Verein"]) == set(df_rank1["Verein"]):
                df_wish_best = df_wish_best.set_index("Verein").loc[df_rank1["Verein"]].reset_index()
                clubs = [Club(row.Verein, row.lat, row.lon) for row in df_rank1.itertuples()]
                distances = compute_distance_matrix_km(clubs)
                if wish_solution_is_acceptable(
                    pd.factorize(df_wish_best["Liga"])[0],
                    pd.factorize(df_rank1["Liga"])[0],
                    distances, build_wish_table(distances),
                ):
                    wish_best_data = {"df": df_wish_best, "csv": str(wish_best_csv_path)}
        except Exception:
            wish_best_data = None
    if wish_best_data is None:
        for path in (MAP_HTML_WISH_BEST, MAP_COMPARE_HTML_WISH):
            Path(path).unlink(missing_ok=True)
    initial_data: Optional[Dict[str, Any]] = None
    initial_csv_path = Path(INPUT_CSV_INITIAL)
    if initial_csv_path.exists():
        try:
            df_initial = load_solution_csv(initial_csv_path)
            initial_data = {"df": df_initial, "csv": str(initial_csv_path)}
        except Exception:
            initial_data = None
    initial_auto_data: Optional[Dict[str, Any]] = None
    initial_auto_csv_path = Path(INPUT_CSV_INITIAL_AUTO)
    if initial_auto_csv_path.exists():
        try:
            df_initial_auto = load_solution_csv(initial_auto_csv_path)
            initial_auto_data = {"df": df_initial_auto, "csv": str(initial_auto_csv_path)}
        except Exception:
            initial_auto_data = None
    initial_manual_data: Optional[Dict[str, Any]] = None
    initial_manual_csv_path = Path(INPUT_CSV_INITIAL_MANUAL)
    if initial_manual_csv_path.exists():
        try:
            df_initial_manual = load_solution_csv(initial_manual_csv_path)
            initial_manual_data = {"df": df_initial_manual, "csv": str(initial_manual_csv_path)}
        except Exception:
            initial_manual_data = None
    current_regionalliga_data: Optional[Dict[str, Any]] = None
    current_regionalliga_csv_path = Path(INPUT_CSV_CURRENT_REGIONALLIGA)
    if current_regionalliga_csv_path.exists():
        try:
            df_current_regionalliga = load_solution_csv(current_regionalliga_csv_path)
            current_regionalliga_data = {
                "df": df_current_regionalliga,
                "csv": str(current_regionalliga_csv_path),
            }
        except Exception:
            current_regionalliga_data = None

    df_map_rank1, map_coord_stats = resolve_map_coordinates(rank_data[1]["df"])
    changed_vs_rank2 = (
        compute_changed_teams(rank_data[1]["df"], rank_data[2]["df"])
        if 2 in rank_data
        else {}
    )
    unresolved_overlay = build_map(
        df_map_rank1,
        MAP_HTML,
        transitions,
        changed_teams=changed_vs_rank2 if changed_vs_rank2 else None,
        variant="matrix",
        changed_left_label="RANK1",
        changed_right_label="RANK2",
    )
    df_map_rank1.to_csv(MAP_COORDS_CSV, index=False, encoding="utf-8")
    missing_df = df_map_rank1[df_map_rank1["coord_source"] == "club_fallback"][["Liga", "Verein"]].copy()
    missing_df.to_csv(STADIUM_MISSING_CSV, index=False, encoding="utf-8")
    write_stadium_snapshot(df_map_rank1, STADIUM_SNAPSHOT_JSON)

    club_df, league_df, trips_df, _ = compute_metrics(rank_data[1]["df"])
    club_df.to_csv(CLUB_METRICS_CSV, index=False, encoding="utf-8")
    league_df.to_csv(LEAGUE_METRICS_CSV, index=False, encoding="utf-8")
    trips_df.head(100).to_csv(LONGEST_TRIPS_CSV, index=False, encoding="utf-8")
    print_summary(club_df, league_df, trips_df)

    variants: List[Dict[str, Any]] = []
    compare_links: List[Dict[str, str]] = []

    for rank in DISPLAY_MATRIX_RANKS:
        if rank not in rank_data:
            continue
        df_rank = rank_data[rank]["df"]
        map_path = rank_map_path(rank)
        if rank == 1:
            df_rank_map = df_map_rank1
        else:
            df_rank_map, _ = resolve_map_coordinates(df_rank)
            changed_vs_rank1 = compute_changed_teams(rank_data[1]["df"], df_rank)
            build_map(
                df_rank_map,
                map_path,
                transitions,
                changed_teams=changed_vs_rank1 if changed_vs_rank1 else None,
                variant=f"matrix_rank{rank}",
                changed_left_label="RANK1",
                changed_right_label=f"RANK{rank}",
            )
            compare_path = rank_compare_path(rank)
            create_compare_html(
                html_asset_name(MAP_HTML),
                html_asset_name(map_path),
                compare_path,
                left_title="Distanzmatrix-Optimierung (Rank 1)",
                right_title=f"Distanzmatrix-Optimierung (Rank {rank})",
            )
            compare_links.append({"href": html_asset_name(compare_path), "label": f"Rank 1 vs Rank {rank}"})
            print(f"Karte (Rank-{rank}-Vergleich): {map_path}")
            print(f"Kartenvergleich: {compare_path}")
            print(f"Sichtbare Unterschiede Rank1/Rank{rank}: {len(changed_vs_rank1)}")

        club_df_rank, league_df_rank, trips_df_rank, cross_trips_df_rank = compute_metrics(df_rank)
        meta = rank_meta.get(rank, {})
        variants.append(
            build_variant_payload(
                f"rank{rank}",
                f"Rank {rank} (Matrix)",
                html_asset_name(map_path),
                df_rank,
                club_df_rank,
                league_df_rank,
                trips_df_rank,
                cross_trips_df_rank,
                rank_info={
                    "rank": rank,
                    "rank_label": f"Rank {rank} (Distanzmatrix)",
                    "score_avg_away_km": club_df_rank["Durchschnitt_Auswaerts_km"].mean(),
                    "gap_to_best_km": 2 * float(meta.get("gap_to_best_km", 0.0)),
                },
            )
        )

    if initial_data is not None:
        changed_initial_vs_rank1 = compute_changed_teams(initial_data["df"], rank_data[1]["df"])
        df_initial_map, _ = resolve_map_coordinates(initial_data["df"])
        build_map(
            df_initial_map,
            MAP_HTML_INITIAL,
            transitions,
            changed_teams=changed_initial_vs_rank1 if changed_initial_vs_rank1 else None,
            variant="initial",
            changed_left_label="INITIAL",
            changed_right_label="RANK1",
        )
        create_compare_html(
            html_asset_name(MAP_HTML_INITIAL),
            html_asset_name(MAP_HTML),
            MAP_COMPARE_HTML_INITIAL,
            left_title="Initialverteilung",
            right_title="Distanzmatrix-Optimierung (Rank 1)",
        )
        print(f"Karte (Initial): {MAP_HTML_INITIAL}")
        print(f"Kartenvergleich: {MAP_COMPARE_HTML_INITIAL}")
        print(f"Sichtbare Unterschiede Initial/Rank1: {len(changed_initial_vs_rank1)}")

    if initial_auto_data is not None and initial_manual_data is not None:
        changed_auto_manual = compute_changed_teams(initial_auto_data["df"], initial_manual_data["df"])
        df_initial_auto_map, _ = resolve_map_coordinates(initial_auto_data["df"])
        build_map(
            df_initial_auto_map,
            MAP_HTML_INITIAL_AUTO,
            transitions,
            changed_teams=None,
            variant="initial_auto",
        )
        df_initial_manual_map, _ = resolve_map_coordinates(initial_manual_data["df"])
        build_map(
            df_initial_manual_map,
            MAP_HTML_INITIAL_MANUAL,
            transitions,
            changed_teams=changed_auto_manual if changed_auto_manual else None,
            variant="initial_manual",
            changed_left_label="INITIAL_AUTO",
            changed_right_label="INITIAL_MANUAL",
        )
        create_compare_html(
            html_asset_name(MAP_HTML_INITIAL_AUTO),
            html_asset_name(MAP_HTML_INITIAL_MANUAL),
            MAP_COMPARE_HTML_INITIAL_AUTO_MANUAL,
            left_title="Initialverteilung (Auto)",
            right_title="Initialverteilung (Manuell)",
        )
        print(f"Kartenvergleich: {MAP_COMPARE_HTML_INITIAL_AUTO_MANUAL}")
        print(f"Sichtbare Unterschiede Initial-Auto/Initial-Manuell: {len(changed_auto_manual)}")

    current_regionalliga_score: Optional[float] = None
    classic = load_transitions(TRANSITIONS_JSON, model_name=CLASSIC_MODEL_ID)
    has_classic_projection = bool(classic.get("leagues"))
    if current_regionalliga_data is not None:
        df_current_regionalliga_map, _ = resolve_map_coordinates(current_regionalliga_data["df"])
        if has_classic_projection:
            expected = {row["team"]: league for league, group in classic["leagues"].items() for row in group["teams"]}
            if dict(zip(df_current_regionalliga_map["Verein"], df_current_regionalliga_map["Liga"])) != expected:
                raise ValueError("Classic Regionalliga CSV and season transitions disagree. Run kompass.py first.")
        build_map(
            df_current_regionalliga_map,
            MAP_HTML_CURRENT_REGIONALLIGA,
            classic if has_classic_projection else transitions,
            changed_teams=None,
            variant="current_regionalliga",
            as_of_note=f'Projektion {classic["target_season"]}' if has_classic_projection else "",
        )
        club_df_crl, league_df_crl, trips_df_crl, cross_trips_df_crl = compute_metrics(
            current_regionalliga_data["df"]
        )
        current_regionalliga_score = float(club_df_crl["Durchschnitt_Auswaerts_km"].mean())
        variants.append(
            build_variant_payload(
                "current_regionalliga",
                "Klassische Regionalligen" if has_classic_projection else "Regionalliga-Herkunft des Kompass-Pools",
                html_asset_name(MAP_HTML_CURRENT_REGIONALLIGA),
                current_regionalliga_data["df"],
                club_df_crl,
                league_df_crl,
                trips_df_crl,
                cross_trips_df_crl,
                rank_info={
                    "rank": 0,
                    "rank_label": "Aktuelle Regionalligen",
                    "score_avg_away_km": current_regionalliga_score,
                    "gap_to_best_km": 0.0,
                },
                show_club_list=has_classic_projection,
                note=("Projizierte Kader nach den Auf- und Abstiegsregeln der fünf Verbände."
                      if has_classic_projection else "Herkunfts-/Zielstaffeln des 80er-Reform-Pools."),
            )
        )
        print(f"Karte (Aktuelle Regionalligen): {MAP_HTML_CURRENT_REGIONALLIGA}")

    fourth_tier = add_fourth_tier_variants(variants, compare_links, transitions.get("source_season", "-"))

    if wish_best_data is not None:
        changed_wish_best = compute_changed_teams(rank_data[1]["df"], wish_best_data["df"])
        df_wish_best_map, _ = resolve_map_coordinates(wish_best_data["df"])
        build_map(
            df_wish_best_map,
            MAP_HTML_WISH_BEST,
            transitions,
            changed_teams=changed_wish_best if changed_wish_best else None,
            variant="wish_best",
            changed_left_label="RANK1",
            changed_right_label="WISH-BEST",
        )
        create_compare_html(
            html_asset_name(MAP_HTML),
            html_asset_name(MAP_HTML_WISH_BEST),
            MAP_COMPARE_HTML_WISH,
            left_title="Distanzmatrix-Optimierung (Rank 1)",
            right_title="Wunschlisten-Optimierung (Beste Coverage)",
        )
        compare_links.append({"href": html_asset_name(MAP_COMPARE_HTML_WISH), "label": "Rank 1 vs Wunschlisten-Best"})
        club_df_wb, league_df_wb, trips_df_wb, cross_trips_df_wb = compute_metrics(wish_best_data["df"])
        wish_best_score_computed = float(club_df_wb["Durchschnitt_Auswaerts_km"].mean())
        variants.append(
            build_variant_payload(
                "wish_best",
                "Wunschlisten-Optimierung (Beste Coverage)",
                html_asset_name(MAP_HTML_WISH_BEST),
                wish_best_data["df"],
                club_df_wb,
                league_df_wb,
                trips_df_wb,
                cross_trips_df_wb,
                rank_info={
                    "rank": 0,
                    "rank_label": "Wunschlisten-Best",
                    "score_avg_away_km": wish_best_score_computed,
                    "gap_to_best_km": wish_best_score_computed - float(best_score) if best_score is not None else 0.0,
                },
            )
        )
        print(f"Karte (Wunschlisten-Beste): {MAP_HTML_WISH_BEST}")
        print(f"Kartenvergleich: {MAP_COMPARE_HTML_WISH}")
        print(f"Sichtbare Unterschiede Rank1/Wish-Best: {len(changed_wish_best)}")

    if worst_data is not None:
        changed_vs_rank1 = compute_changed_teams(rank_data[1]["df"], worst_data["df"])
        df_worst_map, _ = resolve_map_coordinates(worst_data["df"])
        build_map(
            df_worst_map,
            MAP_HTML_WORST,
            transitions,
            changed_teams=changed_vs_rank1 if changed_vs_rank1 else None,
            variant="matrix_worst",
            changed_left_label="RANK1",
            changed_right_label="WORST",
        )
        create_compare_html(
            html_asset_name(MAP_HTML),
            html_asset_name(MAP_HTML_WORST),
            MAP_COMPARE_HTML_WORST,
            left_title="Distanzmatrix-Optimierung (Rank 1)",
            right_title="Worst-Case-Optimierung (Maximale Distanz)",
        )
        compare_links.append({"href": html_asset_name(MAP_COMPARE_HTML_WORST), "label": "Rank 1 vs Worst-Case"})
        print(f"Karte (Worst-Case): {MAP_HTML_WORST}")
        print(f"Kartenvergleich: {MAP_COMPARE_HTML_WORST}")
        print(f"Sichtbare Unterschiede Rank1/Worst: {len(changed_vs_rank1)}")

        club_df_worst, league_df_worst, trips_df_worst, cross_trips_df_worst = compute_metrics(worst_data["df"])
        worst_score_computed = float(club_df_worst["Durchschnitt_Auswaerts_km"].mean())
        variants.append(
            build_variant_payload(
                "worst",
                "Worst-Case-Optimierung (Maximale Distanz)",
                html_asset_name(MAP_HTML_WORST),
                worst_data["df"],
                club_df_worst,
                league_df_worst,
                trips_df_worst,
                cross_trips_df_worst,
                rank_info={
                    "rank": 0,
                    "rank_label": "Worst-Case",
                    "score_avg_away_km": worst_score_computed,
                    "gap_to_best_km": (
                        worst_score_computed - float(best_score)
                        if best_score is not None
                        else 0.0
                    ),
                },
                show_club_list=False,
            )
        )

    if transitions:
        print()
        print(
            f"Overlay-Marker: RL-Absteiger={len(transitions.get('relegated_from_regionalliga', []))}, "
            f"Aufsteiger 3. Liga={len(transitions.get('promoted_to_3liga', []))}, "
            f"Absteiger 3. Liga={len(transitions.get('relegated_from_3liga', []))}, "
            f"Aufsteiger Oberliga={len(transitions.get('promoted_from_oberliga', []))}"
        )
    if unresolved_overlay:
        print(f"Ohne Koordinate (Overlay ausgelassen): {sorted(set(unresolved_overlay))}")

    requested_runs = ranked_payload.get("requested_runs")
    unique_solutions = ranked_payload.get("unique_solutions")
    second_score = rank_meta.get(2, {}).get("score_avg_away_km")
    worst_score = worst_score_computed if worst_data is not None else None
    if wish_best_data is None:
        wish_best_score_computed = None
    if current_regionalliga_data is None:
        current_regionalliga_score = None
    gap_text = "-"
    try:
        if best_score is not None and second_score is not None:
            gap_text = format_travel_km(2 * float(second_score) - best_score)
    except Exception:
        gap_text = "-"

    source_season = transitions.get("source_season", "-")
    target_season = transitions.get("target_season", "-")
    regionalliga_travel = (
        build_regionalliga_travel_comparison(club_df, club_df_crl, source_season, target_season)
        if current_regionalliga_data is not None else {}
    )
    history_report = build_history_report(
        source_season, target_season,
        dict(zip(df_rank1["Verein"], df_rank1["Liga"])), ranked_payload.get("generated_at"),
    ) if source_season != "-" and target_season != "-" else {"available": False}
    export_history_report(history_report, OUTPUT_JSON_DIR / "recalculation_changes.json",
                          OUTPUT_CSV_DIR / "kompass_recalculation_changes_per_club.csv")
    if weekly_history:
        grounds = load_verified_stadiums(source_season)
        for index, week in enumerate(weekly_history["snapshots"]):
            travel = weekly_history.get("search_results", {}).get(week.get("solution_key"), {}).get("travel")
            if travel and travel["modes"]["air"]["assignments"] == week["assignments"]:
                week["travel"] = dict(travel, grounds={
                    t: [grounds[t]["lat"], grounds[t]["lon"]] for t in week["assignments"]})
            frame = pd.DataFrame([{"Verein": team, "Liga": league,
                                   "lat": grounds[team]["lat"], "lon": grounds[team]["lon"]}
                                  for team, league in week["assignments"].items()])
            mapped, _ = resolve_map_coordinates(frame)
            filename = f'kompass_weekly_{week["as_of"].replace("-", "_")}.html'
            comparison = weekly_history["summary"]["comparisons"][index - 1] if index else {}
            changes = {row["team"]: (row["from_league"], row["to_league"])
                       for row in comparison.get("switched", [])}
            unresolved = build_map(mapped, str(OUTPUT_HTML_DIR / filename), week.get("transitions", {}),
                                   changed_teams=changes, variant="matrix", changed_left_label="Vorwoche",
                                   changed_right_label=week["as_of"],
                                   as_of_note=f'Rekonstruierte Projektion zum {week["as_of"]} – heutiger Spielwertungsstand')
            if unresolved:
                raise RuntimeError("Missing weekly map coordinates: " + ", ".join(unresolved))
            week["map_href"] = filename
        build_stability_map(weekly_history, grounds, OUTPUT_HTML_DIR / "kompass_stability.html")
        weekly_history["stability_map"] = "kompass_stability.html"
        export_weekly_metrics(weekly_history)
    third_tier = build_third_tier_report(source_season)
    variants.extend(third_tier.get("map_variants", []))
    season_note = f"Quellsaison {source_season} → Reform {target_season}."
    if transitions.get("is_projection"):
        season_note += " Vorläufige Projektion aus laufenden Tabellen; Auf-/Abstiege sind Modellannahmen."
    forced_teams = [
        team for teams in transitions.get("forced_regionalliga_relegations", {}).values()
        for team in teams
    ]
    main_variants = [v for v in variants if v["id"] in {"rank1", "current_regionalliga"}]
    page_data = {
        "dashboard": dashboard_data(latest, grounds, source_season,
                                    weekly_history["search_results"][latest["solution_key"]]["ranked"])
                     if weekly_history.get("search_results") and latest.get("allocation_check") else {},
        "map_models": [m for m in MAP_MODELS if m["id"] in {"kompass", "current"}],
        "regionalliga_travel": regionalliga_travel,
        "classic_regionalliga": classic,
        "fourth_tier": fourth_tier,
        "third_tier": third_tier,
        "source_season": source_season,
        "target_season": target_season,
        "recalculation_history": history_report,
        "weekly_history": {key: value for key, value in weekly_history.items() if key != "search_results"},
        "weekly_snapshot": weekly_snapshot,
        "reform_qualification": transitions.get("reform_qualification", {}),
        "subtitle": f"Vier Staffeln, 80 Vereine. Diese Modellrechnung nutzt die Tabellen aus {source_season}. "
                    "Die offizielle Qualifikationssaison ist 2027/28.",
        "forced_relegations_note": (
            f"Sonderfälle der Quellsaison {source_season}: {', '.join(forced_teams)} werden als Regionalliga-Absteiger behandelt."
            if forced_teams else ""
        ),
        "simple_explanation": (
            "Die Distanzmatrix-Optimierung sucht die Aufteilung mit den kürzesten Auswärtsfahrten (Rank 1). "
            "Die Karte der bestehenden Struktur zeigt die fünf Regionalligen nach Auf- und Abstieg. "
            "Die maximale gefundene Distanz dient nur als rechnerischer Vergleich."
        ),
        "model_explanations": [
            {
                "title": "Matrix-Methode",
                "target_variant": "rank1",
                "text": (
                    "Alle Vereinsstandorte werden paarweise in einer Distanzmatrix verglichen. Ausgehend von "
                    "Startverteilungen tauscht der Optimierer wiederholt 2, 3 oder 4 Vereine zwischen Staffeln "
                    "und behält bessere Lösungen. Rank 1 ist die beste gefundene 4x20-Aufteilung."
                ),
            },
            {
                "title": "Wunschlisten-Optimierung",
                "target_variant": "wish_best",
                "text": (
                    "Für jeden Verein wird eine Wunschliste der 19 geografisch nächsten Nachbarn gebaut. "
                    "Optimiert wird nicht direkt die Gesamtdistanz, sondern wie viele dieser Wunschgegner "
                    "in derselben 20er-Staffel landen. Die längste Reise und der höchste Vereinsdurchschnitt "
                    "dürfen die Matrix-Lösung nicht überschreiten."
                ),
            },
            {
                "title": "Klassische Regionalligen",
                "target_variant": "current_regionalliga",
                "text": (
                    "Die Kader der fünf Verbandsstaffeln berücksichtigen Aufstieg, Abstieg und Oberliga-Zugänge. "
                    "Die Reisewerte werden für Vereine verglichen, die in beiden Szenarien spielen."
                    if has_classic_projection else
                    "Diese Karte gruppiert den Kompass-Pool nach den fünf Herkunfts- und Zielstaffeln."
                ),
            },
        ],
        "model_cards": build_model_cards(main_variants),
        "chart_groups": build_chart_groups(rank_data[1]["df"], main_variants),
        "takeaways": build_key_takeaways(main_variants),
        "meta_cards": [
            {"label": "Letzter Lauf", "value": datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
            {"label": "Quellsaison", "value": source_season},
            {"label": "Szenariosaison", "value": target_season},
            {"label": "Modus", "value": transitions.get("reform_rule", "–")},
            {"label": "Derby-Regel", "value": "Keine automatische Derbyzuordnung"},
            {"label": "Quellen-Priorität", "value": " -> ".join(transitions.get("source_priority", ["fupa", "wikipedia"]))},
        ],
        "search_cards": [
            {"label": "Multi-Start Läufe", "value": str(requested_runs) if requested_runs is not None else "-"},
            {"label": "Eindeutige Lösungen", "value": str(unique_solutions) if unique_solutions is not None else "-"},
            {"label": "Rank-1 Score (Hin und Rück)", "value": format_travel_km(best_score)},
            {"label": "Gap Rank2-Rank1", "value": gap_text},
            {"label": "Verfügbare Ranks", "value": ", ".join(str(r) for r in sorted(rank_data.keys()))},
            {
                "label": "Aktuelle Regionalligen",
                "value": format_travel_km(current_regionalliga_score),
            },
            {
                "label": "Wunschlisten-Best",
                "value": format_travel_km(wish_best_score_computed),
            },
            {
                "label": "Worst-Case",
                "value": format_travel_km(worst_score),
            },
            {
                "label": "Stadionkoordinaten",
                "value": (
                    f"{map_coord_stats['stadium']}/{map_coord_stats['total']} Stadion, "
                    f"{map_coord_stats['fallback_club']} Club-Fallback"
                ),
            },
        ],
        "variants": variants,
    }
    variant_ids = {variant["id"] for variant in main_variants}
    page_data["model_explanations"] = [
        explanation for explanation in page_data["model_explanations"]
        if explanation["target_variant"] in variant_ids
    ]
    if wish_best_data is None:
        page_data["search_cards"] = [
            card for card in page_data["search_cards"]
            if card["label"] != "Wunschlisten-Best"
        ]
    create_index_html(page_data, INDEX_HTML)
    docs_count = sync_pages_docs(OUTPUT_HTML_DIR, PAGES_DOCS_DIR)

    print()
    print(f"Karte: {MAP_HTML}")
    print(
        "Kartenkoordinaten: "
        f"{map_coord_stats['stadium']}/{map_coord_stats['total']} Stadion-Koordinaten, "
        f"{map_coord_stats['fallback_club']} Club-Fallbacks"
    )
    print(f"Map-Koordinaten (Debug): {MAP_COORDS_CSV}")
    print(f"Stadion-Snapshot: {STADIUM_SNAPSHOT_JSON}")
    print(f"Fehlende Stadiondaten: {STADIUM_MISSING_CSV}")
    print(f"Pro Verein: {CLUB_METRICS_CSV}")
    print(f"Pro Liga: {LEAGUE_METRICS_CSV}")
    print(f"Laengste Reisen (Top 100): {LONGEST_TRIPS_CSV}")
    print(f"Index: {INDEX_HTML}")
    print(f"GitHub Pages (/docs): {PAGES_DOCS_DIR} ({docs_count} HTML-Dateien)")


if __name__ == "__main__":
    main()
