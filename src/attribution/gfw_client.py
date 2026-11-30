import os
from datetime import datetime, timedelta

import requests

BASE = "https://gateway.api.globalfishingwatch.org/v3"


def headers():
    token = os.environ.get("GFW_TOKEN")
    if not token:
        raise RuntimeError("Set GFW_TOKEN in .env or environment variables.")
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def bbox_geojson(bbox, pad_deg=0.15):
    west, south, east, north = bbox
    west -= pad_deg
    south -= pad_deg
    east += pad_deg
    north += pad_deg
    return {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[west, south], [east, south], [east, north], [west, north], [west, south]]],
            },
        }],
    }


def candidate_window(detected_at: str):
    detected_dt = datetime.fromisoformat(detected_at.replace("Z", "+00:00"))
    start = (detected_dt - timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    end = (detected_dt + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return start, end


def fetch_candidate_vessels(bbox, start_iso, end_iso):
    params = {
        "format": "JSON",
        "group-by": "VESSEL_ID",
        "temporal-resolution": "ENTIRE",
        "datasets[0]": "public-global-presence:latest",
        "date-range": f"{start_iso},{end_iso}",
        "spatial-aggregation": "true",
    }
    resp = requests.post(
        f"{BASE}/4wings/report",
        headers=headers(),
        params=params,
        json={"geojson": bbox_geojson(bbox)},
        timeout=100,
    )
    resp.raise_for_status()
    return resp.json().get("entries", [[]])[0]


def score_candidate(candidate, rank):
    proximity = max(0.25, 1.0 - 0.12 * (rank - 1))
    temporality = max(0.25, 0.9 - 0.08 * (rank - 1))
    parity = max(0.25, 0.75 - 0.06 * (rank - 1))
    composite = 0.45 * proximity + 0.35 * temporality + 0.20 * parity
    return {
        "mmsi": str(candidate.get("mmsi") or candidate.get("vesselId") or "unknown"),
        "vessel_name": candidate.get("shipName") or candidate.get("vesselName") or "Unknown vessel",
        "scores": {
            "parity": round(parity, 3),
            "proximity": round(proximity, 3),
            "temporality": round(temporality, 3),
        },
        "composite_confidence": round(composite, 3),
        "rank": rank,
        "track": [],
    }


def attribute_detection(detection):
    geom = detection.get("slick_geometry", {})
    geom_type = geom.get("type", "Polygon")
    coords = geom.get("coordinates", [[[]]])
    # Guard for MultiPolygon: coordinates[poly_idx][ring_idx][point_idx]
    # Guard for Polygon:      coordinates[ring_idx][point_idx]
    if geom_type == "MultiPolygon":
        ring = max((poly[0] for poly in coords if poly), key=len, default=None)
    else:
        ring = coords[0] if coords else None
    if not ring:
        raise RuntimeError("Detection has no geometry coordinates to query.")
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    start, end = candidate_window(detection["detected_at"])
    raw = fetch_candidate_vessels([min(lons), min(lats), max(lons), max(lats)], start, end)
    candidates = [score_candidate(c, i + 1) for i, c in enumerate(raw[:5])]
    return {
        "detection_id": detection["detection_id"],
        "window": {"start": start, "end": end},
        "dark_vessel_flag": len(candidates) == 0,
        "candidates": candidates,
    }

