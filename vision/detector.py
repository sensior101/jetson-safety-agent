"""Person and helmet detection. Exposes get_detection() for the LLM agent.

Return format: docs/interface.md

The helmet model (classes helmet / head / person) is used by default:
- models/best_fp16.engine when TensorRT is installed and the engine exists (Jetson)
- models/best.pt otherwise
Set the VISION_MODEL environment variable to use another file (.pt, .onnx, or .engine).

`helmet` is True only when every head in the frame wears a helmet.
If anyone has a bare head, or no head is visible, it is False.

Run from the repository root:
    python -m vision.detector --source 0 --show
    python -m vision.detector --source path/to/image.jpg
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import time
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


def default_model() -> str:
    """VISION_MODEL if set, else the FP16 engine on a TensorRT device, else best.pt."""
    if os.environ.get("VISION_MODEL"):
        return os.environ["VISION_MODEL"]
    engine = MODELS_DIR / "best_fp16.engine"
    if engine.exists() and importlib.util.find_spec("tensorrt") is not None:
        return str(engine)
    return str(MODELS_DIR / "best.pt")


DEFAULT_MODEL = default_model()
CONF_THRESHOLD = float(os.environ.get("VISION_CONF", "0.4"))
CAMERA_INDEX = int(os.environ.get("VISION_CAMERA", "0"))

PERSON, HELMET, HEAD = "person", "helmet", "head"
SAME_HEAD_IOU = 0.5  # a helmet box and a head box overlapping this much are the same head


def iou(a: list[float], b: list[float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def merge_heads(heads: list[tuple[str, float, list[float]]]) -> list[tuple[str, float, list[float]]]:
    """Keep one label per head when the model marks the same head as both helmet and head."""
    kept: list[tuple[str, float, list[float]]] = []
    for head in sorted(heads, key=lambda h: h[1], reverse=True):
        if all(iou(head[2], k[2]) < SAME_HEAD_IOU for k in kept):
            kept.append(head)
    return kept


class Detector:
    def __init__(self, model_path: str = DEFAULT_MODEL, conf: float = CONF_THRESHOLD):
        self.model = YOLO(model_path, task="detect")
        self.conf = conf
        self.cap: cv2.VideoCapture | None = None

    def read_frame(self, camera_index: int = CAMERA_INDEX) -> np.ndarray:
        if self.cap is None or not self.cap.isOpened():
            self.cap = cv2.VideoCapture(camera_index)
        ok, frame = self.cap.read()
        if not ok:
            raise RuntimeError(f"Cannot read from camera {camera_index}")
        return frame

    def detect(self, frame: np.ndarray) -> dict:
        h, w = frame.shape[:2]
        result = self.model.predict(frame, conf=self.conf, verbose=False)[0]
        names = result.names

        persons: list[tuple[float, float]] = []
        heads: list[tuple[str, float, list[float]]] = []
        for cls, conf, xyxy in zip(
            result.boxes.cls.tolist(), result.boxes.conf.tolist(), result.boxes.xyxy.tolist()
        ):
            label = names[int(cls)]
            if label == PERSON:
                x1, y1, x2, y2 = xyxy
                persons.append((conf, max(0.0, x2 - x1) * max(0.0, y2 - y1) / (w * h)))
            elif label in (HELMET, HEAD):
                heads.append((label, conf, xyxy))

        heads = merge_heads(heads)
        head_areas = [(c, (b[2] - b[0]) * (b[3] - b[1]) / (w * h)) for _, c, b in heads]
        helmets = [c for label, c, _ in heads if label == HELMET]
        bare = [c for label, c, _ in heads if label == HEAD]

        # A helmet or a bare head also means a person is there.
        people = persons or head_areas
        person_count = max(len(persons), len(heads))
        helmet_conf = max(helmets, default=0.0)

        return {
            "person": bool(people),
            "helmet": bool(helmets) and not bare,
            "person_count": person_count,
            "confidence": round(max((c for c, _ in people), default=0.0), 3),
            "helmet_conf": round(helmet_conf, 3),
            "bbox_area_ratio": round(max((a for _, a in people), default=0.0), 3),
            "brightness": int(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean()),
            "ts": int(time.time()),
        }

    def close(self) -> None:
        if self.cap is not None:
            self.cap.release()
            self.cap = None


_detector: Detector | None = None


def get_detection(frame: np.ndarray | None = None) -> dict:
    """Detect people and helmets in the given frame, or in a new camera frame."""
    global _detector
    if _detector is None:
        _detector = Detector()
    if frame is None:
        frame = _detector.read_frame()
    return _detector.detect(frame)


def main() -> None:
    parser = argparse.ArgumentParser(description="Print get_detection() results as JSON.")
    parser.add_argument("--source", default=str(CAMERA_INDEX), help="camera index or image path")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--show", action="store_true", help="show the camera frame")
    args = parser.parse_args()

    global _detector
    _detector = Detector(args.model)

    if not args.source.isdigit():
        frame = cv2.imread(args.source)
        if frame is None:
            raise SystemExit(f"Cannot read image: {args.source}")
        print(json.dumps(get_detection(frame), ensure_ascii=False))
        return

    try:
        while True:
            frame = _detector.read_frame(int(args.source))
            print(json.dumps(get_detection(frame), ensure_ascii=False), flush=True)
            if args.show:
                cv2.imshow("detector", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        _detector.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
