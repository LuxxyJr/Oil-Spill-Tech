"""
Validate the trained U-Net on DARTIS val patches. For each patch:
  - Run model inference (single forward, no tiling)
  - Compute per-patch Dice, IoU, precision, recall
  - Save a side-by-side PNG: SAR | ground-truth mask | predicted mask

Use this BEFORE running full-scene inference to confirm the model
actually learned the oil-slick pattern. """
import sys
from pathlib import Path
import numpy as np
import torch
import matplotlib.pyplot as plt
import pandas as pd
import segmentation_models_pytorch as smp
from torch.utils.data import DataLoader
from sklearn.model_selection import train_test_split

from dataset import DartisDataset, get_transforms

BASE = Path("data/raw/dartis_2019")
ROOT = BASE / "DARTIS_2019_allfiles"   # where images actually live
TAB = BASE / "DARTIS_2019.tab"
CKPT = Path("models/segmentation/checkpoints/unet_resnet34_oil_best.pth")
OUT_DIR = Path("data/processed/validation")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FNAME_COL = "IMAGE (jpg_file)"
SUBSET_COL = "Image set (subset; oc : oil/coast; ow : ...)"


def load_tab(tab_path: Path) -> pd.DataFrame:
    """Skip PANGAEA metadata block (lines up to and including '*/')."""
    with open(tab_path, encoding="utf-8") as f:
        lines = f.readlines()
    end_idx = next((i for i, l in enumerate(lines) if l.strip() == "*/"), None)
    if end_idx is None:
        return pd.read_csv(tab_path, sep="\t")
    return pd.read_csv(tab_path, sep="\t", skiprows=end_idx + 1)


def load_model(ckpt_path: Path, device: torch.device):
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


def compute_metrics(pred_bin: np.ndarray, gt: np.ndarray, eps: float = 1e-7) -> dict:
    """Per-patch binary segmentation metrics."""
    tp = int(((pred_bin == 1) & (gt == 1)).sum())
    fp = int(((pred_bin == 1) & (gt == 0)).sum())
    fn = int(((pred_bin == 0) & (gt == 1)).sum())
    tn = int(((pred_bin == 0) & (gt == 0)).sum())
    no_foreground = tp + fp + fn == 0
    precision = 1.0 if tp + fp == 0 else tp / (tp + fp + eps)
    recall = 1.0 if tp + fn == 0 else tp / (tp + fn + eps)
    dice = 1.0 if no_foreground else 2 * tp / (2 * tp + fp + fn + eps)
    iou = 1.0 if no_foreground else tp / (tp + fp + fn + eps)
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision, "recall": recall,
        "dice": dice, "iou": iou,
    }


def make_visualization(sar: np.ndarray, gt: np.ndarray, pred_prob: np.ndarray,
                       threshold: float, out_path: Path, title: str = ""):
    """Save a 3-panel PNG: SAR, GT mask, predicted probability."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    axes[0].imshow(sar, cmap="gray")
    axes[0].set_title("SAR (input)")
    axes[0].axis("off")

    axes[1].imshow(gt, cmap="gray", vmin=0, vmax=1)
    axes[1].set_title("Ground truth")
    axes[1].axis("off")

    axes[2].imshow(pred_prob, cmap="hot", vmin=0, vmax=1)
    axes[2].set_title(f"Predicted prob (>{threshold})")
    axes[2].axis("off")

    if title:
        fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(out_path, dpi=100, bbox_inches="tight")
    plt.close(fig)


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[1/4] device: {device}")

    # --- Load data ----------------------------------------------------------
    df = load_tab(TAB)
    print(f"  total rows: {len(df)}")

    # Same split as training (stratified 80/20 with random_state=42)
    _, val_df = train_test_split(
        df, test_size=0.2, stratify=df[SUBSET_COL], random_state=42
    )
    val_df = val_df.reset_index(drop=True)
    print(f"[2/4] val rows: {len(val_df)}")
    print(f"  subset distribution:\n{val_df[SUBSET_COL].value_counts().to_string()}")

    # Build dataset & loader WITH validation transform (resize, normalize, tensorize)
    _, val_tf = get_transforms(img_size=256)
    val_ds = DartisDataset(val_df, ROOT, transform=val_tf)
    val_loader = DataLoader(val_ds, batch_size=8, shuffle=False, num_workers=2)

    # --- Load model ---------------------------------------------------------
    model = load_model(CKPT, device)
    print(f"[3/4] model loaded: {CKPT.name}")

    # --- Inference + metrics ------------------------------------------------
    threshold = 0.5
    all_metrics = []
    n_patches = 0
    n_with_oil_gt = 0
    print(f"[4/4] running inference (threshold={threshold})...")

    with torch.no_grad():
        for batch_idx, (imgs, masks) in enumerate(val_loader):
            imgs = imgs.to(device, non_blocking=True)
            logits = model(imgs)
            probs = torch.sigmoid(logits).squeeze(1).float().cpu().numpy()  # [B, H, W]

            for i in range(probs.shape[0]):
                idx = batch_idx * val_loader.batch_size + i
                if idx >= len(val_df):
                    break

                sar = imgs[i, 0].cpu().numpy()  # [H, W] after transform (256x256)
                gt = masks[i].cpu().numpy().astype(np.uint8)  # [H, W] after transform
                pred_prob = probs[i]
                pred_bin = (pred_prob > threshold).astype(np.uint8)

                m = compute_metrics(pred_bin, gt)
                m["idx"] = idx
                m["filename"] = val_df.iloc[idx][FNAME_COL]
                m["subset"] = val_df.iloc[idx][SUBSET_COL]
                m["has_oil_gt"] = int(gt.sum() > 0)
                all_metrics.append(m)

                n_patches += 1
                if gt.sum() > 0:
                    n_with_oil_gt += 1

                # Save visualization for first 12 patches and any patch with
                # dice > 0.5 (good predictions) or dice < 0.1 on patches
                # that actually have oil (to see failure modes)
                save_viz = False
                if n_patches <= 12:
                    save_viz = True
                elif gt.sum() > 0 and (m["dice"] > 0.5 or m["dice"] < 0.1):
                    save_viz = True

                if save_viz:
                    viz_path = OUT_DIR / f"patch_{idx:04d}_dice{m['dice']:.2f}.png"
                    title = f"{val_df.iloc[idx][FNAME_COL]} | dice={m['dice']:.2f} iou={m['iou']:.2f}"
                    make_visualization(sar, gt, pred_prob, threshold, viz_path, title)

    # --- Report -------------------------------------------------------------
    metrics_df = pd.DataFrame(all_metrics)
    print(f"\n{'='*60}")
    print(f"Validation report ({n_patches} patches)")
    print(f"{'='*60}")
    print(f"  patches with oil in GT:    {n_with_oil_gt}")
    print(f"  patches without oil in GT: {n_patches - n_with_oil_gt}")
    print()

    for k in ["precision", "recall", "dice", "iou"]:
        vals = metrics_df[k]
        print(f"  {k:10s}  mean={vals.mean():.4f}  median={vals.median():.4f}  std={vals.std():.4f}")

    print(f"\n  Per-subset mean Dice:")
    print(metrics_df.groupby("subset")["dice"].agg(["count", "mean", "median"]).to_string())

    print(f"\n  Mean Dice on patches WITH oil in GT:")
    has_oil = metrics_df[metrics_df["has_oil_gt"] == 1]
    if len(has_oil) > 0:
        print(f"    count={len(has_oil)}  mean={has_oil['dice'].mean():.4f}  median={has_oil['dice'].median():.4f}")
        fn_count = ((has_oil["tp"] + has_oil["fn"] > 0) & (has_oil["tp"] == 0)).sum()
        print(f"    completely-missed oil patches: {fn_count}/{len(has_oil)} ({100*fn_count/len(has_oil):.1f}%)")
    else:
        print("    [warn] no patches with oil in val split — something is wrong")

    print(f"\n  Patches WITHOUT oil in GT (false-positive rate):")
    no_oil = metrics_df[metrics_df["has_oil_gt"] == 0]
    if len(no_oil) > 0:
        fp_count = (no_oil["fp"] > 0).sum()
        print(f"    count={len(no_oil)}  patches with any FP pixels: {fp_count}/{len(no_oil)} ({100*fp_count/len(no_oil):.1f}%)")

    # Save metrics CSV
    keep_cols = ["idx", "filename", "subset", "has_oil_gt",
                 "tp", "fp", "fn", "tn", "precision", "recall", "dice", "iou"]
    metrics_csv = OUT_DIR / "validation_metrics.csv"
    metrics_df[[c for c in keep_cols if c in metrics_df.columns]].to_csv(metrics_csv, index=False)
    print(f"\n  metrics saved: {metrics_csv}")
    n_viz = len(list(OUT_DIR.glob("patch_*.png")))
    print(f"  visualizations: {OUT_DIR}/patch_*.png ({n_viz} files)")

    # Verdict
    if len(has_oil) > 0:
        mean_dice_oil = has_oil["dice"].mean()
        print(f"\n{'='*60}")
        if mean_dice_oil > 0.5:
            print(f"VERDICT: Model is working (mean Dice on oil patches = {mean_dice_oil:.3f})")
            print("  -> Safe to proceed with full-scene inference")
        elif mean_dice_oil > 0.2:
            print(f"VERDICT: Model is partially working (mean Dice = {mean_dice_oil:.3f})")
            print("  -> Open the saved PNGs to see if predictions are close to GT")
            print("  -> If predictions are spatially correct but underthresholded,")
            print("     try full-scene inference with --threshold 0.3")
            print("  -> If predictions are spatially wrong, retrain or check the model")
        else:
            print(f"VERDICT: Model is NOT working (mean Dice = {mean_dice_oil:.3f})")
            print("  -> Do NOT proceed to full-scene inference")
            print("  -> Check: is the checkpoint from a real trained epoch?")
            print("  -> Check: does the dataset class produce correct masks?")
            print("  -> Check: is there a bug in the loss/metric computation?")
        print(f"{'='*60}")


if __name__ == "__main__":
    main()
