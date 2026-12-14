"""Score a running llama-server on situation_test.jsonl (or --data FILE) (exact match of calls).

Same scoring as the existing evaluate_jetson.py: a sample passes when the set of
predicted calls (name + arguments) equals the expected set.

    python3 llm/eval/eval_situation.py [--url http://127.0.0.1:8081] [--out result.json]
"""

import argparse
import json
import time
import urllib.request
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "dataset/situation_test.jsonl"


def normalize(calls):
    return Counter(json.dumps(c, sort_keys=True, ensure_ascii=False) for c in calls)


def predict(url, sample):
    payload = {
        "messages": sample["messages"][:-1],
        "tools": sample["tools"],
        "temperature": 0,
        "max_tokens": 256,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(url + "/v1/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as res:
        message = json.load(res)["choices"][0]["message"]
    latency = time.perf_counter() - start
    calls = []
    for item in message.get("tool_calls") or []:
        args = item["function"]["arguments"]
        calls.append({"name": item["function"]["name"],
                      "arguments": json.loads(args) if isinstance(args, str) else args})
    return calls, latency


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8081")
    parser.add_argument("--out")
    parser.add_argument("--data", default=str(DATA), help="any jsonl in the same format")
    args = parser.parse_args()

    rows = [json.loads(line) for line in Path(args.data).read_text(encoding="utf-8").splitlines() if line]
    results, by_cat = [], {}
    for sample in rows:
        expected = [c["function"] for c in sample["messages"][-1]["tool_calls"]]
        predicted, latency = predict(args.url, sample)
        ok = normalize(expected) == normalize(predicted)
        results.append({"category": sample["category"], "expected": expected,
                        "predicted": predicted, "correct": ok, "latency": latency})
        hit, total = by_cat.get(sample["category"], (0, 0))
        by_cat[sample["category"]] = (hit + ok, total + 1)

    correct = sum(r["correct"] for r in results)
    for cat, (hit, total) in sorted(by_cat.items()):
        print(f"{cat:28s} {hit}/{total}")
    print(f"TOTAL {correct}/{len(results)} = {correct / len(results) * 100:.1f}%, "
          f"avg {sum(r['latency'] for r in results) / len(results):.2f}s")
    if args.out:
        Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
