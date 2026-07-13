import pytest

def test_single_booking(client):
    response = client.post("/bookings", json={
        "room_id": 3,
        "user": "Alice",
        "start_time": "2026-07-02T09:00:00",
        "end_time": "2026-07-02T10:00:00"
    })
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "active"
    assert data["id"] is not None

def test_back_to_back_non_conflict(client):
    client.post("/bookings", json={
        "room_id": 3,
        "user": "Alice",
        "start_time": "2026-07-02T09:00:00",
        "end_time": "2026-07-02T10:00:00"
    })
    
    # This should succeed since end_time == start_time
    response = client.post("/bookings", json={
        "room_id": 3,
        "user": "Bob",
        "start_time": "2026-07-02T10:00:00",
        "end_time": "2026-07-02T11:00:00"
    })
    assert response.status_code == 201

def test_dst_crossing_recurring_series(client):
    # US DST ends first Sunday in November. Span Oct to Nov.
    response = client.post("/bookings/recurring", json={
        "room_id": 4,
        "user": "Denver Team",
        "start_time": "2026-10-21T09:00:00",
        "end_time": "2026-10-21T10:00:00",
        "repeat_until": "2026-11-18T10:00:00"
    })
    
    assert response.status_code == 201
    data = response.json()
    created = data["created"]
    assert len(created) == 5 # Oct 21, 28, Nov 4, 11, 18
    
    # Assert every instance starts at exactly 09:00:00 wall-clock time
    # Proves the DST bug (offsetting by fixed hours) is resolved
    for b in created:
        assert b["start_time"].endswith("T09:00:00")
        assert b["end_time"].endswith("T10:00:00")

def test_partial_conflict_recurring(client):
    # Pre-seed one conflict on Nov 4
    client.post("/bookings", json={
        "room_id": 9,
        "user": "Boss",
        "start_time": "2026-11-04T09:30:00",
        "end_time": "2026-11-04T10:30:00"
    })
    
    response = client.post("/bookings/recurring", json={
        "room_id": 9,
        "user": "Team",
        "start_time": "2026-10-21T09:00:00",
        "end_time": "2026-10-21T10:00:00",
        "repeat_until": "2026-11-18T10:00:00"
    })
    
    assert response.status_code == 201
    data = response.json()
    
    assert len(data["created"]) == 4
    assert len(data["skipped"]) == 1
    assert data["skipped"][0]["start_time"] == "2026-11-04T09:00:00"

def test_all_instances_conflict(client):
    # Block the only instance
    client.post("/bookings", json={
        "room_id": 17,
        "user": "Boss",
        "start_time": "2026-10-21T08:00:00",
        "end_time": "2026-10-21T12:00:00"
    })
    
    response = client.post("/bookings/recurring", json={
        "room_id": 17,
        "user": "Team",
        "start_time": "2026-10-21T09:00:00",
        "end_time": "2026-10-21T10:00:00",
        "repeat_until": "2026-10-21T10:00:00" # Just 1 instance
    })
    
    assert response.status_code == 201
    data = response.json()
    assert len(data["created"]) == 0
    assert len(data["skipped"]) == 1

def test_cancel_series(client):
    response_future = client.post("/bookings/recurring", json={
        "room_id": 3,
        "user": "Team Future",
        "start_time": "3000-01-01T09:00:00",
        "end_time": "3000-01-01T10:00:00",
        "repeat_until": "3000-01-15T10:00:00"
    })
    future_series_id = response_future.json()["series_id"]
    
    response_past = client.post("/bookings/recurring", json={
        "room_id": 4,
        "user": "Team Past",
        "start_time": "2000-01-01T09:00:00",
        "end_time": "2000-01-01T10:00:00",
        "repeat_until": "2000-01-15T10:00:00"
    })
    past_series_id = response_past.json()["series_id"]
    
    # Cancel both
    client.delete(f"/bookings/series/{future_series_id}")
    client.delete(f"/bookings/series/{past_series_id}")
    
    # Check status
    bookings = client.get("/bookings").json()
    
    for b in bookings:
        if b["series_id"] == future_series_id:
            assert b["status"] == "cancelled"
        if b["series_id"] == past_series_id:
            assert b["status"] == "active"
