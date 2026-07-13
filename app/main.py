from fastapi import FastAPI
from app.routers import rooms, bookings
from app.database import engine, Base, SessionLocal
from app.seed import seed_rooms

# Create the database tables
Base.metadata.create_all(bind=engine)

# Seed the room inventory so the booking endpoints are usable on a fresh DB.
_db = SessionLocal()
try:
    seed_rooms(_db)
finally:
    _db.close()

app = FastAPI(title="RoomLoop Booking Service")

app.include_router(rooms.router)
app.include_router(bookings.router)

@app.get("/")
def read_root():
    return {"message": "Welcome to RoomLoop Booking Service"}
