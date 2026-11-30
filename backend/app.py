from pathlib import Path
import json
import sys

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ingestion.sentinel_hub_client import search_sentinel1
from attribution.gfw_client import attribute_detection
from product.dashboard_data import load_dashboard_detections

load_dotenv(ROOT / ".env")

app = FastAPI(title="SegFault Oil Spill Intelligence API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Path to the persisted detection data
_DETECTIONS_JSON = ROOT / "data" / "processed" / "frontend_detections.json"


def _save_detections(detections: list[dict]):
    """Persist detection list to disk so GET /api/detections reflects updates."""
    _DETECTIONS_JSON.parent.mkdir(parents=True, exist_ok=True)
    _DETECTIONS_JSON.write_text(json.dumps(detections, indent=2), encoding="utf-8")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/detections")
def detections():
    return {"detections": load_dashboard_detections(ROOT)}


@app.get("/api/sentinel/search")
def sentinel_search(
    west: float = Query(...),
    south: float = Query(...),
    east: float = Query(...),
    north: float = Query(...),
    start: str = Query(..., description="ISO date/time"),
    end: str = Query(..., description="ISO date/time"),
    limit: int = Query(10, ge=1, le=50),
):
    try:
        return {"products": search_sentinel1([west, south, east, north], start, end, limit)}
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# NOTE: /attribute/all MUST be declared before /{detection_id}/attribute
# to prevent FastAPI from matching the literal string "attribute" as a detection_id.
@app.post("/api/detections/attribute/all")
def run_attribution_all():
    """Attribute ALL detections that have no candidates yet."""
    all_detections = load_dashboard_detections(ROOT)
    results = []
    updated = False
    for detection in all_detections:
        if detection.get("candidates"):
            continue  # Already attributed
        try:
            result = attribute_detection(detection)
            detection["candidates"] = result.get("candidates", [])
            detection["dark_vessel_flag"] = result.get("dark_vessel_flag", len(detection["candidates"]) == 0)
            results.append({"detection_id": detection["detection_id"], "status": "ok", "candidates": len(detection["candidates"])})
            updated = True
        except Exception as exc:
            results.append({"detection_id": detection["detection_id"], "status": "error", "detail": str(exc)})

    if updated:
        _save_detections(all_detections)

    return {"results": results}


@app.post("/api/detections/{detection_id}/attribute")
def run_attribution(detection_id: str):
    all_detections = load_dashboard_detections(ROOT)
    detection = next((d for d in all_detections if d["detection_id"] == detection_id), None)
    if detection is None:
        raise HTTPException(status_code=404, detail="Detection not found")
    try:
        result = attribute_detection(detection)

        # ── Persist attribution results back into the detection ──
        detection["candidates"] = result.get("candidates", [])
        detection["dark_vessel_flag"] = result.get("dark_vessel_flag", len(detection["candidates"]) == 0)

        # Update the detection in the full list and save to disk
        updated = [
            detection if d["detection_id"] == detection_id else d
            for d in all_detections
        ]
        _save_detections(updated)

        return result
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/detections/{detection_id}/inspection-packet")
def inspection_packet(detection_id: str):
    detections = load_dashboard_detections(ROOT)
    detection = next((d for d in detections if d["detection_id"] == detection_id), None)
    if detection is None:
        raise HTTPException(status_code=404, detail="Detection not found")
    top = detection.get("candidates", [None])[0] if detection.get("candidates") else None
    # Ensure portStateControlNotified is always present for the frontend SlickIncident type
    detection.setdefault("portStateControlNotified", False)
    return {
        "packet_id": detection["inspection_packet_id"],
        "detection": detection,
        "top_candidate": top,
        "disclaimer": "Investigative lead only; not a determination of responsibility.",
    }
