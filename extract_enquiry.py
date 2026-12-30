import json
import os
from datetime import date
from typing import Literal
from ollama import Client
from pydantic import BaseModel, ConfigDict, Field

# The form the model must fill in. Pydantic checks every field.
class Enquiry(BaseModel):
    # Reject any field that is not listed below.
    model_config = ConfigDict(extra="forbid")
    # Only these two services are allowed. None means unknown.
    service: Literal["cleaning", "examination"] | None
    # Must be a real calendar date. None means unknown.
    preferred_date: date | None
    # What the customer still needs to tell us (10 items at most).
    missing_details: list[str] = Field(max_length=10)
    # A suggested reply. A person should check it before sending.
    draft_reply: str = Field(min_length=1, max_length=1000)

# Turn a customer message into a checked Enquiry.
def extract(message: str) -> Enquiry:
    # Stop early if the message is blank or too long.
    if not message.strip() or len(message) > 3000:
        raise ValueError("Use a message between 1 and 3000 characters")
    # Describe the form as JSON Schema, so the model knows its shape.
    schema = Enquiry.model_json_schema()
    # The rules for the model, with the schema added at the end.
    instruction = """Extract an enquiry for a fictional dental office.
Reference clock: 2027-01-02 09:00 Africa/Nairobi.
Services are cleaning and examination. Use null for unknown/unsupported facts.
List missing service or preferred_date. Ask a short follow-up when needed.
You cannot see the calendar. In draft_reply, never say a time is available or
unavailable: only restate what the customer asked for and say staff will confirm.
Do not ask for a time of day: staff will offer the free times.
Do not invent prices or a booking.
Return only JSON matching this schema: """ + json.dumps(schema)
    # Send the rules and the message to the local Ollama model.
    result = Client(
        host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
        timeout=120.0,
    ).chat(
        model=os.getenv("OLLAMA_MODEL", "qwen3:4b"),
        messages=[
            {"role": "system", "content": instruction},
            {"role": "user", "content": message},
        ],
        # Force the reply to be JSON in the shape of our form.
        format=schema,
        # Skip the hidden thinking, which is too slow on this computer.
        think=False,
        # 0 = least random, so replies are more consistent.
        options={"temperature": 0},
        stream=False,
    )
    # Check the model's JSON. This raises an error if a field is invalid.
    checked = Enquiry.model_validate_json(result.message.content or "")
    # Reject past dates. This fixed date is only for the exercise.
    if checked.preferred_date and checked.preferred_date < date(2027, 1, 2):
        raise ValueError("Date is before the fictional test clock")
    # Work out what is missing ourselves instead of trusting the model.
    missing = []
    if checked.service is None:
        missing.append("service")
    if checked.preferred_date is None:
        missing.append("preferred_date")
    # Return a copy that uses our own missing list.
    return checked.model_copy(update={"missing_details": missing})

# Runs only when you start this file directly.
if __name__ == "__main__":
    try:
        print(extract(input("Enquiry: ")).model_dump_json(indent=2))
    # Show any problem as a short message instead of a long traceback.
    except Exception as exc:
        print(f"Not accepted: {type(exc).__name__}: {exc}")
