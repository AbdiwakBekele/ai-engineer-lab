from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict

class SlotQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: Literal["cleaning", "examination"]
    preferred_date: date

SLOTS = [
    {"id": "S1", "service": "cleaning", "dentist": "A", "date": "2027-01-05", "start": "10:00", "end": "10:30", "booked": False},
    {"id": "S2", "service": "cleaning", "dentist": "A", "date": "2027-01-05", "start": "10:30", "end": "11:00", "booked": True},
    {"id": "S3", "service": "examination", "dentist": "B", "date": "2027-01-05", "start": "11:00", "end": "11:30", "booked": False},
    {"id": "S4", "service": "cleaning", "dentist": "A", "date": "2027-01-06", "start": "09:00", "end": "09:30", "booked": False},
]

def find_slots(service: str, preferred_date: str) -> list[dict]:
    """Find free slots for cleaning or examination on an exact YYYY-MM-DD date.
    Read-only. Does not book, diagnose, or return prices.
    """
    query = SlotQuery(service=service, preferred_date=preferred_date)
    return [
        dict(slot) for slot in SLOTS
        if slot["service"] == query.service
        and slot["date"] == query.preferred_date.isoformat()
        and not slot["booked"]
    ]

if __name__ == "__main__":
    print(find_slots("cleaning", "2027-01-05"))
    print(find_slots("cleaning", "2027-01-07"))
