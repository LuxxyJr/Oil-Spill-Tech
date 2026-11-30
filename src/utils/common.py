"""
Shared utility functions used across the SegFault pipeline.

Eliminates copy-pasted helpers (load_tab, load_model, timestamp parsing)
that were duplicated across 4+ files.
"""
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------------------
# PANGAEA tab-file reader
# ---------------------------------------------------------------------------

def load_tab(tab_path: Path) -> pd.DataFrame:
    """Read a PANGAEA .tab file, skipping the metadata block (lines up to '*/')."""
    with open(tab_path, encoding="utf-8") as f:
        lines = f.readlines()
    end_idx = next((i for i, l in enumerate(lines) if l.strip() == "*/"), None)
    if end_idx is None:
        return pd.read_csv(tab_path, sep="\t")
    return pd.read_csv(tab_path, sep="\t", skiprows=end_idx + 1)


# ---------------------------------------------------------------------------
# Model checkpoint loader
# ---------------------------------------------------------------------------

def load_model(ckpt_path: Path, device):
    """Load a trained SMP U-Net checkpoint.

    Handles both raw state_dict saves and dict-wrapped saves (with
    'model_state' key).  Returns the model in eval mode on *device*.
    """
    import torch
    import segmentation_models_pytorch as smp

    if not ckpt_path.exists():
        sys.exit(f"[error] checkpoint not found: {ckpt_path}")

    model = smp.Unet(
        encoder_name="resnet34",
        encoder_weights=None,
        in_channels=1,
        classes=1,
    )
    state = torch.load(ckpt_path, map_location=device)
    if isinstance(state, dict) and "model_state" in state:
        state = state["model_state"]
    model.load_state_dict(state)
    model.eval()
    return model.to(device)


# ---------------------------------------------------------------------------
# Scene timestamp extraction
# ---------------------------------------------------------------------------

_S1_TS_RE = re.compile(r"(\d{8}T\d{6})")


def parse_scene_datetime(scene_name: str) -> str | None:
    """Extract the acquisition timestamp from a Sentinel-1 filename.

    Sentinel-1 filenames embed timestamps as *YYYYMMDDTHHMMSS* segments.
    Example:
        S1B_IW_GRDH_1SDV_20190522T155643_..._4C33.SAFE
        → "2019-05-22T15:56:43Z"
    """
    m = _S1_TS_RE.search(scene_name)
    if m is None:
        return None
    try:
        dt = datetime.strptime(m.group(1), "%Y%m%dT%H%M%S")
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def resolve_detected_at(scene_path: Path, user_override: str | None = None) -> str:
    """Return an ISO timestamp for the detection.

    Priority:
      1. Explicit user override (--detected-at CLI flag)
      2. Parsed from the scene filename / parent directory name
      3. Current UTC time as a last resort
    """
    if user_override:
        return user_override

    # Try the scene filename itself, then walk up parent dirs
    for name in [scene_path.stem, scene_path.name] + [p.name for p in scene_path.parents]:
        ts = parse_scene_datetime(name)
        if ts:
            return ts

    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
