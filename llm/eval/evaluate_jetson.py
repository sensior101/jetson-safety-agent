import json
import time
import urllib.request
from pathlib import Path
from collections import Counter

BASE = Path.home() / "hyungkyu/evaluation"
RESULT_DIR = BASE / "jetson_results"
RESULT_DIR.mkdir(exist_ok=True)

URL = "http://127.0.0.1:8081/v1/chat/completions"

def normalize(calls):
    return Counter(
        json.dumps(c, sort_keys=True, ensure_ascii=False)
        for c in calls
    )

def predict(sample):
    payload = {
        "messages": sample["messages"][:-1],
        "tools": sample["tools"],
        "temperature": 0,
        "max_tokens": 256,
        "chat_template_kwargs": {
            "enable_thinking": False
        }
    }

    req = urllib.request.Request(
        URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )

    start = time.perf_counter()

    with urllib.request.urlopen(req, timeout=120) as res:
        response = json.loads(res.read())

    latency = time.perf_counter() - start

    message = response["choices"][0]["message"]
    calls = []

    for item in message.get("tool_calls") or []:
        func = item["function"]
        args = func["arguments"]

        if isinstance(args, str):
            args = json.loads(args)

        calls.append({
            "name": func["name"],
            "arguments": args
        })

    return calls, latency, response.get("timings", {})

def evaluate(filename, output_name, limit=None):
    with open(BASE / filename, encoding="utf-8") as f:
        data = [json.loads(line) for line in f if line.strip()]

    if limit is not None:
        data = data[:limit]

    results = []

    for i, sample in enumerate(data, 1):
        expected = [
            c["function"]
            for c in sample["messages"][-1]["tool_calls"]
        ]

        predicted, latency, timings = predict(sample)
        correct = normalize(expected) == normalize(predicted)

        results.append({
            "category": sample["category"],
            "expected": expected,
            "predicted": predicted,
            "correct": correct,
            "latency": latency,
            "timings": timings
        })

        print(
            f"[{i}/{len(data)}] "
            f"{'PASS' if correct else 'FAIL'} "
            f"| {latency:.3f} sec",
            flush=True
        )

    total = len(results)
    correct = sum(r["correct"] for r in results)

    summary = {
        "total": total,
        "correct": correct,
        "accuracy": correct / total * 100,
        "avg_latency": sum(
            r["latency"] for r in results
        ) / total,
        "results": results
    }

    with open(RESULT_DIR / output_name, "w",
              encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("\n===== Evaluation Result =====")
    print("Correct:", correct, "/", total)
    print("Accuracy:", summary["accuracy"], "%")
    print("Average Latency:", summary["avg_latency"], "sec")

    return summary

if __name__ == "__main__":
    import sys

    if "--smoke" in sys.argv:
        evaluate("test_final.jsonl", "smoke_final.json", 3)
        evaluate("test_multi_stage2.jsonl", "smoke_multi.json", 3)
    else:
        a = evaluate("test_final.jsonl", "jetson_final.json")
        b = evaluate("test_multi_stage2.jsonl", "jetson_multi.json")

        total = a["total"] + b["total"]
        correct = a["correct"] + b["correct"]

        print("\n===== Total Result =====")
        print("Correct:", correct, "/", total)
        print("Accuracy:", correct / total * 100, "%")
        print("Saved:", RESULT_DIR)
