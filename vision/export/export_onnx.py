"""Export a trained YOLO .pt model to ONNX.

ONNX works on any machine, so this can run on a PC or Colab.
TensorRT engines must be built on the Jetson: see build_trt.py.

Usage (from the repository root):
    python vision/export/export_onnx.py --model models/best.pt
"""

from __future__ import annotations

import argparse
from pathlib import Path

from ultralytics import YOLO


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path("models/best.pt"))
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    out = YOLO(str(args.model)).export(format="onnx", imgsz=args.imgsz, simplify=True)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
