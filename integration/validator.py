def validate_call(call):
    if not isinstance(call, dict):
        return False, "Invalid call format"

    name = call.get("name")
    args = call.get("arguments")

    if not isinstance(args, dict):
        return False, "Invalid arguments"

    if name in ("get_detection", "read_sensors"):
        valid = args == {}

    elif name == "set_fan":
        speed = args.get("speed")
        valid = (
            set(args) == {"speed"}
            and type(speed) is int
            and 0 <= speed <= 100
        )

    elif name == "set_alert":
        valid = (
            set(args) == {"level"}
            and args.get("level") in (
                "green", "yellow", "red"
            )
        )

    elif name == "set_mode":
        valid = (
            set(args) == {"mode"}
            and args.get("mode") in (
                "normal", "inspection", "visitor"
            )
        )

    elif name == "send_alert":
        message = args.get("message")
        valid = (
            set(args) == {"message"}
            and isinstance(message, str)
            and bool(message.strip())
        )

    else:
        return False, "Unknown function"

    return valid, "OK" if valid else "Invalid arguments"


def validate_calls(calls):
    if not isinstance(calls, list) or not calls:
        return False, "No valid function calls"

    for call in calls:
        valid, reason = validate_call(call)
        if not valid:
            return False, reason

    return True, "OK"
