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

```bash
pip install -r vision/requirements.txt

# 웹캠으로 실행 (결과를 JSON으로 계속 출력, q로 종료)
python -m vision.detector --source 0 --show

# 이미지 한 장으로 확인
python -m vision.detector --source path/to/image.jpg
```

다른 코드에서 쓸 때:

```python
from vision.detector import get_detection
result = get_detection()          # 카메라에서 새 프레임을 읽어 인식
result = get_detection(frame)     # 이미 읽은 프레임을 넘겨도 됨
```

반환 형식은 [docs/interface.md](../docs/interface.md)를 참고하세요.

### 모델 바꾸기

환경 변수로 모델과 설정을 바꿉니다. 코드는 그대로 둡니다.

| 환경 변수 | 기본값 | 설명 |
|---|---|---|
| `VISION_MODEL` | `yolo11n.pt` | `.pt`, `.onnx`, `.engine` 모두 가능 |
| `VISION_CONF` | `0.4` | 신뢰도 기준값 |
| `VISION_CAMERA` | `0` | 웹캠 번호 |

지금 기본값은 COCO로 학습된 기본 YOLO 모델이라 **사람만 인식하고 `helmet`은 항상 `false`** 입니다. 안전모 모델 학습이 끝나면 `VISION_MODEL`만 바꾸면 됩니다.
