"""
Inspect the DARTIS_2019 dataset. Run this BEFORE writing the dataloader. Prints: tab columns, subset distribution, file existence check, sample XML structure. Handles PANGAEA's metadata header and the real column names. """
import sys
from pathlib import Path
from collections import Counter
import pandas as pd
import xml.etree.ElementTree as ET

BASE = Path("data/raw/dartis_2019")
ROOT = BASE / "DARTIS_2019_allfiles"   # where the jpg/xml files actually live
TAB = BASE / "DARTIS_2019.tab"          # the .tab file stays one level up

# Real PANGAEA column names for DARTIS_2019
FNAME_COL = "IMAGE (jpg_file)"
SUBSET_COL = "Image set (subset; oc : oil/coast; ow : ...)"


def find_xml_for(jpg_path: Path):
    cand = jpg_path.with_suffix(".xml")
    return cand if cand.exists() else None


def load_tab(tab_path: Path) -> pd.DataFrame:
    """Skip the PANGAEA metadata block (lines up to and including '*/') and read the tab-separated table."""
    with open(tab_path, encoding="utf-8") as f:
        lines = f.readlines()
    # The metadata block ends with a line that is just "*/"
    end_idx = None
    for i, line in enumerate(lines):
        if line.strip() == "*/":
            end_idx = i
            break
    if end_idx is None:
        # No metadata block, just read normally
        return pd.read_csv(tab_path, sep="\t")
    return pd.read_csv(tab_path, sep="\t", skiprows=end_idx + 1)


def summarize_xml(xml_path: Path) -> dict:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    objs = root.findall("object")
    names = []
    boxes = []
    for o in objs:
        n = o.find("name")
        if n is not None:
            names.append(n.text.strip())
        bb = o.find("bndbox")
        if bb is not None:
            try:
                boxes.append((
                    int(bb.find("xmin").text),
                    int(bb.find("ymin").text),
                    int(bb.find("xmax").text),
                    int(bb.find("ymax").text),
                ))
            except (AttributeError, ValueError):
                pass
    size = root.find("size")
    return {
        "filename": xml_path.name,
        "size": (size.find("width").text, size.find("height").text) if size is not None else ("?", "?"),
        "depth": size.find("depth").text if size is not None else "?",
        "n_objects": len(objs),
        "names": names,
        "boxes": boxes,
    }


def main():
    if not TAB.exists():
        sys.exit(f"[error] {TAB} not found")

    # --- Skip PANGAEA metadata block ----------------------------------------
    df = load_tab(TAB)
    print("=" * 60)
    print(f"DARTIS_2019.tab  rows={len(df)}  cols={len(df.columns)}")
    print("=" * 60)
    print(f"\nColumns ({len(df.columns)}):")
    for c in df.columns:
        print(f"  - {c!r}")
    print(f"\nDtypes:\n{df.dtypes.to_string()}")
    print(f"\nHead:\n{df.head(3).to_string()}")
    print(f"\nNull counts (top 5):\n{df.isnull().sum().sort_values(ascending=False).head().to_string()}")

    # --- Column validation ---------------------------------------------------
    if SUBSET_COL not in df.columns:
        print(f"\n[error] expected subset column not found: {SUBSET_COL!r}")
        print("Available columns:")
        for c in df.columns:
            print(f"  - {c!r}")
        return
    if FNAME_COL not in df.columns:
        print(f"\n[error] expected filename column not found: {FNAME_COL!r}")
        return

    # --- Subset distribution -------------------------------------------------
    print("\n" + "=" * 60)
    print("Subset distribution")
    print("=" * 60)
    print(df[SUBSET_COL].value_counts().to_string())

    # --- File existence check (sample to keep it fast on large datasets) ----
    sample_n = min(1000, len(df))
    sample = df.sample(sample_n, random_state=42) if len(df) > sample_n else df
    missing = [r[FNAME_COL] for _, r in sample.iterrows() if not (ROOT / r[FNAME_COL]).exists()]
    print(f"\nFile existence check (sample of {sample_n}):")
    print(f"  missing on disk: {len(missing)}")
    if missing:
        print(f"  examples: {missing[:5]}")

    # --- File extension sanity ----------------------------------------------
    print(f"\nFile extensions in TAB:")
    exts = Counter(str(r[FNAME_COL]).split(".")[-1] for _, r in df.iterrows())
    print(f"  {dict(exts)}")

    # --- Demo row check ------------------------------------------------------
    print("\n" + "=" * 60)
    print("Demo row ('ow-0001.jpg')")
    print("=" * 60)
    demo = df[df[FNAME_COL] == "ow-0001.jpg"]
    if demo.empty:
        print("Not found. Falling back to first 'ow' subset row.")
        demo = df[df[SUBSET_COL].str.startswith("ow", na=False)].head(1)
        if not demo.empty:
            print(f"  using fallback: {demo.iloc[0][FNAME_COL]!r}")
    print(demo.to_string())

    # --- Sample XML inspection ----------------------------------------------
    print("\n" + "=" * 60)
    print("Sample XML inspection (first 5 with XML present)")
    print("=" * 60)
    shown = 0
    for _, r in df.iterrows():
        jpg = ROOT / r[FNAME_COL]
        xml = find_xml_for(jpg)
        if xml is None:
            continue
        s = summarize_xml(xml)
        print(f"\n  {s['filename']}")
        print(f"    size: {s['size']}  depth: {s['depth']}  subset={r[SUBSET_COL]}")
        print(f"    n_objects: {s['n_objects']}  names: {Counter(s['names'])}")
        for i, bb in enumerate(s["boxes"][:3]):
            print(f"      box[{i}]: {bb}")
        if len(s["boxes"]) > 3:
            print(f"      ... and {len(s['boxes']) - 3} more boxes")
        shown += 1
        if shown >= 5:
            break

    # --- Aggregate name distribution across sampled XMLs --------------------
    print("\n" + "=" * 60)
    print("Object name distribution (sampled XMLs)")
    print("=" * 60)
    all_names = Counter()
    name_by_subset = {}
    checked = 0
    for _, r in df.iterrows():
        xml = find_xml_for(ROOT / r[FNAME_COL])
        if xml is None:
            continue
        s = summarize_xml(xml)
        all_names.update(s["names"])
        subset = r[SUBSET_COL]
        name_by_subset.setdefault(subset, Counter()).update(s["names"])
        checked += 1
        if checked >= 1000:
            break
    print(f"  checked {checked} XMLs")
    print(f"  overall: {dict(all_names)}")
    print(f"\n  by subset:")
    for subset, ctr in name_by_subset.items():
        print(f"    {subset}: {dict(ctr)}")

    # --- Class encoding recommendation --------------------------------------
    print("\n" + "=" * 60)
    print("Suggested CLASS_MAP for dataloader")
    print("=" * 60)
    print("  unique object names found:", sorted(all_names.keys()))
    print("  copy this into dataset.py and adjust as needed.")


if __name__ == "__main__":
    main()