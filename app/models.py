from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime, timezone
from app.database import Base

class Room(Base):
    __tablename__ = "rooms"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    capacity = Column(Integer)

class Booking(Base):
    __tablename__ = "bookings"
    
    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, index=True)
    user = Column(String)
    start_time = Column(String) # naive ISO, e.g. "2026-07-02T09:00:00"
    end_time = Column(String)   # naive ISO
    series_id = Column(Integer, index=True, nullable=True)
    status = Column(String, default="active") # "active" | "cancelled"
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
