# Vision (A)

사람·안전모 인식 YOLO 모델과 Jetson TensorRT 최적화

## 데이터

- 공개 데이터: [Ultralytics Construction-PPE](https://docs.ultralytics.com/datasets/detect/construction-ppe/) 1000장 (train 800 / val 200)
  - 원래 클래스 중 `helmet`, `no_helmet`, `Person`만 남겨 우리 클래스로 변환합니다.
  - 변환 후 박스 수: helmet 1576, head 813, person 2443
- 직접 촬영: 약 300장 (착용/미착용, 거리, 밝기, 사진 속 사람)
- 클래스: `helmet`(안전모 쓴 머리), `head`(안 쓴 머리), `person`
- 자세한 내용: [data/README.md](data/README.md)

```bash
python vision/data/prepare_ppe.py   # 다운로드(약 650MB)와 클래스 변환
```

## 학습

Colab 노트북 [train/train_colab.ipynb](train/train_colab.ipynb)을 엽니다. YOLO11n 전이학습, 검증, ONNX 변환까지 한 번에 진행하고 결과를 구글 드라이브에 저장합니다.

- v1: 공개 데이터만
- v2: 공개 데이터 + 직접 촬영 (드라이브에 `own_data.zip`을 올리면 자동으로 v2가 됩니다)

## 변환

PyTorch → ONNX → TensorRT (FP32 / FP16 / INT8). **TensorRT 엔진은 Jetson에서 직접 빌드합니다.**

```bash
python vision/export/export_onnx.py --model models/best.pt   # PC·Colab 가능
python3 vision/export/build_trt.py --model models/best.pt    # Jetson에서만
```

## 성능 비교

```bash
python3 vision/benchmark/benchmark.py --models models/best.pt     models/best_fp32.engine models/best_fp16.engine models/best_int8.engine
```

결과: [benchmark/results.md](benchmark/results.md)

Jetson 작업 순서는 [docs/jetson-day.md](../docs/jetson-day.md)를 참고하세요.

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
| `VISION_MODEL` | 안전모 모델 (아래 참고) | `.pt`, `.onnx`, `.engine` 모두 가능 |
| `VISION_CONF` | `0.4` | 신뢰도 기준값 |
| `VISION_CAMERA` | `0` | 웹캠 번호 |

`VISION_MODEL`을 지정하지 않으면 안전모 모델을 자동으로 고릅니다.

- Jetson처럼 TensorRT가 설치되어 있고 `models/best_fp16.engine`이 있으면 FP16 엔진
- 그 밖에는 `models/best.pt`

### `helmet` 판단 기준

화면에 보이는 **모든 머리가 안전모를 썼을 때만** `helmet`이 `true`입니다.

- 한 명이라도 안전모를 안 썼으면 `false`
- 사람은 보이는데 머리가 안 보이면(뒷모습, 먼 거리 등) `false`
- 같은 머리를 안전모와 맨머리로 동시에 인식하면 더 확실한 쪽 하나만 씁니다
