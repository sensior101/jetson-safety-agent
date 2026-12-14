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
| `helmet` | bool | 화면의 모든 머리가 안전모를 썼으면 `true`. 한 명이라도 안 썼거나 머리가 안 보이면 `false` |
| `person_count` | int | 검출된 사람 수 (사람 박스 수와 머리 박스 수 중 큰 값) |
| `confidence` | float | 사람 검출 신뢰도 (0~1) |
| `helmet_conf` | float | 가장 확실한 안전모의 신뢰도 (0~1). 안전모가 없으면 0 |
| `bbox_area_ratio` | float | 사람 박스가 화면에서 차지하는 비율. 초음파 거리와 비교해 사진 오검출 판별에 사용 |
| `brightness` | int | 프레임 평균 밝기 (0~255). 어두울 때 LED를 켜고 재확인하는 데 사용 |
| `ts` | int | 타임스탬프 (Unix 초) |

## C → B: 센서값 (`read_sensors()` 반환값)

```json
{
  "distance_cm": 42.5,
  "pir": true,
  "light": 310,
  "mode": "normal"
}
```

| 필드 | 타입 | 설명 |
|---|---|---|
| `distance_cm` | float | 초음파 거리 (cm) |
| `pir` | bool | PIR 움직임 감지 |
| `light` | int | 조도 센서 값 |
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
