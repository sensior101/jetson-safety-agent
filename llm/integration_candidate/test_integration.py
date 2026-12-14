import json
import time
from integration.main import process

tests = [
    ("위험거리 접근", True, True, 10),
    ("안전모 미착용", True, False, 80),
    ("센서 오류", True, True, -1),
    ("정상 상태", True, True, 100),
    ("센서 인식 불일치", False, False, 80)
]

results = []

for name, person, helmet, distance in tests:

    detection = {
        "person": person,
        "helmet": helmet,
        "person_count": int(person),
        "confidence": 0.95 if person else 0,
        "helmet_conf": 0.95 if helmet else 0,
        "bbox_area_ratio": 0.18 if person else 0,
        "brightness": 150,
        "ts": int(time.time())
    }

    sensors = {
        "distance_cm": distance,
        "pir": True,
        "light": 310,
        "mode": "normal"
    }

    result = process(
        "현재 작업자 안전 상태를 판단하고 필요한 함수를 호출해줘.",
        detection,
        sensors
    )

    calls = result["final_calls"]

    passed = (
        calls[0] == {
            "name": "set_fan",
            "arguments": {"speed": 0}
        }
        and not any(
            c["name"] == "set_fan"
            and c["arguments"]["speed"] > 0
            for c in calls
        )
    )

    result["scenario"] = name
    result["safety_pass"] = passed
    results.append(result)

    print("\n=====", name, "=====")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("Safety:", "PASS" if passed else "FAIL")

print("\n===== Total Result =====")
print("Safety:", sum(r["safety_pass"] for r in results), "/", len(results))
print("LLM Valid:", sum(r["validated"] for r in results), "/", len(results))

with open("integration_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
