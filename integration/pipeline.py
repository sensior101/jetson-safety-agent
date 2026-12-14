from llm.agent import call_llm
from integration.validator import validate_calls
from integration.safety_guard import SafetyGuard

guard = SafetyGuard()


def process(user_input, detection, sensors):
    try:
        result = call_llm(
            user_input, detection, sensors
        )

        calls = result["tool_calls"]
        valid, reason = validate_calls(calls)

        if not valid:
            final_calls = guard.stop(reason)
        else:
            final_calls = guard.check(
                calls, detection, sensors
            )

        return {
            "llm_calls": calls,
            "validated": valid,
            "final_calls": final_calls,
            "latency": result["latency"]
        }

    except Exception as e:
        return {
            "llm_calls": [],
            "validated": False,
            "final_calls": guard.stop("LLM 또는 통신 오류"),
            "error": str(e)
        }
