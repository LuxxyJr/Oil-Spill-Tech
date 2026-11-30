"""
Run trained U-Net over a full SAR scene with sliding-window inference.

The key fix: read a window the size of the model's training patches (640×640)
from disk, resize down to the model's input size (256×256), run inference,
then resize the prediction back to the read-window size before accumulating.
Without this step, the model sees features at 2.5× the resolution it was
trained on, and produces near-empty masks.

Hann-window overlap blending is used to avoid tile-boundary artifacts. """
import sys
import time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
import rasterio
import segmentation_models_pytorch as smp

# --- DEFAULTS ---------------------------------------------------------------
DEFAULT_SCENE = Path("data/processed/preprocessed_slick.tif")
DEFAULT_MODEL = Path("models/segmentation/checkpoints/unet_resnet34_oil_best.pth")
DEFAULT_OUT = Path("data/processed/slick_mask.tif")
DEFAULT_OUT_PROB = Path("data/processed/slick_prob.tif")

# Training patch size (DARTIS = 640×640 native, resized to 256 for model)
DEFAULT_READ_TILE = 640
# Model input size
DEFAULT_MODEL_TILE = 256
# Stride in read-window coordinates (must be <= READ_TILE)
DEFAULT_STRIDE = 128
DEFAULT_BATCH = 8
DEFAULT_THRESHOLD = 0.5
# -----------------------------------------------------------------------------


def parse_args():
    import argparse
    p = argparse.ArgumentParser(description="Sliding-window inference for trained U-Net.")
    p.add_argument("--scene", type=Path, default=DEFAULT_SCENE)
    p.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--out-prob", type=Path, default=DEFAULT_OUT_PROB,
                   help="Optional float32 probability raster; skipped if write_prob=False")
    p.add_argument("--read-tile", type=int, default=DEFAULT_READ_TILE,
                   help="Window size read from disk. Must equal training patch size. "
                        "Default 640 matches DARTIS 2019.")
    p.add_argument("--tile", type=int, default=DEFAULT_MODEL_TILE,
                   help="Model input size. Default 256.")
    p.add_argument("--stride", type=int, default=DEFAULT_STRIDE,
                   help="Stride in read-window coordinates.")
    p.add_argument("--batch", type=int, default=DEFAULT_BATCH)
    p.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    p.add_argument("--write-prob", action="store_true",
                   help="Also write the float32 probability raster")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the inference plan and exit without GPU work")
    return p.parse_args()


def print_plan(args, H, W, n_tiles, batch_count):
    print("=" * 60)
    print("Inference plan")
    print("=" * 60)
    print(f"  scene:        {args.scene}")
    print(f"  shape:        {H} x W={W}")
    print(f"  read window:  {args.read_tile}×{args.read_tile}  (from disk, matches training)")
    print(f"  model input:  {args.tile}×{args.tile}  (resized from read window)")
    print(f"  stride:       {args.stride}  (in read-window coordinates)")
    print(f"  tiles total:  {n_tiles}")
    print(f"  batches:      {batch_count}  (batch size {args.batch})")
    print(f"  threshold:    {args.threshold}")
    print(f"  model:        {args.model}")
    print(f"  output:       {args.out}")
    print(f"  write prob:   {args.write_prob}")
    print(f"  dry run:      {args.dry_run}")
    print("=" * 60)


def compute_tile_grid(H: int, W: int, tile: int, stride: int) -> list[tuple[int, int]]:
    """Return list of (row, col) top-left coords for sliding-window tiles."""
    if stride <= 0 or stride > tile:
        raise ValueError(f"stride must be in (0, tile]; got stride={stride}, tile={tile}")
    coords = []
    for y in range(0, H, stride):
        if y + tile > H and y > 0:
            y = max(0, H - tile)
        for x in range(0, W, stride):
            if x + tile > W and x > 0:
                x = max(0, W - tile)
            coords.append((y, x))
    # De-duplicate (the snap-to-edge logic can produce duplicates)
    seen = set()
    out = []
    for c in coords:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def percentile_normalize(arr: np.ndarray) -> np.ndarray:
    """Per-tile percentile normalization. Maps the 2nd-98th percentile range to [0, 1]."""
    valid = np.isfinite(arr)
    if not valid.any():
        return np.zeros_like(arr, dtype=np.float32)
    lo, hi = np.percentile(arr[valid], [2, 98])
    if hi <= lo:
        return np.zeros_like(arr, dtype=np.float32)
    out = (arr - lo) / (hi - lo)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def make_hann_window(size: int) -> np.ndarray:
    """2D Hann window with a small floor so scene borders still get coverage."""
    w1 = np.hanning(size).astype(np.float32)
    w2 = np.outer(w1, w1)
    return np.maximum(w2, 1e-3).astype(np.float32)


def load_model(ckpt_path: Path, device: torch.device) -> torch.nn.Module:
    """Load trained U-Net. Handles both raw state_dict and dict-wrapped saves."""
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


def infer_tile_batch(model, tensor_256, device, use_amp) -> np.ndarray:
    """Run a batch of 256×256 tiles through the model. Returns [B, 256, 256] probs."""
    tensor_256 = tensor_256.to(device, non_blocking=True)
    with torch.no_grad():
        if use_amp and device.type == "cuda":
            with torch.amp.autocast("cuda"):
                logits = model(tensor_256)
        else:
            logits = model(tensor_256)
        probs = torch.sigmoid(logits).squeeze(1).float().cpu().numpy()
    return probs


def main():
    args = parse_args()

    if not args.scene.exists():
        sys.exit(f"[error] scene not found: {args.scene}")
    if not args.dry_run and not args.model.exists():
        sys.exit(f"[error] model not found: {args.model}")

    # --- Read scene metadata ------------------------------------------------
    with rasterio.open(args.scene) as src:
        H, W = src.height, src.width
        profile = src.profile.copy()
        scene_transform = src.transform
        scene_crs = src.crs

    # Validate args
    if args.stride > args.read_tile:
        sys.exit(f"[error] --stride ({args.stride}) cannot exceed --read-tile ({args.read_tile})")
    if args.tile > args.read_tile:
        sys.exit(f"[error] --tile ({args.tile}) cannot exceed --read-tile ({args.read_tile})")

    tiles = compute_tile_grid(H, W, args.read_tile, args.stride)
    n_tiles = len(tiles)
    batch_count = (n_tiles + args.batch - 1) // args.batch

    print_plan(args, H, W, n_tiles, batch_count)

    if args.dry_run:
        print("[dry-run] exiting without GPU work")
        return

    # --- Load model ---------------------------------------------------------
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = device.type == "cuda"
    print(f"[infer] device={device}  amp={use_amp}")
    model = load_model(args.model, device)

    # --- Allocate accumulators ---------------------------------------------
    acc = np.zeros((H, W), dtype=np.float32)
    wgt = np.zeros((H, W), dtype=np.float32)
    hann = make_hann_window(args.read_tile)

    # --- Inference loop -----------------------------------------------------
    print(f"[infer] processing {n_tiles} tiles (read={args.read_tile}→model={args.tile}→write={args.read_tile})...")
    t0 = time.time()

    with rasterio.open(args.scene) as src:
        for batch_start in range(0, n_tiles, args.batch):
            batch_end = min(batch_start + args.batch, n_tiles)
            batch_coords = tiles[batch_start:batch_end]

            # Step 1: read each window at read_tile × read_tile from disk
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

            # Step 2: per-tile percentile normalization
            normalized = np.stack([percentile_normalize(t) for t in raw_tiles], axis=0)  # [B, 640, 640]

            # Step 3: resize each tile from read_tile to model_tile
            tensor = torch.from_numpy(normalized).unsqueeze(1).float()  # [B, 1, 640, 640]
            tensor = F.interpolate(tensor, size=(args.tile, args.tile),
                                    mode="bilinear", align_corners=False)  # [B, 1, 256, 256]

            # Step 4: model inference at model_tile resolution
            probs_256 = infer_tile_batch(model, tensor, device, use_amp)  # [B, 256, 256]

            # Step 5: resize predictions back to read_tile for accumulation
            probs_640 = F.interpolate(
                torch.from_numpy(probs_256).unsqueeze(1).float(),
                size=(args.read_tile, args.read_tile),
                mode="bilinear", align_corners=False
            ).squeeze(1).numpy()  # [B, 640, 640]

            # Step 6: accumulate with Hann weights over the read_tile window
            for (y, x), prob in zip(batch_coords, probs_640):
                valid_h = min(args.read_tile, H - y)
                valid_w = min(args.read_tile, W - x)
                w = hann[:valid_h, :valid_w]
                p = prob[:valid_h, :valid_w]
                acc[y:y + valid_h, x:x + valid_w] += p * w
                wgt[y:y + valid_h, x:x + valid_w] += w

            # Progress
            done = batch_end
            pct = 100 * done / n_tiles
            elapsed = time.time() - t0
            rate = done / max(elapsed, 1e-6)
            eta = (n_tiles - done) / max(rate, 1e-6)
            print(f"  [{done:>4}/{n_tiles}] {pct:5.1f}%  "
                  f"elapsed={elapsed:5.1f}s  rate={rate:5.1f} t/s  eta={eta:5.1f}s",
                  flush=True)

    # --- Finalize -----------------------------------------------------------
    print("[infer] normalizing accumulator...")
    safe_wgt = np.where(wgt > 0, wgt, 1.0)
    prob = (acc / safe_wgt).astype(np.float32)
    # Mark unobserved pixels (wgt == 0) as NaN so the mask excludes them
    prob = np.where(wgt > 0, prob, np.nan)

    # Threshold to binary mask
    mask = (prob > args.threshold).astype(np.uint8)
    # Mask out unobserved regions
    mask = np.where(wgt > 0, mask, 0)

    n_oil_px = int((mask == 1).sum())
    total_px = int(mask.size)
    n_observed_px = int((wgt > 0).sum())
    print(f"\n[done] oil pixels: {n_oil_px:,} / {total_px:,} "
          f"({100 * n_oil_px / total_px:.4f}% of full scene, "
          f"{100 * n_oil_px / max(n_observed_px, 1):.4f}% of observed region)")

    # --- Write outputs ------------------------------------------------------
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out_profile = profile.copy()
    out_profile.update(
        dtype="uint8",
        count=1,
        nodata=0,
        compress="lzw",
    )
    with rasterio.open(args.out, "w", **out_profile) as dst:
        dst.write(mask, 1)
    print(f"[done] wrote {args.out}")

    if args.write_prob:
        prob_profile = profile.copy()
        prob_profile.update(
            dtype="float32",
            count=1,
            nodata=np.nan,
            compress="lzw",
        )
        with rasterio.open(args.out_prob, "w", **prob_profile) as dst:
            dst.write(prob, 1)
        print(f"[done] wrote {args.out_prob}")


if __name__ == "__main__":
    main()
