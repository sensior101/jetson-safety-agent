# 모듈 간 데이터 형식

팀 합의 전 초안입니다. 확정되면 이 문서를 기준으로 구현합니다.

## A → B: 인식 결과 (`get_detection()` 반환값)

```json
{
  "person": true,
  "helmet": false,
  "person_count": 1,
  "confidence": 0.87,
  "helmet_conf": 0.12,
  "bbox_area_ratio": 0.18,
  "brightness": 45,
  "ts": 1765180000
}
```

| 필드 | 타입 | 설명 |
|---|---|---|
| `person` | bool | 사람 검출 여부 |
| `helmet` | bool | 안전모 착용 여부 |
| `person_count` | int | 검출된 사람 수 |
| `confidence` | float | 사람 검출 신뢰도 (0~1) |
| `helmet_conf` | float | 안전모 검출 신뢰도 (0~1) |
| `bbox_area_ratio` | float | 사람 박스가 화면에서 차지하는 비율. 초음파 거리와 비교해 사진 오검출 판별에 사용 |
| `brightness` | int | 프레임 평균 밝기 (0~255). 어두울 때 LED를 켜고 재확인하는 데 사용 |
| `ts` | int | 타임스탬프 (Unix 초) |

## C → B: 센서값 (`read_sensors()` 반환값)

```json
{
  "distance_cm": 42.5,
  "pir": true,
  "light": 310,
  "stopped": false,
  "mode": "normal"
}
```

| 필드 | 타입 | 설명 |
|---|---|---|
| `distance_cm` | float \| null | 초음파 거리 (cm). 측정 실패 시 `null` |
| `pir` | bool | PIR 움직임 감지 |
| `light` | int | 조도 센서 값 (0~1023, 밝을 때 커지는지는 실물로 확인) |
| `stopped` | bool | 비상정지 상태. `true`면 팬·경고 명령이 무시됨 |
| `mode` | string | `normal`, `inspection`, `visitor` 등 |

## B → C: 함수 호출

```json
{"name": "set_fan", "arguments": {"speed": 0}}
```

| 함수 | 인자 | 설명 |
|---|---|---|
| `set_fan` | `speed`: int (0~100) | 팬 속도 |
| `set_alert` | `level`: `green` / `yellow` / `red` | LED·부저 경고 단계 |
| `set_mode` | `mode`: string | 운전 모드 변경 |
| `send_alert` | `message`: string | MQTT 알림 전송 |

C의 `integration/validator.py`가 실행 전에 함수 이름과 인자 범위를 검증합니다.

## Jetson ↔ Arduino (Serial, 115200 baud)

한 줄에 하나씩, `\n`으로 끝납니다.

| 방향 | 형식 | 설명 |
|---|---|---|
| Arduino → Jetson | `D:42.5,L:310,P:1,S:0` | 거리(측정 실패 -1), 조도, PIR, 정지 여부. 0.1초마다 전송 |
| Jetson → Arduino | `FAN:0`~`FAN:100` | 팬 속도 (%) |
| Jetson → Arduino | `ALERT:green` / `yellow` / `red` | 신호등. `red`는 부저 포함 |
| Jetson → Arduino | `RESET` | 사람이 승인한 재가동. 거리가 20cm를 넘을 때만 동작. LLM 함수로 제공하지 않음 |
