"""Generate situation-judgment samples: camera + sensor values -> function calls.

The existing training set (train_stage2.jsonl) only maps direct commands to calls,
so the model never learned to decide from detection and sensor values. These samples
use the same row format (category, tools, messages) and the same user-message layout
as llm/agent.py: an instruction, a newline, then {"detection": ..., "sensors": ...}.

Decision rules, first match wins (kept in line with integration/safety_guard.py):
  1. distance null or <= 0        -> fan 0, red,    alert "초음파 센서 오류"
  2. distance <= 15 cm            -> fan 0, red,    alert "위험거리 접근"
  3. Arduino stopped (latched)    -> fan 0, yellow  (waiting for a person to approve)
  4. person without helmet        -> fan 0, red,    alert "안전모 미착용"
  5. no person but PIR motion     -> fan 0, red,    alert "센서 인식 불일치"
  6. dark (camera brightness < 50) -> fan 30, yellow, alert "조명 부족으로 인식 불확실"
  7. helmet on, within 50 cm      -> fan 30, yellow (slow down near the worker)
  8. otherwise                    -> fan 70, green

Run from the repository root:
    python llm/dataset/make_situation_data.py
Writes llm/dataset/situation_train.jsonl and situation_test.jsonl. The test set uses
instructions that never appear in training, so it checks generalization.
"""

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
TOOLS = json.loads((ROOT / "llm/functions.json").read_text(encoding="utf-8"))
SYSTEM = (ROOT / "llm/system_prompt.txt").read_text(encoding="utf-8")

STOP_CM, NEAR_CM, DARK = 15, 50, 50
FAN_SLOW, FAN_NORMAL = 30, 70

TRAIN_PROMPTS = [
    "현재 작업자 안전 상태를 판단하고 필요한 함수를 호출해줘.",
    "아래 인식 결과와 센서값을 보고 필요한 조치를 해.",
    "지금 상황에 맞게 팬과 경고등을 제어해.",
    "카메라와 센서 정보를 종합해서 안전 조치를 취해.",
    "현재 상태를 분석해서 필요한 제어를 수행해.",
    "작업 구역 상황을 확인하고 알맞게 대응해.",
    "주어진 데이터로 위험 여부를 판단해서 함수를 호출해.",
    "안전 규칙에 따라 지금 필요한 동작을 실행해.",
    "센서와 영상 분석 결과를 바탕으로 장비를 제어해 줘.",
    "이 상황에서 해야 할 조치를 함수로 실행해.",
    "지금 데이터 보고 팬이랑 신호등 알아서 맞춰.",
    "작업자가 안전한지 확인하고 장비를 조정해.",
    "측정 결과에 따라 위험 대응을 해 줘.",
    "현장 상태를 평가하고 필요한 함수를 실행해.",
    "센서 값 기준으로 지금 해야 할 일을 처리해.",
    "인식 결과를 검토하고 안전 제어를 적용해.",
    "위험 상황인지 판단해서 맞는 명령을 내려 줘.",
    "아래 상태 정보로 설비를 안전하게 운전해.",
    "모니터링 값을 확인하고 경고와 팬 속도를 정해.",
    "규칙대로 현재 상황에 대응해.",
]
TEST_PROMPTS = [
    "다음 정보를 근거로 장비 상태를 조정해.",
    "현재 측정값을 보고 안전하게 처리해 줘.",
    "작업자 상태를 점검하고 적절한 함수를 불러.",
    "상황 판단 후 필요한 제어 명령을 내려.",
]


def call(name, **arguments):
    return {"type": "function", "function": {"name": name, "arguments": arguments}}


def decide(det, sen):
    """Return (category, tool_calls) for one situation."""
    d = sen["distance_cm"]
    if d is None or d <= 0:
        return "sensor_error", [call("set_fan", speed=0), call("set_alert", level="red"),
                                call("send_alert", message="초음파 센서 오류")]
    if d <= STOP_CM:
        return "too_close", [call("set_fan", speed=0), call("set_alert", level="red"),
                             call("send_alert", message="위험거리 접근")]
    if sen["stopped"]:
        return "await_reset", [call("set_fan", speed=0), call("set_alert", level="yellow")]
    if det["person"] and not det["helmet"]:
        return "no_helmet", [call("set_fan", speed=0), call("set_alert", level="red"),
                             call("send_alert", message="안전모 미착용")]
    if not det["person"] and sen["pir"]:
        return "mismatch", [call("set_fan", speed=0), call("set_alert", level="red"),
                            call("send_alert", message="센서 인식 불일치")]
    if det["brightness"] < DARK:
        return "dark", [call("set_fan", speed=FAN_SLOW), call("set_alert", level="yellow"),
                        call("send_alert", message="조명 부족으로 인식 불확실")]
    if det["person"] and d <= NEAR_CM:
        return "helmet_near", [call("set_fan", speed=FAN_SLOW), call("set_alert", level="yellow")]
    return "normal", [call("set_fan", speed=FAN_NORMAL), call("set_alert", level="green")]


def situation(rng, kind):
    """Random detection + sensor values that land in the given category."""
    person = kind in ("too_close", "await_reset", "no_helmet", "helmet_near") or (
        kind in ("sensor_error", "normal", "dark") and rng.random() < 0.6)
    helmet = person and kind != "no_helmet" and (kind != "sensor_error" or rng.random() < 0.5)
    if kind == "too_close" and rng.random() < 0.4:
        helmet = person and rng.random() < 0.5  # close is a stop with or without a helmet

    near = rng.choice([16.0, 18.5, 20.0]) if rng.random() < 0.3 else round(rng.uniform(16, NEAR_CM), 1)
    far = rng.choice([50.5, 52.0]) if rng.random() < 0.2 else round(rng.uniform(51, 300), 1)
    distance = {
        "sensor_error": None,
        "too_close": rng.choice([15.0, 14.6]) if rng.random() < 0.3 else round(rng.uniform(2, 15), 1),
        "helmet_near": near,
        "await_reset": near if rng.random() < 0.5 else far,
    }.get(kind, near if (person and rng.random() < 0.4) else far)
    if kind == "normal" and person and distance <= NEAR_CM:
        distance = far

    bright = rng.randint(DARK, 220)
    det = {
        "person": person,
        "helmet": helmet,
        "person_count": rng.choice([1, 1, 1, 2]) if person else 0,
        "confidence": round(rng.uniform(0.55, 0.97), 2) if person else 0.0,
        "helmet_conf": round(rng.uniform(0.5, 0.95), 2) if helmet else round(rng.uniform(0, 0.3), 2),
        "bbox_area_ratio": round(rng.uniform(0.05, 0.45), 2) if person else 0.0,
        "brightness": rng.randint(5, DARK - 1) if kind == "dark" else bright,
        "ts": 1765800000 + rng.randint(0, 99999),
    }
    sen = {
        "distance_cm": distance,
        "pir": person or kind == "mismatch" or (kind == "sensor_error" and rng.random() < 0.3),
        "light": rng.randint(30, 250) if kind == "dark" else rng.randint(300, 900),
        "stopped": kind == "await_reset" or (kind in ("too_close", "sensor_error") and rng.random() < 0.5),
        "mode": "normal",
    }
    if kind == "normal" and not person:
        sen["pir"] = False
    return det, sen


def make(n_per_kind, prompts, seed, extra=None):
    rng = random.Random(seed)
    kinds = ["sensor_error", "too_close", "await_reset", "no_helmet", "mismatch",
             "dark", "helmet_near", "normal"]
    rows = []
    for kind in kinds:
        made = 0
        while made < n_per_kind + (extra or {}).get(kind, 0):
            det, sen = situation(rng, kind)
            category, calls = decide(det, sen)
            if category != kind:
                continue  # the random values fell into another rule; draw again
            context = json.dumps({"detection": det, "sensors": sen}, ensure_ascii=False)
            rows.append({
                "category": "situation_" + category,
                "tools": TOOLS,
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": rng.choice(prompts) + "\n" + context},
                    {"role": "assistant", "content": "", "tool_calls": calls},
                ],
            })
            made += 1
    rng.shuffle(rows)
    return rows


def write(rows, name):
    with open(OUT / name, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    # 30 per kind scored 23/64: the model mixed up the speed rules, so give it more examples.
    # 120 per kind scored 46/64; misses were too_close (red), dark (send_alert) and normal, so add more of those.
    train = make(120, TRAIN_PROMPTS, seed=1, extra={"too_close": 120, "dark": 120, "normal": 120})  # 1320
    test = make(8, TEST_PROMPTS, seed=2)     # 8 kinds x 8 = 64
    seen = {r["messages"][1]["content"] for r in train}
    assert not any(r["messages"][1]["content"] in seen for r in test), "test overlaps train"
    write(train, "situation_train.jsonl")
    write(test, "situation_test.jsonl")
    print(f"train {len(train)}, test {len(test)} -> {OUT}")
