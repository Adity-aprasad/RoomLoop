from pydantic import BaseModel, ConfigDict, field_validator, model_validator
from typing import List, Optional

from app.services.booking_service import parse_naive_iso, to_canonical


class RoomResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    capacity: int


class BookingBase(BaseModel):
    room_id: int
    user: str
    start_time: str  # naive ISO, e.g. "2026-07-02T09:00:00"
    end_time: str    # naive ISO

    @field_validator("start_time", "end_time")
    @classmethod
    def _normalize_timestamp(cls, v: str) -> str:
        # Reject offsets / malformed strings and normalize to the canonical
        # fixed-width form, so stored values compare correctly and honor C1.
        return to_canonical(parse_naive_iso(v))

    @model_validator(mode="after")
    def _end_after_start(self) -> "BookingBase":
        if parse_naive_iso(self.end_time) <= parse_naive_iso(self.start_time):
            raise ValueError("end_time must be after start_time")
        return self


class BookingCreate(BookingBase):
    pass


class BookingResponse(BookingBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    series_id: Optional[int] = None
    status: str


class SkippedBooking(BaseModel):
    start_time: str
    end_time: str
    reason: str


class RecurringBookingCreate(BookingBase):
    repeat_until: str  # naive ISO (only the date component drives repetition)

    @field_validator("repeat_until")
    @classmethod
    def _normalize_repeat_until(cls, v: str) -> str:
        return to_canonical(parse_naive_iso(v, "repeat_until"))


class RecurringBookingResponse(BaseModel):
    series_id: Optional[int] = None
    created: List[BookingResponse]
    skipped: List[SkippedBooking]
