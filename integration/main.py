"""Main loop: camera + sensors -> LLM -> safety guard -> Arduino.

Run on the Jetson from the repository root while llama-server listens on 8081:
    VISION_MODEL=models/best_fp16.engine python3 -m integration.main

Type an operator command (for example "팬을 50% 속도로 제어해.") and Enter.
Type r and Enter to approve a restart: it sends RESET to the Arduino.
"""

import argparse
import queue
import threading
import time

from integration.pipeline import guard, process
from integration.serial_bridge import SerialBridge

STATUS_PROMPT = "현재 작업자 안전 상태를 판단하고 필요한 함수를 호출해줘."
HELMET_HOLD_S = 1.0  # one missed frame must not count as the helmet coming off; the guard adds 1 s more


def execute(bridge, calls):
    for call in calls:
        name, args = call["name"], call["arguments"]
        if name == "set_fan":
            bridge.set_fan(args["speed"])
        elif name == "set_alert":
            bridge.set_alert(args["level"])
        elif name == "send_alert":
            print("  알림:", args["message"])  # shortcut: printed only, MQTT is not wired yet
        elif name == "set_mode":
            print("  모드:", args["mode"])


def read_operator(commands):
    while True:
        commands.put(input().strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", default="/dev/ttyACM0")
    args = parser.parse_args()

    from vision.detector import get_detection  # loads the model, so import late

    bridge = SerialBridge(args.port)
    commands = queue.Queue()
    threading.Thread(target=read_operator, args=(commands,), daemon=True).start()
    last_helmet = 0.0

    while True:
        start = time.perf_counter()
        command = STATUS_PROMPT
        try:
            typed = commands.get_nowait()
        except queue.Empty:
            typed = ""
        if typed == "r":
            bridge.reset()
            guard.approve()
            print("  재가동 승인: RESET 전송")
        elif typed:
            command = typed

        detection = get_detection()
        now = time.time()
        if detection["helmet"]:
            last_helmet = now
        elif detection["person"] and now - last_helmet < HELMET_HOLD_S:
            detection = dict(detection, helmet=True)

        sensors = bridge.read_sensors()
        result = process(command, detection, sensors)
        execute(bridge, result["final_calls"])

        print(
            f"거리={sensors['distance_cm']} 사람={detection['person']} 안전모={detection['helmet']} "
            f"정지={sensors['stopped']} | LLM={[c['name'] for c in result['llm_calls']]} "
            f"-> {[(c['name'], c['arguments']) for c in result['final_calls']]} "
            f"| LLM {result.get('latency', 0):.2f}s, 전체 {time.perf_counter() - start:.2f}s",
            flush=True,
        )


if __name__ == "__main__":
    main()
