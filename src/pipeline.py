"""
SegFault — Full Pipeline Orchestrator

Chains all pipeline stages in a single command:

  1. Scene inference   (U-Net sliding-window -> mask + probability raster)
  2. Detection extract (mask -> GeoJSON slick detections)
  3. AIS attribution   (for each detection, query GFW -> ranked vessel candidates)
  4. Frontend export   (merge detections + attribution -> pipelineData.js + JSON)

Usage:
    python src/pipeline.py --scene data/processed/preprocessed_slick.tif
    python src/pipeline.py --scene data/processed/preprocessed_slick.tif --skip-attribution
    python src/pipeline.py --scene data/processed/preprocessed_slick.tif --dry-run

If GFW_TOKEN is not set or the API is unreachable, attribution degrades
gracefully — detections are flagged as likely_dark_vessel instead of crashing.
"""

import argparse
import json
import os
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

# Ensure src/ is importable regardless of working directory
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")


# ────────────────────────────────────────────────────────────────────────────
# CLI
# ────────────────────────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(
        description="SegFault end-to-end pipeline: inference -> extraction -> attribution -> export"
    )
    # Inputs
    p.add_argument("--scene", type=Path,
                   default=ROOT / "data" / "processed" / "preprocessed_slick.tif",
                   help="Preprocessed Sentinel-1 GeoTIFF")
    p.add_argument("--model", type=Path,
                   default=ROOT / "models" / "segmentation" / "checkpoints" / "unet_resnet34_oil_best.pth",
                   help="Trained U-Net checkpoint")

    # Inference params
    p.add_argument("--read-tile", type=int, default=640)
    p.add_argument("--tile", type=int, default=256)
    p.add_argument("--stride", type=int, default=128)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--threshold", type=float, default=0.5)
    p.add_argument("--min-pixels", type=int, default=200,
                   help="Drop connected components smaller than this")

    # Pipeline control
    p.add_argument("--detected-at", default=None,
                   help="Override detection timestamp (ISO format). "
                        "Auto-extracted from scene filename if not set.")
    p.add_argument("--skip-inference", action="store_true",
                   help="Skip inference; reuse existing mask/prob rasters")
    p.add_argument("--skip-attribution", action="store_true",
                   help="Skip AIS attribution (useful without GFW_TOKEN)")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the plan and exit without running anything")

    # Outputs
    p.add_argument("--out-mask", type=Path,
                   default=ROOT / "data" / "processed" / "slick_mask.tif")
    p.add_argument("--out-prob", type=Path,
                   default=ROOT / "data" / "processed" / "slick_prob.tif")
    p.add_argument("--out-geojson", type=Path,
                   default=ROOT / "data" / "processed" / "slick_detections.geojson")
    p.add_argument("--out-frontend-js", type=Path,
                   default=ROOT / "frontend" / "src" / "data" / "pipelineData.js")
    p.add_argument("--out-frontend-json", type=Path,
                   default=ROOT / "data" / "processed" / "frontend_detections.json")
    return p.parse_args()


# ────────────────────────────────────────────────────────────────────────────
# Stage 1 — Scene Inference
# ────────────────────────────────────────────────────────────────────────────

def run_inference(args):
    """Run sliding-window U-Net inference over the full SAR scene."""
    print("\n" + "=" * 60)
    print("STAGE 1 - Scene Inference")
    print("=" * 60)

    import numpy as np
    import torch
    import torch.nn.functional as F
    import rasterio

    from utils.common import load_model
    from segmentation.infer_scene import (
        compute_tile_grid, percentile_normalize, make_hann_window, infer_tile_batch,
    )

    if not args.scene.exists():
        sys.exit(f"[error] scene not found: {args.scene}")
    if not args.model.exists():
        sys.exit(f"[error] model not found: {args.model}")

    # Read scene metadata
    with rasterio.open(args.scene) as src:
        H, W = src.height, src.width
        profile = src.profile.copy()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = device.type == "cuda"
    print(f"  device={device}  amp={use_amp}")
    model = load_model(args.model, device)

    tiles = compute_tile_grid(H, W, args.read_tile, args.stride)
    n_tiles = len(tiles)
    print(f"  scene: {H}x{W}  tiles: {n_tiles}  batch: {args.batch}")

    # Allocate accumulators
    acc = np.zeros((H, W), dtype=np.float32)
    wgt = np.zeros((H, W), dtype=np.float32)
    hann = make_hann_window(args.read_tile)

    t0 = time.time()
    with rasterio.open(args.scene) as src:
        for batch_start in range(0, n_tiles, args.batch):
            batch_end = min(batch_start + args.batch, n_tiles)
            batch_coords = tiles[batch_start:batch_end]

            raw_tiles = []
            for y, x in batch_coords:
                valid_h = min(args.read_tile, H - y)
                valid_w = min(args.read_tile, W - x)
                if valid_h < args.read_tile or valid_w < args.read_tile:
                    win = src.read(1, window=rasterio.windows.Window(x, y, valid_w, valid_h))
                    padded = np.zeros((args.read_tile, args.read_tile), dtype=win.dtype)
                    padded[:valid_h, :valid_w] = win
                    raw_tiles.append(padded)
                else:
                    win = src.read(1, window=rasterio.windows.Window(x, y, args.read_tile, args.read_tile))
                    raw_tiles.append(win)

            normalized = np.stack([percentile_normalize(t) for t in raw_tiles], axis=0)
            tensor = torch.from_numpy(normalized).unsqueeze(1).float()
            tensor = F.interpolate(tensor, size=(args.tile, args.tile),
                                   mode="bilinear", align_corners=False)

            probs_256 = infer_tile_batch(model, tensor, device, use_amp)

            probs_640 = F.interpolate(
                torch.from_numpy(probs_256).unsqueeze(1).float(),
                size=(args.read_tile, args.read_tile),
                mode="bilinear", align_corners=False
            ).squeeze(1).numpy()

            for (y, x), prob in zip(batch_coords, probs_640):
                valid_h = min(args.read_tile, H - y)
                valid_w = min(args.read_tile, W - x)
                w = hann[:valid_h, :valid_w]
                p = prob[:valid_h, :valid_w]
                acc[y:y + valid_h, x:x + valid_w] += p * w
                wgt[y:y + valid_h, x:x + valid_w] += w

            done = batch_end
            pct = 100 * done / n_tiles
            elapsed = time.time() - t0
            rate = done / max(elapsed, 1e-6)
            eta = (n_tiles - done) / max(rate, 1e-6)
            print(f"  [{done:>4}/{n_tiles}] {pct:5.1f}%  "
                  f"elapsed={elapsed:5.1f}s  rate={rate:5.1f} t/s  eta={eta:5.1f}s",
                  flush=True)

    # Finalize
    safe_wgt = np.where(wgt > 0, wgt, 1.0)
    prob_map = (acc / safe_wgt).astype(np.float32)
    prob_map = np.where(wgt > 0, prob_map, np.nan)

    mask = (prob_map > args.threshold).astype(np.uint8)
    mask = np.where(wgt > 0, mask, 0)

    n_oil = int((mask == 1).sum())
    n_obs = int((wgt > 0).sum())
    print(f"  oil pixels: {n_oil:,} / {mask.size:,} "
          f"({100 * n_oil / max(n_obs, 1):.4f}% of observed)")

    # Write mask
    args.out_mask.parent.mkdir(parents=True, exist_ok=True)
    out_profile = profile.copy()
    out_profile.update(dtype="uint8", count=1, nodata=0, compress="lzw")
    with rasterio.open(args.out_mask, "w", **out_profile) as dst:
        dst.write(mask, 1)
    print(f"  -> {args.out_mask}")

    # Write probability raster (always, for confidence scoring)
    prob_profile = profile.copy()
    prob_profile.update(dtype="float32", count=1, nodata=np.nan, compress="lzw")
    with rasterio.open(args.out_prob, "w", **prob_profile) as dst:
        dst.write(prob_map, 1)
    print(f"  -> {args.out_prob}")


# ────────────────────────────────────────────────────────────────────────────
# Stage 2 — Detection Extraction
# ────────────────────────────────────────────────────────────────────────────

def run_extraction(args) -> list[dict]:
    """Convert mask + prob rasters into GeoJSON detection features."""
    print("\n" + "=" * 60)
    print("STAGE 2 - Detection Extraction")
    print("=" * 60)

    import numpy as np
    import rasterio
    from rasterio.features import shapes
    from shapely.geometry import shape, mapping

    from segmentation.extract_detections import elongation_from_geometry

    if not args.out_mask.exists():
        sys.exit(f"[error] mask not found: {args.out_mask}")

    with rasterio.open(args.out_mask) as src:
        mask = src.read(1)
        transform = src.transform
        crs = src.crs

    prob = None
    if args.out_prob.exists():
        with rasterio.open(args.out_prob) as src:
            prob = src.read(1)
    else:
        print("  [warn] probability raster not found -- confidence will be null")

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
    args.out_geojson.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_geojson, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(f"  {len(features)} detection(s) -> {args.out_geojson}")
    return features


# ────────────────────────────────────────────────────────────────────────────
# Stage 3 — AIS Attribution
# ────────────────────────────────────────────────────────────────────────────

def run_attribution(detections: list[dict], detected_at: str) -> list[dict]:
    """For each detection, query GFW for vessel candidates.

    Fails gracefully -- if GFW_TOKEN is missing or the API errors, the
    detection is flagged as likely_dark_vessel instead of crashing.
    """
    print("\n" + "=" * 60)
    print("STAGE 3 - AIS Attribution")
    print("=" * 60)

    token = os.environ.get("GFW_TOKEN")
    if not token:
        print("  [warn] GFW_TOKEN not set -- all detections marked as likely_dark_vessel")
        return detections

    from attribution.gfw_client import attribute_detection

    attributed = []
    for i, det in enumerate(detections):
        det_id = det.get("detection_id", f"slick_{i+1:04d}")
        print(f"  [{i+1}/{len(detections)}] {det_id} ... ", end="", flush=True)
        try:
            result = attribute_detection(det)
            det["candidates"] = result.get("candidates", [])
            det["dark_vessel_flag"] = result.get("dark_vessel_flag", len(det["candidates"]) == 0)
            n_cand = len(det["candidates"])
            print(f"{n_cand} candidate(s)" if n_cand else "dark vessel")
        except Exception as exc:
            print(f"FAILED ({exc})")
            det["candidates"] = []
            det["dark_vessel_flag"] = True
        attributed.append(det)

    return attributed


# ────────────────────────────────────────────────────────────────────────────
# Stage 4 — Frontend Export
# ────────────────────────────────────────────────────────────────────────────

def run_export(detections: list[dict], detected_at: str, args):
    """Write dashboard-ready JS and JSON for the frontend."""
    print("\n" + "=" * 60)
    print("STAGE 4 - Frontend Export")
    print("=" * 60)

    from product.export_frontend_data import ring_to_leaflet_coords, confidence_class, bbox_polygon

    dashboard_detections = []
    for idx, det in enumerate(detections, 1):
        props = det.get("properties", det)  # handle both GeoJSON features and flat dicts
        geom = det.get("slick_geometry") or (
            bbox_polygon(props) if props.get("bbox") else det.get("geometry", {})
        )
        coords = ring_to_leaflet_coords(geom)
        if len(coords) < 3:
            continue

        detection_id = props.get("id") or det.get("detection_id") or f"slick_{idx:04d}"
        candidates = det.get("candidates", [])
        dark_flag = det.get("dark_vessel_flag", len(candidates) == 0)

        dashboard_detections.append({
            "detection_id": detection_id,
            "slick_geometry": geom,
            "detected_at": detected_at,
            "confidence_class": confidence_class(props),
            "jurisdiction": det.get("jurisdiction", "Unknown"),
            "dark_vessel_flag": dark_flag,
            "inspection_packet_id": f"packet_{detection_id}",
            "area_pixels": props.get("area_pixels"),
            "elongation": props.get("elongation"),
            "model_confidence": props.get("confidence"),
            "slickCoordinates": coords,
            "candidates": candidates,
        })

    # Write JS module
    js_payload = (
        "// Auto-generated by src/pipeline.py\n"
        f"export const pipelineDetections = {json.dumps(dashboard_detections, indent=2)}\n"
    )
    args.out_frontend_js.parent.mkdir(parents=True, exist_ok=True)
    args.out_frontend_js.write_text(js_payload, encoding="utf-8")

    # Write JSON for the backend API
    args.out_frontend_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_frontend_json.write_text(
        json.dumps(dashboard_detections, indent=2), encoding="utf-8"
    )

    n_with_candidates = sum(1 for d in dashboard_detections if d["candidates"])
    n_dark = sum(1 for d in dashboard_detections if d["dark_vessel_flag"])
    print(f"  {len(dashboard_detections)} detection(s) exported")
    print(f"    with candidates: {n_with_candidates}")
    print(f"    dark vessel:     {n_dark}")
    print(f"  -> {args.out_frontend_js}")
    print(f"  -> {args.out_frontend_json}")

    return dashboard_detections


# ────────────────────────────────────────────────────────────────────────────
# Main
# ────────────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()

    # Resolve detection timestamp
    from utils.common import resolve_detected_at
    detected_at = resolve_detected_at(args.scene, args.detected_at)

    print("=" * 60)
    print("SEGFAULT — Full Pipeline")
    print("=" * 60)
    print(f"  scene:           {args.scene}")
    print(f"  model:           {args.model}")
    print(f"  detected_at:     {detected_at}")
    print(f"  skip_inference:  {args.skip_inference}")
    print(f"  skip_attribution:{args.skip_attribution}")
    print(f"  dry_run:         {args.dry_run}")

    if args.dry_run:
        print("\n[dry-run] exiting without running any stages")
        return

    t_start = time.time()

    # Stage 1 — Inference
    if not args.skip_inference:
        run_inference(args)
    else:
        print("\n[skip] Stage 1 — using existing mask/prob rasters")

    # Stage 2 — Extraction
    geojson_features = run_extraction(args)

    # Build flat detection dicts for attribution + export
    from product.export_frontend_data import bbox_polygon
    detections = []
    for feat in geojson_features:
        props = feat["properties"]
        geom = bbox_polygon(props) if props.get("bbox") else feat.get("geometry", {})
        detections.append({
            **props,
            "detection_id": props.get("id", f"slick_{len(detections)+1:04d}"),
            "slick_geometry": geom,
            "detected_at": detected_at,
            "candidates": [],
            "dark_vessel_flag": True,
        })

    # Stage 3 — Attribution
    if not args.skip_attribution:
        detections = run_attribution(detections, detected_at)
    else:
        print("\n[skip] Stage 3 — attribution skipped")

    # Stage 4 — Export
    dashboard = run_export(detections, detected_at, args)

    elapsed = time.time() - t_start
    print("\n" + "=" * 60)
    print(f"PIPELINE COMPLETE  ({elapsed:.1f}s)")
    print(f"  detections: {len(dashboard)}")
    print(f"  with vessel candidates: {sum(1 for d in dashboard if d['candidates'])}")
    print("=" * 60)


if __name__ == "__main__":
    main()
