# Hardware (C)

## 부품

| 부품 | 용도 |
|---|---|
| HC-SR04 초음파 | 거리 측정 |
| PIR 센서 | 움직임 감지 |
| 조도 센서 | 밝기 측정 |
| L9110 팬 모듈 | 위험 설비 모형 |
| 신호등 LED, 수동 부저 모듈 (`tone()` 2kHz) | 경고 |

## 배선

Arduino Uno(5V) 기준입니다. 모든 부품은 Arduino에 직접 연결하고, 브레드보드는 5V·GND 공유용으로만 씁니다. LED는 신호등 LED 모듈만 씁니다(RGB·개별 LED 미사용).

| 부품 | 부품 핀 → Arduino |
|---|---|
| 초음파 | VCC → 5V, TRIG → D7, ECHO → D8, GND → GND |
| 팬 모듈 | VCC → 5V, INA → D5, INB → D6, GND → GND |
| 부저 | S → D4, − → GND (가운데 핀은 연결하지 않음: 연결하면 부저가 뜨거워짐) |
| 신호등 LED | R → D9, Y → D10, G → D12, GND → GND |
| PIR | VCC → 5V, OUT → A1, GND → GND |
| 조도센서 CdS Cell GL5537 | 신호 → A0, 전원 → 5V·GND (브레드보드 공유) |

전원을 켜면 정지 상태(노란 LED)로 시작하고, `RESET`을 받아야 팬을 켤 수 있습니다. 15cm 이내면 정지(빨간 LED·부저)하고, 20cm 넘게 멀어지면 노란 LED로 바뀌지만 `RESET` 전까지 팬은 계속 정지합니다.

## Arduino 코드

[arduino/safety_controller/](arduino/safety_controller/)
