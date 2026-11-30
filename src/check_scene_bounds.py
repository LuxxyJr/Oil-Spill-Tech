"""
Sanity-check the preprocessed GeoTIFF: confirm the demo-case slick bbox
is actually inside this scene, then crop and save a PNG so you can look
at it directly without hunting around in SNAP.

pip install rasterio matplotlib numpy
"""

import rasterio
from rasterio.windows import from_bounds
import numpy as np
import matplotlib.pyplot as plt

TIF_PATH = r"D:\Hackathon\SIH 2026 (SegFault)\data\processed\preprocessed_slick.tif"

# Demo case bbox (tow-0001.jpg, DARTIS_2019)
TARGET_BBOX = {
    "west": 32.9865,
    "south": 33.2100,
    "east": 33.1445,
    "north": 33.3063,
}

with rasterio.open(TIF_PATH) as src:
    print("Scene CRS:", src.crs)
    print("Scene bounds:", src.bounds)
    print("Scene size (pixels):", src.width, "x", src.height)

    b = src.bounds
    target_inside = (
        TARGET_BBOX["west"] >= b.left and TARGET_BBOX["east"] <= b.right and
        TARGET_BBOX["south"] >= b.bottom and TARGET_BBOX["north"] <= b.top
    )
    print("\nTarget bbox inside scene?", target_inside)

    if not target_inside:
        print("WARNING: target bbox is NOT fully inside this scene's extent.")
        print("This scene may not be the same footprint as tow-0001.jpg.")
    else:
        window = from_bounds(
            TARGET_BBOX["west"], TARGET_BBOX["south"],
            TARGET_BBOX["east"], TARGET_BBOX["north"],
            transform=src.transform,
        )
        data = src.read(1, window=window)
        # Clip extreme outliers for visibility, then log-scale for display
        data = np.clip(data, np.percentile(data, 1), np.percentile(data, 99))
        data_db = 10 * np.log10(data + 1e-10)

        plt.figure(figsize=(8, 8))
        plt.imshow(data_db, cmap="gray")
        plt.title("Cropped to demo-case bbox (Sigma0_VV, dB)")
        plt.colorbar(label="dB")
        out_path = "demo_case_crop.png"
        plt.savefig(out_path, dpi=150, bbox_inches="tight")
        print(f"\nSaved crop preview -> {out_path}")