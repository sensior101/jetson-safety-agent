# 모델 파일

LLM 모델과 TensorRT 엔진은 용량 때문에 git에 올리지 않습니다.

| 파일 | 설명 | 얻는 방법 |
|---|---|---|
| `best.pt` / `best.onnx` | 안전모 YOLO11n | git에 포함 (용량이 작아서 예외로 올림) |
| `best_fp16.engine` | YOLO TensorRT FP16 엔진 | Jetson에서 `python3 vision/export/build_trt.py --model models/best.pt` (보드·JetPack마다 다시 빌드) |
| `qwen3-safety-situation-v3-Q8_0.gguf` | 상황 판단까지 파인튜닝한 Qwen3-0.6B (610MB) | [llm/finetune_situation.ipynb](../llm/finetune_situation.ipynb)를 Colab에서 실행해 생성 후 Jetson `~/models/`로 복사 |
