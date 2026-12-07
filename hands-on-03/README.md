# NetPulse

A small modular FastAPI application for registering devices and recording offline-transition alerts. Devices and alerts are stored in a local SQLite database and survive application restarts. The app does not ping real devices.

## Project flow

```mermaid
flowchart LR
  Client[Swagger or API client] --> Routes[FastAPI routes]
  Routes --> Service[Device service]
  Service --> Repository[SQLAlchemy repository]
  Repository --> Database[SQLite database]
  Service -->|online to offline| Event[Offline alert hook]
  Event --> Repository
  Routes -->|existing device| Probe[Simulated async probe]
```

1. FastAPI validates incoming device and status data and passes it to a route.
2. The route calls the service, which applies business rules and uses the repository to read or update devices.
3. When an existing device changes from online to offline, the service calls the event hook to save one alert. Registering an offline device or repeating an offline update does not create an alert.
4. The summary is calculated from stored devices. A probe checks that the device exists, then simulates a short I/O wait without changing its status or alerts.
5. Central exception handlers return 409 for duplicate IDs and 404 for missing IDs; FastAPI returns 422 for invalid input.

Each device or alert request gets a SQLAlchemy session and repository implementing the existing repository protocol. The session commits once before a successful response, or rolls back on error, so a status change and its alert are saved together. The original in-memory repository remains available for isolated service tests.

## API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/devices` | Register a device (201; duplicate ID: 409). |
| GET | `/devices` | List registered devices. |
| GET | `/devices/summary` | Count online and offline devices and list unique types. |
| GET | `/devices/{device_id}` | Retrieve a device (404 if missing). |
| PATCH | `/devices/{device_id}/status` | Update a device status (404 if missing). |
| GET | `/devices/{device_id}/probe` | Run a simulated probe (404 if missing). |
| GET | `/alerts` | List recorded offline alerts. |
| GET | `/health` | Return `{"status": "ok"}`. |

## Setup and start

From the project root, create and activate a virtual environment, then install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

In VS Code, select `.venv` using **Python: Select Interpreter**. Open http://127.0.0.1:8000/docs for Swagger or http://127.0.0.1:8000/openapi.json for the generated contract. FastAPI builds this OpenAPI document from the routes, response declarations, and Pydantic models.

## Swagger walkthrough

Use **Try it out** on `POST /devices`, choosing a new ID if the database already contains `RTR-101`:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

Expect 201. In `PATCH /devices/{device_id}/status`, enter `RTR-101` and submit `{"status": "offline"}` twice; each response is 200. `GET /alerts` then contains one new alert for this transition. Registering the same ID again returns 409. Restarting the server preserves the data.

Register a second device with `device_id` `SW-102`, `device_type` `switch`, and `ip_address` `192.168.10.2`. `GET /devices/summary` reports the total, online and offline counts, and sorted unique device types. `GET /devices/RTR-101/probe` waits briefly and returns a deterministic simulated result without contacting a device or changing its status or alerts. Unknown IDs return 404 and invalid inputs return 422.

Run the asynchronous waiting demonstration from the project root:

```bash
python -m examples.async_probe_demo
```

The demonstration runs three simulated probes sequentially and then concurrently, printing both result lists and elapsed times.

Run the standalone CRUD demonstration to see create, read, update and delete against a temporary SQLite database:

```bash
python -m examples.sqlite_crud_demo
```

This demonstration never touches the application's database; there is no public delete endpoint.

## Tests

```bash
python -m pytest -q
```

Tests use fresh in-memory repositories or temporary SQLite files, never the application's database. Invalid fields and IPv4 addresses produce HTTP 422; missing devices produce 404.

## Architecture

- Routes receive requests; FastAPI validates input and central exception handlers translate service errors into HTTP responses.
- The service enforces duplicate and missing-device rules, summarizes the fleet, and detects online-to-offline transitions.
- The SQLAlchemy repository converts device and alert rows to the same domain models used by the service and event hook. The database dependency owns commit, rollback and session cleanup.
- The event hook creates a UTC-stamped offline alert through the repository.
- The async probe simulates an I/O wait without accessing a real device.

These modules run together as one deployable modular monolith. The database file `netpulse.db` is created in the project root and ignored by Git; do not delete it unless its data is disposable. Tables are created at startup for this lab, without migrations.

## Python runtime

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports asynchronous endpoints such as the simulated probe, while the older WSGI interface is synchronous. Database routes use synchronous functions so FastAPI runs their SQLAlchemy work in a thread pool; the async probe also offloads its database lookup before awaiting the simulation.