"""Compare accuracy, latency, and memory of YOLO models (PyTorch / ONNX / TensorRT).

Each model runs in its own process so memory numbers do not mix.

Usage (from the repository root):
    # On the Jetson, after build_trt.py
    python vision/benchmark/benchmark.py --models models/best.pt models/best_fp32.engine \
        models/best_fp16.engine models/best_int8.engine

    # Quick check on a PC
    python vision/benchmark/benchmark.py --models models/best.pt models/best.onnx --runs 20

Output: vision/benchmark/results.md (table) and results.json (raw numbers).
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = {".pt": "PyTorch", ".onnx": "ONNX", ".engine": "TensorRT"}


def label_for(path: Path) -> str:
    kind = LABELS.get(path.suffix, path.suffix)
    for p in ("fp32", "fp16", "int8"):
        if path.stem.endswith(p):
            return f"{kind} {p.upper()}"
    return f"{kind} FP32" if path.suffix in (".pt", ".onnx") else kind


def measure_one(model_path: str, data: str, imgsz: int, runs: int, image: str | None) -> dict:
    import numpy as np
    import psutil
    import torch
    from ultralytics import YOLO

    device = 0 if torch.cuda.is_available() else "cpu"
    proc = psutil.Process()
    sys_before = psutil.virtual_memory().used

    model = YOLO(model_path, task="detect")

    if image:
        import cv2

        frame = cv2.imread(image)
    else:
        frame = (np.random.rand(imgsz, imgsz, 3) * 255).astype("uint8")

    for _ in range(10):
        model.predict(frame, imgsz=imgsz, device=device, verbose=False)
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        model.predict(frame, imgsz=imgsz, device=device, verbose=False)
        times.append((time.perf_counter() - start) * 1000)

    result = {
        "model": model_path,
        "label": label_for(Path(model_path)),
        "latency_ms": round(statistics.mean(times), 2),
        "latency_p50_ms": round(statistics.median(times), 2),
        "fps": round(1000 / statistics.mean(times), 1),
        "rss_mb": round(proc.memory_info().rss / 2**20),
        "sys_mem_delta_mb": round((psutil.virtual_memory().used - sys_before) / 2**20),
    }

    if data:
        metrics = model.val(data=data, imgsz=imgsz, batch=1, device=device, plots=False, verbose=False)
        names = metrics.names
        per_class = {names[int(c)]: float(ap) for c, ap in zip(metrics.ap_class_index, metrics.box.ap50)}
        result.update(
            map50=round(float(metrics.box.map50), 4),
            map50_95=round(float(metrics.box.map), 4),
            ap50_per_class={k: round(v, 4) for k, v in per_class.items()},
        )
    return result


def environment() -> dict:
    env = {"platform": platform.platform(), "python": platform.python_version()}
    try:
        import torch

        env["torch"] = torch.__version__
        env["gpu"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none"
    except Exception:
        pass
    try:
        import tensorrt

        env["tensorrt"] = tensorrt.__version__
    except Exception:
        pass
    try:
        import ultralytics

        env["ultralytics"] = ultralytics.__version__
    except Exception:
        pass
    jetson = Path("/etc/nv_tegra_release")
    if jetson.exists():
        env["l4t"] = jetson.read_text().splitlines()[0]
    return env


def fmt(v, digits=3) -> str:
    return "-" if v is None else (f"{v:.{digits}f}" if isinstance(v, float) else str(v))


def write_report(results: list[dict], env: dict, out_md: Path) -> None:
    lines = [
        "# 성능 비교",
        "",
        "| 형식 | mAP50 | mAP50-95 | 안전모 AP50 | 지연 평균 (ms) | 지연 중앙값 (ms) | FPS | 프로세스 메모리 (MB) | 시스템 메모리 증가 (MB) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        if "error" in r:
            lines.append(f"| {r['label']} | 실패: {r['error']} | | | | | | | |")
            continue
        helmet = r.get("ap50_per_class", {}).get("helmet")
        lines.append(
            f"| {r['label']} | {fmt(r.get('map50'))} | {fmt(r.get('map50_95'))} | {fmt(helmet)} "
            f"| {r['latency_ms']} | {r['latency_p50_ms']} | {r['fps']} | {r['rss_mb']} | {r['sys_mem_delta_mb']} |"
        )
    lines += ["", "## 측정 환경", ""]
    lines += [f"- {k}: `{v}`" for k, v in env.items()]
    lines += ["", f"측정 시각: {time.strftime('%Y-%m-%d %H:%M')}", ""]
    out_md.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--data", default="vision/data/data.yaml", help="'' to skip accuracy")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--runs", type=int, default=200)
    parser.add_argument("--image", help="image used for latency (default: random noise)")
    parser.add_argument("--out", type=Path, default=HERE / "results.md")
    parser.add_argument("--single", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.single:
        print("RESULT " + json.dumps(measure_one(args.models[0], args.data, args.imgsz, args.runs, args.image)))
        return

    results = []
    for m in args.models:
        print(f"=== {m}", flush=True)
        cmd = [sys.executable, __file__, "--single", "--models", m, "--data", args.data,
               "--imgsz", str(args.imgsz), "--runs", str(args.runs)]
        if args.image:
            cmd += ["--image", args.image]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        line = next((l for l in proc.stdout.splitlines() if l.startswith("RESULT ")), None)
        if line:
            r = json.loads(line[len("RESULT "):])
            print(json.dumps(r, ensure_ascii=False))
        else:
            err = (proc.stderr.strip().splitlines() or ["unknown error"])[-1]
            print(proc.stderr[-2000:])
            r = {"model": m, "label": label_for(Path(m)), "error": err[:120]}
        results.append(r)

    env = environment()
    args.out.with_suffix(".json").write_text(
        json.dumps({"environment": env, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_report(results, env, args.out)
    print(f"Saved {args.out} and {args.out.with_suffix('.json')}")


if __name__ == "__main__":
    main()
