import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.main import app
from app.database import Base, get_db
from app.models import Room, Booking

SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="session", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    # Seed rooms based on Section 7, case 5 (IDs 3, 4, 9, 17)
    rooms_data = [
        {"id": 3, "name": "Room A", "capacity": 10},
        {"id": 4, "name": "Room B", "capacity": 5},
        {"id": 9, "name": "Room C", "capacity": 20},
        {"id": 17, "name": "Room D", "capacity": 8}
    ]
    for r_data in rooms_data:
        # Avoid duplicate seed if ran multiple times somehow
        if not db.query(Room).filter(Room.id == r_data["id"]).first():
            db.add(Room(**r_data))
    db.commit()
    yield
    db.close()
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test.db"):
        os.remove("./test.db")

@pytest.fixture
def db_session():
    db = TestingSessionLocal()
    # clean up bookings before each test
    db.query(Booking).delete()
    db.commit()
    yield db
    db.close()

@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
