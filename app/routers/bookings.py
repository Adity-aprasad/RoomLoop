from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import time

from app.database import get_db
from app.models import Booking, Room
from app.schemas import BookingCreate, BookingResponse, RecurringBookingCreate, RecurringBookingResponse, SkippedBooking
from app.services.booking_service import check_conflict, generate_weekly_instances, to_canonical

router = APIRouter(
    prefix="/bookings",
    tags=["bookings"]
)


def _overlaps(a_start: str, a_end: str, b_start: str, b_end: str) -> bool:
    # Half-open overlap on canonical fixed-width strings (R4: back-to-back is fine).
    return a_start < b_end and a_end > b_start


@router.get("", response_model=List[BookingResponse])
def list_bookings(
    room_id: Optional[int] = None,
    from_time: Optional[str] = None,
    to_time: Optional[str] = None,
    include_cancelled: bool = False,
    db: Session = Depends(get_db)
):
    query = db.query(Booking)
    if room_id is not None:
        query = query.filter(Booking.room_id == room_id)
    if not include_cancelled:
        query = query.filter(Booking.status == "active")
    if from_time is not None:
        query = query.filter(Booking.start_time >= from_time)
    if to_time is not None:
        query = query.filter(Booking.start_time <= to_time)
    return query.all()

@router.post("", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
def create_booking(booking: BookingCreate, db: Session = Depends(get_db)):
    room = db.query(Room).filter(Room.id == booking.room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    if check_conflict(db, booking.room_id, booking.start_time, booking.end_time):
        raise HTTPException(status_code=409, detail="Time slot conflicts with an existing booking")

    db_booking = Booking(
        room_id=booking.room_id,
        user=booking.user,
        start_time=booking.start_time,
        end_time=booking.end_time
    )
    db.add(db_booking)
    db.commit()
    db.refresh(db_booking)
    return db_booking

@router.post("/recurring", response_model=RecurringBookingResponse, status_code=status.HTTP_201_CREATED)
def create_recurring_booking(booking: RecurringBookingCreate, db: Session = Depends(get_db)):
    room = db.query(Room).filter(Room.id == booking.room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    try:
        instances = generate_weekly_instances(booking.start_time, booking.end_time, booking.repeat_until)
    except ValueError as e:
        # Bad recurrence rule (e.g. series too long) -> client error, not a 500.
        raise HTTPException(status_code=422, detail=str(e))

    # Series IDs are minted from a millisecond clock. This is a deliberate
    # shortcut (see DECISIONS.md); a dedicated series table is the real fix.
    series_id = int(time.time() * 1000)

    to_create = []
    skipped = []

    for start, end in instances:
        conflict = check_conflict(db, booking.room_id, start, end)
        if conflict:
            skipped.append(SkippedBooking(start_time=start, end_time=end, reason=f"conflict with booking #{conflict.id}"))
            continue
        # Also guard against instances within this same series overlapping each
        # other (possible when a single occurrence is longer than a week); those
        # are not yet in the DB, so check_conflict can't see them.
        if any(_overlaps(start, end, b.start_time, b.end_time) for b in to_create):
            skipped.append(SkippedBooking(start_time=start, end_time=end, reason="conflict with an earlier instance in this series"))
            continue
        to_create.append(Booking(
            room_id=booking.room_id,
            user=booking.user,
            start_time=start,
            end_time=end,
            series_id=series_id
        ))

    # "All-or-nothing" for the valid instances: one transaction, so a DB failure
    # writes nothing (R1). Conflicting instances were already skipped (R2).
    if to_create:
        try:
            db.add_all(to_create)
            db.commit()
            for b in to_create:
                db.refresh(b)
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Failed to save bookings to database")

    return RecurringBookingResponse(
        series_id=series_id if to_create else None,
        created=[BookingResponse.model_validate(b) for b in to_create],
        skipped=skipped
    )

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_booking(id: int, db: Session = Depends(get_db)):
    booking = db.query(Booking).filter(Booking.id == id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    booking.status = "cancelled"
    db.commit()
    return

@router.delete("/series/{series_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_series(series_id: int, db: Session = Depends(get_db)):
    # Distinguish "unknown series" (404) from "series exists but nothing left to
    # cancel" (204, a no-op success).
    exists = db.query(Booking).filter(Booking.series_id == series_id).first()
    if not exists:
        raise HTTPException(status_code=404, detail="Series not found")

    # NOTE: `now` is server-local naive time compared against wall-clock strings
    # that may originate in either office (Berlin/Denver). With no per-room
    # timezone this cutoff is inherently approximate near "now" -- see DECISIONS.md.
    now = to_canonical(datetime.now())

    future_bookings = db.query(Booking).filter(
        Booking.series_id == series_id,
        Booking.status == 'active',
        Booking.start_time > now
    ).all()

    for b in future_bookings:
        b.status = "cancelled"

    db.commit()
    return
