"""Person and helmet detection. Exposes get_detection() for the LLM agent.

Return format: docs/interface.md

The model is chosen by the VISION_MODEL environment variable (default: yolo11n.pt).
Any format Ultralytics can load works: .pt, .onnx, or a TensorRT .engine.

- Baseline (COCO) model: only `person` is detected, so `helmet` is always False.
- Helmet model (classes helmet / head / person): `helmet` is filled in.

Run from the repository root:
    python -m vision.detector --source 0 --show
    python -m vision.detector --source path/to/image.jpg
"""

from __future__ import annotations

import argparse
import json
import os
import time

import cv2
import numpy as np
from ultralytics import YOLO

DEFAULT_MODEL = os.environ.get("VISION_MODEL", "yolo11n.pt")
CONF_THRESHOLD = float(os.environ.get("VISION_CONF", "0.4"))
CAMERA_INDEX = int(os.environ.get("VISION_CAMERA", "0"))

PERSON, HELMET, HEAD = "person", "helmet", "head"


def on_head(helmet, person) -> bool:
    """Helmet centre inside the person box horizontally and in its top quarter (a little above is fine)."""
    cx, cy = (helmet[0] + helmet[2]) / 2, (helmet[1] + helmet[3]) / 2
    px1, py1, px2, py2 = person
    ph = py2 - py1
    return px1 <= cx <= px2 and py1 - 0.1 * ph <= cy <= py1 + 0.25 * ph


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

        boxes: dict[str, list[tuple[float, float]]] = {PERSON: [], HELMET: [], HEAD: []}
        xyxys: dict[str, list[list[float]]] = {PERSON: [], HELMET: [], HEAD: []}
        for cls, conf, xyxy in zip(
            result.boxes.cls.tolist(), result.boxes.conf.tolist(), result.boxes.xyxy.tolist()
        ):
            label = names[int(cls)]
            if label in boxes:
                x1, y1, x2, y2 = xyxy
                area = max(0.0, x2 - x1) * max(0.0, y2 - y1) / (w * h)
                boxes[label].append((conf, area))
                xyxys[label].append(xyxy)

        # A helmet or a bare head also means a person is there.
        people = boxes[PERSON] or boxes[HELMET] + boxes[HEAD]
        person_count = max(len(boxes[PERSON]), len(boxes[HELMET]) + len(boxes[HEAD]))

        # A helmet held in the hand must not count: when a person box is seen, the helmet
        # has to sit on its top part (the head).
        worn = [c for (c, _), b in zip(boxes[HELMET], xyxys[HELMET])
                if not xyxys[PERSON] or any(on_head(b, p) for p in xyxys[PERSON])]
        helmet_conf = max(worn, default=0.0)
        head_conf = max((c for c, _ in boxes[HEAD]), default=0.0)

        return {
            "person": bool(people),
            "helmet": bool(worn) and helmet_conf >= head_conf,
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
