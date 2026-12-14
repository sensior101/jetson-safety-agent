"""Serial communication between Jetson and Arduino.

Protocol: docs/interface.md

Print live sensor values:
    python3 -m integration.serial_bridge --port /dev/ttyACM0
Approve a restart after a stop (run by a person, never by the LLM):
    python3 -m integration.serial_bridge --port /dev/ttyACM0 --reset
"""

from __future__ import annotations

import argparse
import re
import time

LINE = re.compile(r"D:(-?\d+(?:\.\d+)?),L:(\d+),P:([01]),S:([01])")


def parse_line(text: str) -> dict | None:
    match = LINE.fullmatch(text.strip())
    if match is None:
        return None
    distance = float(match[1])
    return {
        "distance_cm": distance if distance >= 0 else None,
        "pir": match[3] == "1",
        "light": int(match[2]),
        "stopped": match[4] == "1",
    }


class SerialBridge:
    def __init__(self, port: str = "/dev/ttyACM0", ser=None):
        if ser is None:
            import serial

            ser = serial.Serial(port, 115200, timeout=1, write_timeout=1)
            time.sleep(2)  # opening the port reboots the Arduino
        self.ser = ser
        self.mode = "normal"

    def read_sensors(self) -> dict:
        self.ser.reset_input_buffer()
        for _ in range(5):  # the first line is usually cut in half
            values = parse_line(self.ser.readline().decode("ascii", "ignore"))
            if values is not None:
                return {**values, "mode": self.mode}
        raise RuntimeError("No valid sensor data from Arduino")

    def set_fan(self, speed: int) -> None:
        if not 0 <= speed <= 100:
            raise ValueError(f"speed must be 0-100: {speed}")
        self._send(f"FAN:{int(speed)}")

    def set_alert(self, level: str) -> None:
        if level not in ("green", "yellow", "red"):
            raise ValueError(f"unknown alert level: {level}")
        self._send(f"ALERT:{level}")

    def reset(self) -> None:
        """Allow the fan to run again. Call only after a person approves."""
        self._send("RESET")

    def _send(self, command: str) -> None:
        self.ser.write(f"{command}\n".encode("ascii"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Print Arduino sensor values.")
    parser.add_argument("--port", default="/dev/ttyACM0")
    parser.add_argument("--reset", action="store_true", help="approve a restart first")
    args = parser.parse_args()

    bridge = SerialBridge(args.port)
    if args.reset:
        bridge.reset()
    try:
        while True:
            print(bridge.read_sensors(), flush=True)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
