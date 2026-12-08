"""Build TensorRT engines (FP32 / FP16 / INT8) from a trained YOLO .pt model.

Run this ON THE JETSON. TensorRT engines only work on the device that built them.

Usage (from the repository root):
    python vision/export/build_trt.py --model models/best.pt
    python vision/export/build_trt.py --model models/best.pt --only fp16

Output: models/best_fp32.engine, models/best_fp16.engine, models/best_int8.engine
INT8 uses the val split of vision/data/data.yaml for calibration.
"""

from __future__ import annotations

import argparse
import shutil
import time
import traceback
from pathlib import Path

from ultralytics import YOLO

PRECISIONS = {
    "fp32": {},
    "fp16": {"half": True},
    "int8": {"int8": True},
}


def build(model_path: Path, precision: str, data: str, imgsz: int, fraction: float) -> Path:
    kwargs = dict(format="engine", imgsz=imgsz, device=0, **PRECISIONS[precision])
    if precision == "int8":
        kwargs.update(data=data, fraction=fraction)
    start = time.time()
    exported = Path(YOLO(str(model_path)).export(**kwargs))
    target = model_path.with_name(f"{model_path.stem}_{precision}.engine")
    shutil.move(exported, target)
    print(f"[{precision}] {target} ({time.time() - start:.0f}s)")
    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path("models/best.pt"))
    parser.add_argument("--data", default="vision/data/data.yaml")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--fraction", type=float, default=1.0, help="share of val images for INT8 calibration")
    parser.add_argument("--only", choices=list(PRECISIONS), nargs="+", default=list(PRECISIONS))
    args = parser.parse_args()

    failed = []
    for precision in args.only:
        try:
            build(args.model, precision, args.data, args.imgsz, args.fraction)
        except Exception:
            traceback.print_exc()
            failed.append(precision)
            print(f"[{precision}] FAILED, continuing with the next precision")
    if failed:
        print(f"Failed: {', '.join(failed)}. See docs/jetson-day.md for fixes.")


if __name__ == "__main__":
    main()
