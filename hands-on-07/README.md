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
| GET | `/devices` | List devices with optional status, type, name search and pagination. |
| GET | `/devices/summary` | Count online and offline devices and list unique types. |
| GET | `/devices/{device_id}` | Retrieve a device (404 if missing). |
| PATCH | `/devices/{device_id}/status` | Update a device status (404 if missing). |
| GET | `/devices/{device_id}/probe` | Run a simulated probe (404 if missing). |
| GET | `/alerts` | List recorded offline alerts. |
| GET | `/analytics/devices` | Return device distribution and alert analytics. |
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

## Demo devices

From the project root, run the seed script to add the 15 demo devices to the existing SQLite database:

```bash
python scripts/seed_devices.py
```

The script generates IDs for new devices and skips a demo row when its name or IP address is already present. It reports inserted and skipped counts and never removes or overwrites existing records. Repeated runs do not duplicate the demo devices.

## React dashboard

With FastAPI running on port 8000, use a second terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL printed in the terminal. The dashboard fetches `/devices` through the development proxy and displays current inventory counts and device details. Use **Add device** to register a device with its required ID, name, type and IPv4 address; new devices start online. Duplicate IDs and invalid inputs are reported in the form.

Search by device name and combine status and device-type filters above the table. These controls use the backend query parameters; **Clear filters** restores the full list. Summary cards always reflect the complete inventory. The dashboard provides loading, empty and error states and does not contain hardcoded device data.

Device analytics shows online/offline counts by type. Alert analytics shows the total number of alerts, devices with repeated alerts, and the latest alert per device. Analytics refreshes with the inventory and after registration.

## SQLite analytics and demo alerts

`GET /analytics/devices` is read-only. SQLAlchemy queries use `COUNT` and `GROUP BY` for device and alert counts, a left outer join to include devices without alerts, `HAVING` to find devices with more than one alert, and an inner join with a ranked latest-alert subquery. Latest alerts are limited to the ten most recent devices, with alert ID breaking timestamp ties. Total alerts includes every alert row; per-device and latest results include only alerts whose device still exists.

For a repeatable demonstration, run the following from the project root with at least three registered devices:

```bash
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py
```

Before each run, the script creates a consistent SQLite backup in the Git-ignored `backups/` directory and prints its path. It inserts four clearly marked demo alerts, including two for one device; subsequent runs skip existing markers. Existing devices and alerts are not changed. To remove only these marked demo alerts, run:

```bash
python scripts/seed_demo_alerts.py --cleanup
```

Cleanup also creates a backup first. Keep backups private and do not include them in a source archive. SQLite's `EXPLAIN QUERY PLAN` showed an automatic covering index for the alert join and a temporary sort for the latest-alert query; no permanent index was added for the small lab dataset.

## Device list queries

`GET /devices` returns a JSON list sorted by device ID. Optional query parameters can be combined: `status` (`online` or `offline`), `device_type` (`router`, `switch` or `server`), case-insensitive name `search`, `limit` (1-100), and nonnegative `offset`. Without `limit` or `offset`, all matches are returned. An offset without a limit uses a page size of 20.

```bash
curl 'http://127.0.0.1:8000/devices?status=offline&device_type=router&limit=5&offset=0'
```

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

## Request tracing and logs

NetPulse writes application events as one JSON object per line to standard output. Uvicorn startup and access logs remain plain text. An event includes `event`, `level`, `timestamp`, and, for HTTP requests, `request_id`; business events also include a safe `device_id`. A request ID identifies one HTTP request, while a device ID identifies the device across requests.

Every response includes `X-Request-ID`. Supply a value of 1-64 ASCII letters, numbers, underscores, or hyphens, or NetPulse generates one. For example, after registering a fresh online device:

```bash
curl -i -X PATCH 'http://127.0.0.1:8000/devices/RTR-401/status' \
  -H 'Content-Type: application/json' \
  -H 'X-Request-ID: lab-trace-401' \
  -d '{"status":"offline"}'
```

Search the console for `lab-trace-401` to connect `device_status_changed`, `offline_alert_created`, and `request_completed`. The completion event contains the HTTP method, route path, status, and elapsed milliseconds. Business events describe work staged during a request; check its completion status to confirm the transaction succeeded. INFO records normal workflow, WARNING records handled 404/409 domain errors, and ERROR records unexpected failures with a sanitized stack trace.

Do not log request bodies, credentials, personal data, or connection URLs. The redaction processor masks top-level fields named `password`, `token`, `api_key`, `authorization`, or `secret`, regardless of case; it is a last-resort safety net and does not inspect nested structures. Avoid putting secrets in URL paths or exception messages: Uvicorn's own access and exception logs are separate from application JSON logs and may include them.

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