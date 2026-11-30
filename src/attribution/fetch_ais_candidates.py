"""
Step 5 - AIS Attribution Engine, data-pull half.

Given a confirmed slick detection (bbox + timestamp from the SAR patch),
pull candidate vessels present nearby in the -8h/+6h window, then fetch
each candidate's full track for scoring (parity/proximity/temporality).

Usage:
    export GFW_TOKEN="your_token_here"
    python fetch_ais_candidates.py
"""

import os
import sys
import requests

BASE = "https://gateway.api.globalfishingwatch.org/v3"

# --- Demo case: tow-0001.jpg (DARTIS_2019, ow subset) ---
# Slick detected 2019-01-01T03:42:35 to 03:43:50
# Patch bbox (lon/lat): 32.9865,33.2100 to 33.1445,33.3063
DETECTED_AT = "2019-01-01T03:42:35Z"
BBOX = {
    "west": 32.9865,
    "south": 33.2100,
    "east": 33.1445,
    "north": 33.3063,
}

# Pad the bbox a bit — a vessel that discharged near the edge of the patch
# may have drifted/moved outside it by the time of detection.
PAD_DEG = 0.15
BBOX_PADDED = {
    "west": BBOX["west"] - PAD_DEG,
    "south": BBOX["south"] - PAD_DEG,
    "east": BBOX["east"] + PAD_DEG,
    "north": BBOX["north"] + PAD_DEG,
}

# -8h to +6h window around detection, per the Cerulean methodology
from datetime import datetime, timedelta, timezone

detected_dt = datetime.fromisoformat(DETECTED_AT.replace("Z", "+00:00"))
window_start = (detected_dt - timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
window_end = (detected_dt + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def get_headers():
    token = os.environ.get("GFW_TOKEN")
    if not token:
        sys.exit("[error] Set GFW_TOKEN before fetching AIS candidates.")
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def get_candidate_vessels():
    """Step 1: who was present in the padded bbox during the time window?"""
    geojson = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[
                    [BBOX_PADDED["west"], BBOX_PADDED["south"]],
                    [BBOX_PADDED["east"], BBOX_PADDED["south"]],
                    [BBOX_PADDED["east"], BBOX_PADDED["north"]],
                    [BBOX_PADDED["west"], BBOX_PADDED["north"]],
                    [BBOX_PADDED["west"], BBOX_PADDED["south"]],
                ]]
            }
        }]
    }

    params = {
        "format": "JSON",
        "group-by": "VESSEL_ID",
        "temporal-resolution": "ENTIRE",
        "datasets[0]": "public-global-presence:latest",
        "date-range": f"{window_start},{window_end}",
        "spatial-aggregation": "true",
    }

    resp = requests.post(
        f"{BASE}/4wings/report",
        headers=get_headers(),
        params=params,
        json={"geojson": geojson},
        timeout=100,
    )
    resp.raise_for_status()
    return resp.json().get("entries", [[]])[0]  # entries is nested per dataset


def get_vessel_track(vessel_id, start_iso, end_iso):
    """Step 2: full position track for one candidate, for geometric scoring."""
    params = {
        "vessels[0]": vessel_id,
        "start-date": start_iso,
        "end-date": end_iso,
        "format": "GEOJSON",
    }
    resp = requests.get(
        f"{BASE}/vessels/{vessel_id}/tracks",
        headers=get_headers(),
        params=params,
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


if __name__ == "__main__":
    candidates = get_candidate_vessels()
    print(f"{len(candidates)} candidate vessel(s) in window {window_start} to {window_end}")

    if not candidates:
        print("No AIS match -> label this detection 'likely_dark_vessel' (per proposal Section 6).")

    for c in candidates:
        vid = c.get("vesselId")
        name = c.get("shipName", "unknown")
        mmsi = c.get("mmsi", "unknown")
        print(f"  - {name} (MMSI {mmsi}, vessel_id {vid})")

        track = get_vessel_track(vid, window_start, window_end)
        out_path = f"track_{mmsi or vid}.geojson"
        with open(out_path, "w") as f:
            import json
            json.dump(track, f)
        print(f"    track saved -> {out_path}")
