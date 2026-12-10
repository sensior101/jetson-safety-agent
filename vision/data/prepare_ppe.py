"""Convert the Ultralytics Construction-PPE dataset to our 3 classes.

    helmet (0)    -> helmet (0)
    no_helmet (6) -> head (1)
    Person (5)    -> person (2)

Other classes (gloves, vest, ...) are dropped.

Usage (from the repository root):
    python vision/data/prepare_ppe.py                     # download and convert
    python vision/data/prepare_ppe.py --src path/to/construction-ppe   # use an unzipped copy
"""

from __future__ import annotations

import argparse
import shutil
import urllib.request
import zipfile
from pathlib import Path

URL = "https://github.com/ultralytics/assets/releases/download/v0.0.0/construction-ppe.zip"
CLASS_MAP = {0: 0, 6: 1, 5: 2}
DATA_DIR = Path(__file__).resolve().parent


def download(dest: Path) -> Path:
    zip_path = dest / "construction-ppe.zip"
    if not zip_path.exists():
        dest.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {URL} (about 650 MB)...")
        urllib.request.urlretrieve(URL, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(dest)
    return find_root(dest)


def find_root(base: Path) -> Path:
    for p in [base, *base.rglob("*")]:
        if (p / "images").is_dir() and (p / "labels").is_dir():
            return p
    raise SystemExit(f"Cannot find images/ and labels/ under {base}")


def convert(src: Path, out: Path, prefix: str = "ppe_") -> None:
    total = {0: 0, 1: 0, 2: 0}
    for split in ("train", "val", "test"):
        img_dir = src / "images" / split
        if not img_dir.is_dir():
            continue
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)
        n = 0
        for img in img_dir.iterdir():
            if img.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            label = src / "labels" / split / f"{img.stem}.txt"
            lines = []
            if label.exists():
                for line in label.read_text().splitlines():
                    parts = line.split()
                    if parts and int(parts[0]) in CLASS_MAP:
                        new_cls = CLASS_MAP[int(parts[0])]
                        total[new_cls] += 1
                        lines.append(" ".join([str(new_cls), *parts[1:]]))
            shutil.copy2(img, out / "images" / split / f"{prefix}{img.name}")
            (out / "labels" / split / f"{prefix}{img.stem}.txt").write_text("\n".join(lines))
            n += 1
        print(f"{split}: {n} images")
    print(f"boxes  helmet={total[0]}  head={total[1]}  person={total[2]}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", type=Path, help="unzipped Construction-PPE folder")
    parser.add_argument("--download-dir", type=Path, default=DATA_DIR / "_download")
    parser.add_argument("--out", type=Path, default=DATA_DIR)
    args = parser.parse_args()

    src = find_root(args.src) if args.src else download(args.download_dir)
    convert(src, args.out)


if __name__ == "__main__":
    main()
