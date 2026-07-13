"""Tests for input hardening added on top of the original behavior.

These target the failure modes most likely to silently corrupt data: malformed
timestamps (which break both conflict detection and the C1 reporting contract),
inverted intervals, timezone offsets, and unbounded series generation.
"""


def test_unpadded_hour_is_rejected_not_stored(client):
    # "T9:00:00" is not valid ISO. The old code stored it raw, which broke
    # lexicographic conflict comparison. It must now be a 422, never persisted.
    r = client.post("/bookings", json={
        "room_id": 3, "user": "Alice",
        "start_time": "2026-07-02T9:00:00",
        "end_time": "2026-07-02T10:00:00",
    })
    assert r.status_code == 422


def test_timezone_offset_is_rejected(client):
    # C1 requires naive local timestamps; an offset would poison reporting.
    r = client.post("/bookings", json={
        "room_id": 3, "user": "Alice",
        "start_time": "2026-07-02T09:00:00+02:00",
        "end_time": "2026-07-02T10:00:00+02:00",
    })
    assert r.status_code == 422


def test_end_before_start_is_rejected(client):
    r = client.post("/bookings", json={
        "room_id": 3, "user": "Alice",
        "start_time": "2026-07-02T10:00:00",
        "end_time": "2026-07-02T09:00:00",
    })
    assert r.status_code == 422


def test_zero_length_booking_is_rejected(client):
    r = client.post("/bookings", json={
        "room_id": 3, "user": "Alice",
        "start_time": "2026-07-02T09:00:00",
        "end_time": "2026-07-02T09:00:00",
    })
    assert r.status_code == 422


def test_microseconds_are_normalized(client):
    # Sub-second precision is normalized away so stored strings stay fixed-width.
    r = client.post("/bookings", json={
        "room_id": 3, "user": "Alice",
        "start_time": "2026-07-02T09:00:00.123456",
        "end_time": "2026-07-02T10:00:00.999999",
    })
    assert r.status_code == 201
    body = r.json()
    assert body["start_time"] == "2026-07-02T09:00:00"
    assert body["end_time"] == "2026-07-02T10:00:00"


def test_overly_long_series_is_rejected(client):
    # A repeat_until far in the future must not generate unbounded rows.
    r = client.post("/bookings/recurring", json={
        "room_id": 3, "user": "Team",
        "start_time": "2026-01-05T09:00:00",
        "end_time": "2026-01-05T10:00:00",
        "repeat_until": "3000-01-05T10:00:00",
    })
    assert r.status_code == 422


def test_cancel_unknown_series_is_404(client):
    r = client.delete("/bookings/series/999999999")
    assert r.status_code == 404


def test_list_excludes_cancelled_by_default(client):
    created = client.post("/bookings", json={
        "room_id": 3, "user": "Alice",
        "start_time": "2026-07-02T09:00:00",
        "end_time": "2026-07-02T10:00:00",
    }).json()
    client.delete(f"/bookings/{created['id']}")

    assert client.get("/bookings").json() == []
    assert len(client.get("/bookings", params={"include_cancelled": True}).json()) == 1
