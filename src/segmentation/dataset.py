# src/segmentation/dataset.py
"""
DARTIS_2019 dataset loader for oil-slick segmentation.

Confirmed via inspect_dartis.py:
  - Only "oil" exists as an object label (no look-alike/ship classes).
  - Subsets ow/oc have oil objects; nc/nw have NO <object> tags at all
    (they are the negative/background patches).
  - Some patches have multiple oil objects (loop and rasterize all of them).
"""
import pandas as pd
import numpy as np
import torch
from torch.utils.data import Dataset
from PIL import Image
import xml.etree.ElementTree as ET
from pathlib import Path
import albumentations as A
from albumentations.pytorch import ToTensorV2

# Confirmed by inspect_dartis.py — only "oil" exists as a label.
CLASS_MAP = {"oil": 1}


def load_xml_boxes(xml_path: Path):
    """Returns list of (class_id, [xmin, ymin, xmax, ymax]) for every object."""
    if not xml_path.exists():
        return []  # negative patch (nc/nw/some oc) — no objects, all-zero mask
    tree = ET.parse(xml_path)
    root = tree.getroot()
    boxes = []
    for obj in root.findall("object"):
        name = obj.find("name").text.strip().lower()
        cls = CLASS_MAP.get(name)
        if cls is None:
            continue  # unknown label, skip rather than silently miscounting
        bb = obj.find("bndbox")
        xmin = int(bb.find("xmin").text)
        ymin = int(bb.find("ymin").text)
        xmax = int(bb.find("xmax").text)
        ymax = int(bb.find("ymax").text)
        if xmax > xmin and ymax > ymin:
            boxes.append((cls, [xmin, ymin, xmax, ymax]))
    return boxes


def rasterize_boxes(boxes, size=(640, 640)):
    """Rasterize all boxes for a patch into a single binary mask."""
    mask = np.zeros(size, dtype=np.uint8)
    h, w = size
    for cls, (xmin, ymin, xmax, ymax) in boxes:
        x0, x1 = max(0, min(w, xmin)), max(0, min(w, xmax))
        y0, y1 = max(0, min(h, ymin)), max(0, min(h, ymax))
        mask[y0:y1, x0:x1] = np.maximum(mask[y0:y1, x0:x1], cls)
    return mask


class DartisDataset(Dataset):
    def __init__(self, df: pd.DataFrame, root: Path, transform=None):
        self.df = df.reset_index(drop=True)
        self.root = root
        self.transform = transform
        # Pre-cache boxes so we don't re-parse XML every epoch
        self._boxes_cache = {}
        for fname in self.df["IMAGE (jpg_file)"]:
            xml_path = root / fname.replace(".jpg", ".xml")
            self._boxes_cache[fname] = load_xml_boxes(xml_path)

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        row = self.df.iloc[idx]
        fname = row["IMAGE (jpg_file)"]
        img_path = self.root / fname
        img = np.array(Image.open(img_path).convert("L"))  # single-channel SAR
        boxes = self._boxes_cache[fname]
        mask = rasterize_boxes(boxes, size=img.shape)

        if self.transform:
            augmented = self.transform(image=img, mask=mask)
            img = augmented["image"]
            mask = augmented["mask"]
        return img, mask.long()


def get_transforms(img_size=256):
    train_tf = A.Compose([
        A.Resize(img_size, img_size),
        A.HorizontalFlip(p=0.5),
        A.VerticalFlip(p=0.5),
        A.RandomRotate90(p=0.5),
        A.RandomBrightnessContrast(brightness_limit=0.1, contrast_limit=0.1, p=0.5),
        A.Normalize(mean=(0.5,), std=(0.5,)),
        ToTensorV2(),
    ])
    val_tf = A.Compose([
        A.Resize(img_size, img_size),
        A.Normalize(mean=(0.5,), std=(0.5,)),
        ToTensorV2(),
    ])
    return train_tf, val_tf