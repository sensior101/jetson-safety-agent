# Jetson Safety Agent

카메라·센서로 위험을 감지하고 온디바이스 LLM이 판단해 팬 정지·경고하는 위험구역 작업자 안전 에이전트

> 지능형 IoT 통신시스템 2026 기말 프로젝트. 수업용 모형이며 실제 산업 안전장치가 아닙니다.

## 시스템 구조

| 단계 | 하는 일 | 사용 기술 | 담당 |
|---|---|---|---|
| 인식 | 사람·안전모 인식, 거리·조도 측정 | YOLO nano, ONNX·TensorRT, Arduino Serial | A, C |
| 계획 | 인식 결과와 관리자 지시를 종합해 함수 선택 | Qwen3 0.6B LoRA, GGUF, llama.cpp | B |
| 행동 | 함수 호출을 검증한 뒤 팬·LED·부저 구동, 알림 전송 | Arduino Serial, MQTT | C |
| 보고 | 무엇을 왜 했는지 설명 | LLM 응답 화면 표시 | B, C |

LLM 함수: `get_detection()`, `read_sensors()`, `set_fan(speed)`, `set_alert(level)`, `set_mode(mode)`, `send_alert(message)`

모듈 간 데이터 형식은 [docs/interface.md](docs/interface.md)를 참고하세요.

## 폴더 구성

| 폴더 | 내용 | 담당 |
|---|---|---|
| [`vision/`](vision/) | 안전모 데이터, YOLO 학습, ONNX·TensorRT 변환, 성능 비교 | A |
| [`llm/`](llm/) | 함수 정의, 학습 데이터, LoRA 파인튜닝, 평가 | B |
| [`hardware/`](hardware/) | Arduino 코드, 배선, 부품 | C |
| [`integration/`](integration/) | 전체 루프, Serial 통신, 함수 검증, MQTT 알림 | C |
| [`docs/`](docs/) | 인터페이스 정의, AI 도구 사용 내역 | 공동 |
| [`models/`](models/) | 모델 파일 다운로드 안내 (파일은 git에 올리지 않음) | 공동 |

## 안전 원칙

- 15cm 이내는 Arduino가 LLM과 무관하게 즉시 정지합니다.
- 정지 후에는 사용자 승인 없이 재가동하지 않습니다.

## 실행 방법

추후 작성

## 시연 영상

추후 추가
