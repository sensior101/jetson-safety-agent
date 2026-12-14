# Jetson Safety Agent

카메라·센서로 위험을 감지하고 온디바이스 LLM이 판단해 팬 정지·경고하는 위험구역 작업자 안전 에이전트

> 지능형 IoT 통신시스템 2026 기말 프로젝트. 수업용 모형이며 실제 산업 안전장치가 아닙니다.

## 시스템 구조

| 단계 | 하는 일 | 사용 기술 | 담당 |
|---|---|---|---|
| 인식 | 사람·안전모 인식, 거리·조도 측정 | YOLO nano, ONNX·TensorRT, Arduino Serial | A, C |
| 계획 | 인식 결과와 관리자 지시를 종합해 함수 선택 | Qwen3 0.6B LoRA, GGUF, llama.cpp | B |
| 행동 | 함수 호출을 SafetyGuard로 검증한 뒤 팬·LED·부저 구동, 알림 출력 | Arduino Serial | C |
| 보고 | 무엇을 왜 했는지 설명 | LLM 응답 화면 표시 | B, C |

LLM 함수: `get_detection()`, `read_sensors()`, `set_fan(speed)`, `set_alert(level)`, `set_mode(mode)`, `send_alert(message)`

모듈 간 데이터 형식은 [docs/interface.md](docs/interface.md)를 참고하세요.

## 폴더 구성

| 폴더 | 내용 | 담당 |
|---|---|---|
| [`vision/`](vision/) | 안전모 데이터, YOLO 학습, ONNX·TensorRT 변환, 성능 비교 | A |
| [`llm/`](llm/) | 함수 정의, 학습 데이터, LoRA 파인튜닝, 평가 | B |
| [`hardware/`](hardware/) | Arduino 코드, 배선, 부품 | C |
| [`integration/`](integration/) | 전체 루프, Serial 통신, SafetyGuard 검증 | C |
| [`docs/`](docs/) | 인터페이스 정의, AI 도구 사용 내역, 발표자료·대본·시연 구성 | 공동 |
| [`models/`](models/) | 모델 파일 다운로드 안내 (파일은 git에 올리지 않음) | 공동 |

## 하드웨어

Jetson Orin Nano, USB 웹캠, Arduino Uno + 초음파(HC-SR04)·인체감지(PIR)·조도 센서, 팬(모터 드라이버), 신호등 LED, 부저.
Arduino는 Jetson과 USB Serial(115200)로 연결되고, 100ms마다 `D:<cm>,L:<조도>,P:<0/1>,S:<0/1>`를 보내며 `FAN:0-100`, `ALERT:green|yellow|red`, `RESET` 명령을 받습니다.

## 판단 규칙 (위에서부터 먼저 적용)

| 상황 | 팬 | 신호등 |
|---|---|---|
| 초음파 오류 (값 없음) | 0% | 빨강 |
| 15cm 이내 접근 | 0% | 빨강 (Arduino가 직접 정지) |
| 정지 후 승인 대기 | 0% | 노랑 |
| 사람 있음 + 안전모 미착용 | 0% | 빨강 |
| 사람 없음인데 움직임 감지 | 0% | 빨강 |
| 50cm 이내인데 안전모 쓴 사람 확인 불가 | 0% | 빨강 |
| 조명 부족 (밝기 < 50) | 30% | 노랑 |
| 안전모 착용 + 50cm 이내 | 30% | 노랑 |
| 그 밖의 정상 상태 | 70% | 초록 |

- LLM이 판단하고, [SafetyGuard](integration/safety_guard.py)가 위 규칙으로 결과를 한 번 더 강제합니다.
- 빨강 조건은 1초 넘게 이어져야 빨강이 되고, 그 전에는 노랑으로 멈춥니다 (한 프레임 오인식 방지).
- 손에 든 안전모는 착용으로 치지 않습니다 (사람 박스 윗부분에 있어야 착용).
- 15cm 정지 후에는 사람이 `r`을 입력해 승인해야만 재가동합니다.

## 결과

| 항목 | 값 |
|---|---|
| YOLO 안전모 (TensorRT FP16) | mAP50 약 0.82, 12.3ms |
| LLM 응답 (Jetson, llama.cpp) | 약 0.56초, 79 tok/s |
| 판단 루프 1회 | 약 0.6초 |
| 상황 판단 정확도 (64문제) | 학습 전 0% → 240건 36% → 1320건 81% |
| 직접 명령 정확도 (100문제) | 84% → 99% |
| 여러 명령 (60문제) | 60/60 |

240건 학습은 Colab([노트북](llm/finetune_situation.ipynb)), 1320건 재학습은 Colab 무료 GPU 한도 때문에 같은 코드로 Jetson에서 실행했습니다.

## 실행 방법 (Jetson)

1. LLM 서버 실행

   ```bash
   cd ~/hyungkyu/llama.cpp && nohup ./build/bin/llama-server -m ~/models/qwen3-safety-situation-v3-Q8_0.gguf \
     -ngl 99 -c 4096 --host 127.0.0.1 --port 8081 --jinja > server.log 2>&1 &
   ```

2. 전체 루프 실행 (Arduino는 `/dev/ttyACM0`, 카메라는 0번)

   ```bash
   VISION_CONF=0.3 VISION_MODEL=models/best_fp16.engine python -m integration.main
   ```

3. 조작: `r` + Enter는 재가동 승인, 자연어 입력(예: `팬을 50%로 돌려`)은 관리자 명령, `Ctrl+C`는 종료.

Arduino 업로드: `arduino-cli compile --upload -p /dev/ttyACM0 -b arduino:avr:uno hardware/arduino/safety_controller`

테스트: `python -m unittest integration.test_safety_guard`

## 팀

| 이름 | 역할 | 기여도 |
|---|---|---|
| 이서현 | A 비전: YOLO 안전모 학습, TensorRT 변환·벤치마크 | 33% |
| 이형규 | B LLM: 함수 설계, 명령 데이터셋, 파인튜닝 | 33% |
| 김지훈 | C 하드웨어·통합: Arduino·센서, Serial, SafetyGuard, 상황 판단 학습 | 34% |

## 시연 영상

추후 추가
