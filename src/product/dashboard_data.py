import json
from pathlib import Path


def load_dashboard_detections(root: Path):
    path = root / "data" / "processed" / "frontend_detections.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []
