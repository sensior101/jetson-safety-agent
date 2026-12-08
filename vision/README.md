# Vision (A)

사람·안전모 인식 YOLO 모델과 Jetson TensorRT 최적화

## 데이터

- 공개 데이터: 추후 작성
- 직접 촬영: 약 300장 (착용/미착용, 거리, 밝기, 사진 속 사람)
- 클래스: `helmet`, `head`, `person`
- 자세한 내용: [data/README.md](data/README.md)

## 학습

- 모델: YOLO nano 전이학습 (Colab)
- 노트북: [train/](train/)

## 변환

PyTorch → ONNX → TensorRT (FP32 / FP16 / INT8). TensorRT 엔진은 Jetson에서 직접 빌드합니다.

## 성능 비교

[benchmark/results.md](benchmark/results.md)

## 사용법

```python
from vision.detector import get_detection
result = get_detection()
```
반환 형식은 [docs/interface.md](../docs/interface.md)를 참고하세요.
