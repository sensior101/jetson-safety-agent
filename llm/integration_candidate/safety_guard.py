import math
from integration.validator import validate_calls


class SafetyGuard:
    def __init__(self):
        self.stopped = True

    def stop(self, reason):
        self.stopped = True
        return [
            {"name": "set_fan",
             "arguments": {"speed": 0}},
            {"name": "set_alert",
             "arguments": {"level": "red"}},
            {"name": "send_alert",
             "arguments": {"message": reason}}
        ]

    def check(self, calls, detection, sensors):
        if not isinstance(detection, dict):
            return self.stop("인식 데이터 오류")

        if not isinstance(sensors, dict):
            return self.stop("센서 데이터 오류")

        distance = sensors.get("distance_cm")
        person = detection.get("person")
        helmet = detection.get("helmet")

        if (
            type(distance) not in (int, float)
            or not math.isfinite(distance)
            or distance <= 0
        ):
            return self.stop("센서 오류")

        if distance <= 15:
            return self.stop("위험거리 접근")

        if type(person) is not bool or type(helmet) is not bool:
            return self.stop("인식 데이터 오류")

        if person and not helmet:
            return self.stop("안전모 미착용")

        if not person and sensors.get("pir") is True:
            return self.stop("센서 인식 불일치")

        valid, reason = validate_calls(calls)

        if not valid:
            return self.stop("잘못된 함수 호출")

        for call in calls:
            if call["name"] == "set_fan":
                speed = call["arguments"]["speed"]

                if speed == 0:
                    self.stopped = True

        for call in calls:
            if call["name"] == "set_fan":
                speed = call["arguments"]["speed"]

                if self.stopped and speed > 0:
                    return self.stop("재가동 승인 필요")

        if self.stopped:
            return self.stop("안전 정지 상태 유지")

        return calls
