# src/segmentation/train.py
"""
Trains a binary oil-slick segmentation U-Net on DARTIS_2019.

Consolidated fixes (history, for reference):
  - Uses ALL subsets (ow, oc, nc, nw) as training data — nc/nw/oc-without-objects
    are the negative examples the model needs to learn what ISN'T oil.
  - Uses the real PANGAEA column names (confirmed via inspect_dartis.py).
  - No pos_weight passed to BCEWithLogitsLoss — Dice term already handles the
    class imbalance; pos_weight was tested and made training less stable.
  - Per-image Dice (batch_dice), not naive batch-mean Dice — an empty GT with
    an empty prediction correctly counts as a perfect match instead of 0/0->nan.
  - --attention flag toggles SCSE attention gates (spatial + channel
    squeeze-and-excitation) for a clean, single-variable A/B comparison
    against the plain U-Net baseline. Saves to a SEPARATE checkpoint file
    so the proven baseline (unet_resnet34_oil_best.pth) is never overwritten
    — validate_patches.py / extract_features.py / infer_scene.py all depend
    on that exact file staying intact.

Usage:
    python src/segmentation/train.py                # plain U-Net (baseline)
    python src/segmentation/train.py --attention     # attention U-Net (scse)
    python src/segmentation/train.py --epochs 15      # override epoch count
"""
import argparse
import pandas as pd
import torch
import torch.nn as nn
from pathlib import Path
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader
import segmentation_models_pytorch as smp
from dataset import DartisDataset, get_transforms

BASE = Path("data/raw/dartis_2019")
ROOT = BASE / "DARTIS_2019_allfiles"
TAB = BASE / "DARTIS_2019.tab"

SUBSET_COL = "Image set (subset; oc : oil/coast; ow : ...)"
FNAME_COL = "IMAGE (jpg_file)"

CKPT_DIR = Path("models/segmentation/checkpoints")
CKPT_DIR.mkdir(parents=True, exist_ok=True)


def parse_args():
    p = argparse.ArgumentParser(description="Train the oil-slick segmentation U-Net.")
    p.add_argument("--attention", action="store_true",
                    help="Use SCSE decoder attention gates (Attention U-Net variant). "
                         "Saves to a separate checkpoint so the plain-U-Net baseline "
                         "is never overwritten.")
    p.add_argument("--epochs", type=int, default=25)
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--img-size", type=int, default=256)
    return p.parse_args()


def load_tab(tab_path: Path) -> pd.DataFrame:
    with open(tab_path, encoding="utf-8") as f:
        lines = f.readlines()
    end_idx = next((i for i, l in enumerate(lines) if l.strip() == "*/"), None)
    if end_idx is None:
        return pd.read_csv(tab_path, sep="\t")
    return pd.read_csv(tab_path, sep="\t", skiprows=end_idx + 1)


def batch_dice(pred: torch.Tensor, target: torch.Tensor, eps: float = 1e-7) -> torch.Tensor:
    """Mean per-image Dice; empty GT and empty prediction together count as correct (Dice=1)."""
    pred = pred.flatten(1)
    target = target.flatten(1)
    intersection = (pred * target).sum(dim=1)
    pred_sum = pred.sum(dim=1)
    target_sum = target.sum(dim=1)
    denom = pred_sum + target_sum
    dice = (2 * intersection + eps) / (denom + eps)
    return torch.where(denom == 0, torch.ones_like(dice), dice).mean()


def main():
    args = parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")
    print(f"Architecture: {'Attention U-Net (SCSE)' if args.attention else 'Plain U-Net (baseline)'}")

    df = load_tab(TAB)
    print(f"Total rows: {len(df)}")
    print(df[SUBSET_COL].value_counts())

    train_df, val_df = train_test_split(
        df, test_size=0.2, stratify=df[SUBSET_COL], random_state=42
    )
    print(f"Train: {len(train_df)}  Val: {len(val_df)}")

    train_tf, val_tf = get_transforms(img_size=args.img_size)
    train_ds = DartisDataset(train_df, ROOT, transform=train_tf)
    val_ds = DartisDataset(val_df, ROOT, transform=val_tf)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True,
                               num_workers=4, pin_memory=(device.type == "cuda"), drop_last=True)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False,
                             num_workers=4, pin_memory=(device.type == "cuda"))

    model = smp.Unet(
        encoder_name="resnet34",
        encoder_weights="imagenet",
        in_channels=1,
        classes=1,
        decoder_attention_type="scse" if args.attention else None,
    ).to(device)

    criterion = nn.BCEWithLogitsLoss()  # no pos_weight — Dice term handles imbalance
    dice_loss = smp.losses.DiceLoss(mode="binary")
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-5)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)

    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
    best_dice = 0.0

    ckpt_name = "unet_resnet34_oil_attention.pth" if args.attention else "unet_resnet34_oil_best.pth"
    ckpt_path = CKPT_DIR / ckpt_name
    print(f"Saving best checkpoint to: {ckpt_path}")

    for epoch in range(1, args.epochs + 1):
        model.train()
        train_loss = 0.0
        for imgs, masks in train_loader:
            imgs = imgs.to(device, non_blocking=True)
            target = (masks == 1).float().unsqueeze(1).to(device, non_blocking=True)

            optimizer.zero_grad()
            with torch.amp.autocast(device_type=device.type, enabled=use_amp):
                logits = model(imgs)
                loss = criterion(logits, target) + dice_loss(logits, target)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            train_loss += loss.item()

        scheduler.step()

        model.eval()
        val_dice = 0.0
        n_batches = 0
        with torch.no_grad():
            for imgs, masks in val_loader:
                imgs = imgs.to(device)
                target = (masks == 1).float().unsqueeze(1).to(device)
                with torch.amp.autocast(device_type=device.type, enabled=use_amp):
                    logits = model(imgs)
                pred = (torch.sigmoid(logits) > 0.5).float()
                val_dice += batch_dice(pred, target).item()
                n_batches += 1
        val_dice /= max(n_batches, 1)
        print(f"Epoch {epoch:02d}  train_loss={train_loss/len(train_loader):.4f}  val_dice={val_dice:.4f}")

        if val_dice > best_dice:
            best_dice = val_dice
            torch.save({
                "epoch": epoch,
                "model_state": model.state_dict(),
                "val_dice": val_dice,
                "attention": args.attention,
            }, ckpt_path)
            print(f"  -> saved (best Dice {best_dice:.4f})")

    print(f"\nDone. Best val_dice: {best_dice:.4f}  ->  {ckpt_path}")


if __name__ == "__main__":
    main()