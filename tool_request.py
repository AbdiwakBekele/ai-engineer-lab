import os
from ollama import Client
from availability import find_slots

response = Client(host="http://localhost:11434", timeout=120.0).chat(
    model=os.getenv("OLLAMA_MODEL", "qwen3:4b"),
    messages=[
        {"role": "system", "content": "Use find_slots for availability. Ask for missing service/date. Never claim a booking."},
        {"role": "user", "content": "Find cleaning slots on 2027-01-05."},
    ],
    tools=[find_slots],
    stream=False,
)
print(response.message)
