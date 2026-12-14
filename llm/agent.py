import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent

API_URL = "http://127.0.0.1:8081/v1/chat/completions"

TOOLS = json.loads(
    (BASE / "functions.json").read_text(encoding="utf-8")
)

SYSTEM_PROMPT = (
    BASE / "system_prompt.txt"
).read_text(encoding="utf-8")


def call_llm(user_input, detection=None, sensors=None):

    content = user_input

    if detection is not None or sensors is not None:
        context = {}

        if detection is not None:
            context["detection"] = detection

        if sensors is not None:
            context["sensors"] = sensors

        content += "\n" + json.dumps(
            context, ensure_ascii=False
        )

    payload = {
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": content
            }
        ],
        "tools": TOOLS,
        "temperature": 0,
        "max_tokens": 256,
        "chat_template_kwargs": {
            "enable_thinking": False
        }
    }

    request = Request(
        API_URL,
        data=json.dumps(
            payload, ensure_ascii=False
        ).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    start = time.perf_counter()

    with urlopen(request, timeout=30) as response:
        result = json.load(response)

    latency = time.perf_counter() - start

    choice = result["choices"][0]
    message = choice["message"]
    calls = []

    if choice.get("finish_reason") != "tool_calls":
        raise RuntimeError("No complete tool call")

    for call in message.get("tool_calls", []):
        function = call["function"]
        arguments = function["arguments"]

        if isinstance(arguments, str):
            arguments = json.loads(arguments)

        if not isinstance(arguments, dict):
            raise ValueError("Invalid arguments")

        calls.append({
            "name": function["name"],
            "arguments": arguments
        })

    if not calls:
        raise RuntimeError("Empty tool calls")

    return {
        "tool_calls": calls,
        "latency": latency
    }


if __name__ == "__main__":
    result = call_llm(
        "팬 속도를 0%로 설정하고 "
        "위험거리 접근이라는 알림을 보내줘."
    )

    print(json.dumps(
        result,
        ensure_ascii=False,
        indent=2
    ))
