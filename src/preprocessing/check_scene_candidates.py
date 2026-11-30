"""
Before downloading a full Sentinel-1 scene, check whether its labeled
DARTIS patch actually falls inside the scene's real footprint.

Queries the Copernicus Data Space OData API for each candidate scene's
footprint polygon (lightweight metadata call, no download), then checks
whether the patch centroid is inside it.

Usage:
    python check_scene_candidates.py
"""
import time
import requests
import pandas as pd
from pathlib import Path
from shapely.geometry import Point, shape
from shapely import wkt

TAB_PATH = Path("data/raw/dartis_2019/DARTIS_2019.tab")
ODATA_BASE = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"

# How many "ow" (open-water oil) candidates to check, biggest label_size first
N_CANDIDATES = 8


def load_tab(tab_path: Path) -> pd.DataFrame:
    with open(tab_path, encoding="utf-8") as f:
        lines = f.readlines()
    end_idx = next(i for i, l in enumerate(lines) if l.strip() == "*/")
    return pd.read_csv(tab_path, sep="\t", skiprows=end_idx + 1)


def get_footprint(scene_id: str):
    """Query Copernicus OData API for a product's footprint polygon."""
    # scene_id looks like: S1B_IW_GRDH_1SDV_..._39B8.SAFE
    name = scene_id.replace(".SAFE", "")
    url = f"{ODATA_BASE}?$filter=Name eq '{name}.SAFE'&$expand=Attributes"
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("value"):
            return None
        footprint_wkt = data["value"][0].get("Footprint")
        if footprint_wkt is None:
            return None
        # Footprint is usually returned as "geography'SRID=4326;POLYGON((...))'"
        wkt_str = footprint_wkt.split(";", 1)[-1].strip("'")
        return wkt.loads(wkt_str)
    except Exception as e:
        print(f"    [warn] footprint lookup failed for {name}: {e}")
        return None


def main():
    df = load_tab(TAB_PATH)
    subset_col = "Image set (subset; oc : oil/coast; ow : ...)"
    fname_col = "IMAGE (jpg_file)"
    sid_col = "ID (Sentinel_ID)"
    size_col = "Size [pixel] (label_size)"

    ow_df = df[df[subset_col] == "ow"].dropna(subset=[size_col])
    ow_df = ow_df.sort_values(size_col, ascending=False)

    # One candidate per unique scene (avoid checking the same scene twice)
    seen_scenes = set()
    candidates = []
    for _, row in ow_df.iterrows():
        sid = row[sid_col]
        if sid in seen_scenes:
            continue
        seen_scenes.add(sid)
        candidates.append(row)
        if len(candidates) >= N_CANDIDATES:
            break

    print(f"Checking {len(candidates)} candidate scenes...\n")
    results = []
    for row in candidates:
        sid = row[sid_col]
        fname = row[fname_col]
        # Patch centroid (average of the 4 corners)
        lon = (row["Longitude (patch_ul_lon)"] + row["Longitude (patch_br_lon)"]) / 2
        lat = (row["Latitude (patch_ul_lat)"] + row["Latitude (patch_br_lat)"]) / 2

        print(f"  {fname}  scene={sid[:40]}...")
        footprint = get_footprint(sid)
        time.sleep(0.5)  # be polite to the API

        if footprint is None:
            print(f"    -> footprint lookup FAILED, skip")
            results.append({"filename": fname, "scene_id": sid, "status": "lookup_failed"})
            continue

        pt = Point(lon, lat)
        inside = footprint.contains(pt)
        # Also check how far inside/outside for a margin of confidence
        dist_deg = pt.distance(footprint.boundary) if not footprint.is_empty else None

        status = "INSIDE" if inside else "outside"
        print(f"    -> patch centroid ({lon:.3f},{lat:.3f}) is {status} footprint")
        results.append({
            "filename": fname, "scene_id": sid,
            "lon": lon, "lat": lat,
            "inside": inside, "status": status,
        })

    results_df = pd.DataFrame(results)
    print(f"\n{'='*60}")
    print("Summary")
    print(f"{'='*60}")
    print(results_df.to_string())

    good = results_df[results_df.get("inside", False) == True]
    if len(good) > 0:
        print(f"\nRECOMMENDED: {len(good)} candidate(s) confirmed inside footprint:")
        for _, r in good.iterrows():
            print(f"  {r['filename']}  ->  {r['scene_id']}")
    else:
        print("\nNo candidates confirmed inside footprint. Try increasing N_CANDIDATES.")


if __name__ == "__main__":
    main()