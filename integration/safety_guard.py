import math
import time
from integration.validator import validate_calls


CONFIRM_S = 1.0  # a danger seen for less than this is a warning (fan off, yellow), not a red stop


class SafetyGuard:
    def __init__(self, clock=time.monotonic):
        self.stopped = True
        self.clock = clock
        self.since = {}  # reason -> when it was first seen without a break

    def confirm(self, reason):
        """Red stop once the reason has lasted CONFIRM_S; before that fan off and yellow."""
        first = self.since.setdefault(reason, self.clock())
        if self.clock() - first >= CONFIRM_S:
            return self.stop(reason)
        return self.hold()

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

    def hold(self):
        # Danger is gone but nobody approved a restart: fan off, yellow, no buzzer.
        return [
            {"name": "set_fan",
             "arguments": {"speed": 0}},
            {"name": "set_alert",
             "arguments": {"level": "yellow"}},
        ]

    def approve(self):
        """Called only after a person approves the restart (Arduino RESET)."""
        self.stopped = False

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
            return self.confirm("센서 오류")

        self.since.pop("센서 오류", None)

        if distance <= 15:
            return self.stop("위험거리 접근")

        if type(person) is not bool or type(helmet) is not bool:
            return self.stop("인식 데이터 오류")

        if person and not helmet:
            return self.confirm("안전모 미착용")
        self.since.pop("안전모 미착용", None)

        if not person and sensors.get("pir") is True:
            return self.confirm("센서 인식 불일치")
        self.since.pop("센서 인식 불일치", None)

        # The helmet model often misses a bare-headed worker, so something within 50 cm
        # that the camera cannot confirm as a helmeted person is treated as no helmet.
        if not person and distance <= 50:
            return self.confirm("안전모 확인 불가")
        self.since.pop("안전모 확인 불가", None)

        valid, reason = validate_calls(calls)

        if not valid:
            return self.stop("잘못된 함수 호출")

        # The Arduino latch is the source of truth: it is set on its own at 15 cm.
        if sensors.get("stopped") is True:
            self.stopped = True

        if self.stopped:
            return self.hold()

        # The LLM sometimes answered 70%/green for a worker within 50 cm; never allow faster than the slow rule.
        if person and distance <= 50:
            return [
                {"name": c["name"], "arguments": {"speed": min(c["arguments"]["speed"], 30)}} if c["name"] == "set_fan"
                else {"name": "set_alert", "arguments": {"level": "yellow"}}
                if c["name"] == "set_alert" and c["arguments"]["level"] == "green" else c
                for c in calls
            ]

        return calls
