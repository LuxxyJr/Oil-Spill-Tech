"""
Convert a binary slick mask raster into GeoJSON detection objects.

This is the bridge between SAR segmentation and AIS attribution: each feature
gets geometry, bbox, area, elongation, and an optional probability confidence.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape, mapping


def parse_args():
    p = argparse.ArgumentParser(description="Extract slick detections from a mask GeoTIFF.")
    p.add_argument("--mask", type=Path, default=Path("data/processed/slick_mask.tif"))
    p.add_argument("--prob", type=Path, default=None, help="Optional probability raster from infer_scene.py --write-prob")
    p.add_argument("--out", type=Path, default=Path("data/processed/slick_detections.geojson"))
    p.add_argument("--min-pixels", type=int, default=200, help="Drop tiny connected components.")
    return p.parse_args()


def elongation_from_geometry(geom) -> float:
    rect = geom.minimum_rotated_rectangle
    coords = list(rect.exterior.coords)
    edges = [
        np.hypot(coords[i + 1][0] - coords[i][0], coords[i + 1][1] - coords[i][1])
        for i in range(4)
    ]
    long_edge = max(edges)
    short_edge = max(min(edges), 1e-12)
    return float(long_edge / short_edge)


def main():
    args = parse_args()
    if not args.mask.exists():
        sys.exit(f"[error] mask not found: {args.mask}")

    with rasterio.open(args.mask) as src:
        mask = src.read(1)
        transform = src.transform
        crs = src.crs

    prob = None
    if args.prob:
        if not args.prob.exists():
            sys.exit(f"[error] probability raster not found: {args.prob}")
        with rasterio.open(args.prob) as src:
            prob = src.read(1)

    features = []
    for geom_json, value in shapes(mask.astype(np.uint8), mask=mask == 1, transform=transform):
        if int(value) != 1:
            continue
        geom = shape(geom_json)
        pixel_area = int(round(geom.area / abs(transform.a * transform.e)))
        if pixel_area < args.min_pixels:
            continue

        minx, miny, maxx, maxy = geom.bounds
        confidence = None
        if prob is not None:
            window = rasterio.windows.from_bounds(minx, miny, maxx, maxy, transform=transform)
            row0 = max(0, int(np.floor(window.row_off)))
            row1 = min(prob.shape[0], int(np.ceil(window.row_off + window.height)))
            col0 = max(0, int(np.floor(window.col_off)))
            col1 = min(prob.shape[1], int(np.ceil(window.col_off + window.width)))
            vals = prob[row0:row1, col0:col1]
            vals = vals[np.isfinite(vals)]
            confidence = float(vals.mean()) if vals.size else None

        features.append({
            "type": "Feature",
            "geometry": mapping(geom),
            "properties": {
                "id": f"slick_{len(features) + 1:04d}",
                "area_pixels": pixel_area,
                "bbox": [minx, miny, maxx, maxy],
                "elongation": elongation_from_geometry(geom),
                "confidence": confidence,
                "crs": str(crs),
            },
        })

    features.sort(
        key=lambda f: (f["properties"]["area_pixels"], f["properties"]["elongation"]),
        reverse=True,
    )
    payload = {"type": "FeatureCollection", "features": features}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"[done] wrote {len(features)} detection(s) -> {args.out}")


if __name__ == "__main__":
    main()
