# NetPulse

A small modular FastAPI application for registering devices and recording offline-transition alerts. It does not ping devices or use a database. All data is held in memory and disappears when the process restarts.

## Setup and start

From the project root, create and activate a virtual environment, then install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

In VS Code, select `.venv` using **Python: Select Interpreter**. Open http://127.0.0.1:8000/docs for Swagger or http://127.0.0.1:8000/openapi.json for the generated contract. FastAPI builds this OpenAPI document from the routes, response declarations, and Pydantic models.

## Swagger walkthrough

Restart the server for a clean in-memory state, then use **Try it out** on `POST /devices`:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect 201. In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status": "offline"}` twice; each response is 200. `GET /alerts` then returns exactly one alert. Registering the same ID again returns 409. If the ID already exists, restart the server or use another ID.

## Tests

```bash
python -m pytest -q
```

Each service test uses a fresh repository. Invalid fields and IPv4 addresses produce HTTP 422; missing devices produce 404.

## Architecture

- Routes validate requests and translate service errors into HTTP responses.
- The service enforces duplicate and missing-device rules and detects online-to-offline transitions.
- The repository owns the device dictionary and alert list, returning copies to callers.
- The event hook creates a UTC-stamped offline alert through the repository.

These modules run together as one deployable modular monolith. A future database repository can implement the same repository methods and be injected into the service without changing its business rules; persistent storage would also need appropriate transaction and concurrency handling.