import json
import os

from ollama import Client
from pydantic import ValidationError

from availability import find_slots

# The only tools the model may request, by name. Anything else is refused.
TOOLS = {"find_slots": find_slots}

SYSTEM = """You draft replies to customers of a fictional dental office.
Reference clock: 2027-01-02 09:00 Africa/Nairobi.
Use find_slots for availability; pass service and an exact YYYY-MM-DD date.
If the service or date is missing or unsupported, ask for it instead of guessing.
Only mention slots that find_slots returned. Never claim a booking was made.
After find_slots returns, write a short, friendly reply addressed to the customer:
- If free slots were found, list every one with its start-end time and dentist,
  then ask which slot they would like. Do not ask them to suggest a time.
- If none were found, say so for that date and invite them to choose another date.
Do not mention slot IDs, tools, or the word "unbooked"."""


def _client() -> Client:
    return Client(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"), timeout=180.0)


def _clean(text: str | None) -> str:
    """Drop any reasoning qwen3 leaks into the reply even with think=False."""
    text = text or ""
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    return text.strip()


def _run_tool(name: str, arguments: dict) -> dict:
    """Run one requested tool after checking it is allowed. Errors are returned, not raised."""
    if name not in TOOLS:
        return {"ok": False, "error": f"Unknown tool: {name}"}
    try:
        return {"ok": True, "slots": TOOLS[name](**arguments)}
    except ValidationError as exc:
        # Pydantic explains which argument was wrong, e.g. a bad service or date.
        return {"ok": False, "error": "; ".join(e["msg"] for e in exc.errors())}
    except TypeError as exc:
        # Missing or unexpected argument names.
        return {"ok": False, "error": str(exc)}


def check_availability(message: str) -> dict:
    """Ask the model, run any find_slots request, then ask the model for a reply.

    Returns every step so the screen can show what happened:
    {"tool_calls": [{"name", "arguments", "result"}], "reply": str}
    """
    model = os.getenv("OLLAMA_MODEL", "qwen3:4b")
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": message},
    ]

    # Round 1: the model may answer directly or request find_slots.
    first = _client().chat(
        model=model, messages=messages, tools=[find_slots],
        think=False, options={"temperature": 0}, stream=False,
    )
    calls = first.message.tool_calls or []
    if not calls:
        return {"tool_calls": [], "reply": _clean(first.message.content)}

    # Our code, not the model, runs each requested tool.
    messages.append(first.message)
    steps = []
    for call in calls:
        name, arguments = call.function.name, dict(call.function.arguments)
        result = _run_tool(name, arguments)
        steps.append({"name": name, "arguments": arguments, "result": result})
        messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result)})

    # Round 2: no tools offered, so the model must write its answer from the results.
    second = _client().chat(
        model=model, messages=messages,
        think=False, options={"temperature": 0}, stream=False,
    )
    return {"tool_calls": steps, "reply": _clean(second.message.content)}


if __name__ == "__main__":
    print(json.dumps(check_availability(input("Message: ")), indent=2))
