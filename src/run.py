"""
SegFault — Quick pipeline entry point.

For the full pipeline, run:
    python src/pipeline.py --scene data/processed/preprocessed_slick.tif

For a dry-run to see the plan without GPU work:
    python src/pipeline.py --dry-run

For skipping inference and reusing existing mask/prob rasters:
    python src/pipeline.py --skip-inference

This file is a convenience wrapper that forwards to the pipeline.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

if __name__ == "__main__":
    # Forward all arguments to the real pipeline
    cmd = [sys.executable, str(ROOT / "pipeline.py")] + sys.argv[1:]
    print(f"[run.py] Forwarding to pipeline: {' '.join(cmd)}")
    sys.exit(subprocess.call(cmd))