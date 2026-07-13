from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import Room
from app.schemas import RoomResponse

router = APIRouter(
    prefix="/rooms",
    tags=["rooms"]
)

@router.get("", response_model=List[RoomResponse])
def get_rooms(db: Session = Depends(get_db)):
    """
    Returns the list of rooms.
    The response shape matches exactly what the legacy dashboard expects.
    """
    rooms = db.query(Room).all()
    return rooms
