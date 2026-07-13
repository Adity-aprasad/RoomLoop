# RoomLoop Booking Service

A REST API backend for the RoomLoop meeting room booking service.

**Why a REST API (not a CLI):** other internal tools already consume this
service over HTTP (the facilities dashboard hits `GET /rooms`, the nightly
reporting job reads booking timestamps), so an HTTP API drops straight into the
existing integration surface. FastAPI also gives interactive Swagger docs for free.

## Prerequisites
- Python 3.10+

## Setup & Run

1. **Clone/Navigate to the project directory**
2. **Create a virtual environment:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Run the server:**
   ```bash
   uvicorn app.main:app --reload
   ```
   The API will be available at `http://127.0.0.1:8000`.
   Interactive API documentation (Swagger UI) is available at `http://127.0.0.1:8000/docs`.

   The room inventory (sparse IDs 3/4/9/17, matching the C2 dashboard sample) is
   seeded automatically on startup, so the booking endpoints work immediately.
   You can also seed manually with `python -m app.seed`.

## Endpoints

| Method | Path | Purpose |
| ------ | ---- | ------- |
| `GET`    | `/rooms` | List rooms (exact C2 shape: `id`, `name`, `capacity`). |
| `POST`   | `/bookings` | Create a single booking. `409` on conflict, `422` on bad input. |
| `POST`   | `/bookings/recurring` | Create a weekly series up front; conflicting instances are skipped and reported. |
| `DELETE` | `/bookings/{id}` | Cancel one booking (soft-delete). |
| `DELETE` | `/bookings/series/{series_id}` | Cancel all *future* instances of a series; past ones stay intact. |
| `GET`    | `/bookings` | List active bookings (`?include_cancelled=true` to see cancelled). |

Timestamps are naive local ISO strings (`2026-07-02T09:00:00`, no offset) per
constraint C1; values with a timezone offset or a non-ISO shape are rejected `422`.

## Testing

Run the test suite using pytest:
```bash
pytest -v
```

Tests cover the behavior most at risk of being wrong: DST-crossing recurring
series (wall-clock preserved), back-to-back non-conflicts, partial-conflict
skipping, series cancellation horizon, and input hardening (malformed/offset
timestamps, inverted intervals, oversized series).
