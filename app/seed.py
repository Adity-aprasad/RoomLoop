"""Seed the room inventory.

The booking endpoints 404 until rooms exist, so a fresh clone needs this to be
usable. Room IDs are intentionally sparse (matching the C2 dashboard sample) to
prove GET /rooms returns real records rather than a 1..N range (R5 vs C2).
"""
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Room

# Mirrors the C2 sample response shape exactly: id, name, capacity.
SEED_ROOMS = [
    {"id": 3, "name": "Aurora", "capacity": 8},
    {"id": 4, "name": "Basalt", "capacity": 4},
    {"id": 9, "name": "Cinder", "capacity": 12},
    {"id": 17, "name": "Dune", "capacity": 6},
]


def seed_rooms(db: Session) -> None:
    """Insert the seed rooms if they aren't already present. Idempotent."""
    for row in SEED_ROOMS:
        if not db.query(Room).filter(Room.id == row["id"]).first():
            db.add(Room(**row))
    db.commit()


if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed_rooms(db)
        print(f"Seeded {len(SEED_ROOMS)} rooms.")
    finally:
        db.close()
