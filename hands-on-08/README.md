# NetPulse Django Capstone

An independent Django practice app for device inventory and monitoring. It uses Django ORM, the default SQLite database, Django Admin, and server-rendered templates. It does not import or connect to a previous NetPulse application or database.

## Setup

Python 3.12 or newer is recommended. From the project root:

```bash
python -m venv .venv
```

Windows PowerShell activation:

```powershell
.venv\Scripts\Activate.ps1
```

Linux/macOS activation:

```bash
source .venv/bin/activate
```

On Linux installations where `python` is not available, use `python3` in place of `python` for the setup and management commands.

Install the requirements and prepare the independent local database:

```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
```

Create an administrator interactively; choose credentials locally and do not commit them:

```bash
python manage.py createsuperuser
```

Start the development server (use 8085 if 8000/8001 is unavailable):

```bash
python manage.py runserver 127.0.0.1:8085
```

Open the dashboard at <http://127.0.0.1:8085/> and Admin at <http://127.0.0.1:8085/admin/>. No superuser or other credentials are included in this project.

## Project and app

`netpulse_django` is the project: it owns global settings and root URL routing. `devices` is the app: it owns the device model, Admin registration, views, templates, tests, and seed command. The default SQLite file is created as `db.sqlite3` in this workspace and is excluded from Git.

## Django ORM

The `Device` model describes the inventory table. Django translates QuerySets into database queries; evaluation returns Python model objects.

```python
from devices.models import Device

Device.objects.all()
Device.objects.count()
Device.objects.filter(status='Online')
Device.objects.filter(device_type='Router')
Device.objects.filter(location='Chennai')
Device.objects.filter(device_name__icontains='edge')
```

Run the examples in `python manage.py shell`. `filter(...)` narrows the SQL `SELECT` with conditions; `count()` asks the database for a count. The dashboard totals and inventory filters use the ORM too.

## Migrations

Migrations are versioned descriptions of model schema changes. `makemigrations` creates migration files; `migrate` applies them to SQLite. Do not delete the database to apply changes. `makemigrations --check --dry-run` confirms the checked-in model and migration state agree.

## Admin and dashboard

Admin provides create, read, update, and delete operations for Devices. Search by device ID, name, or IP; filter by type and status. The dashboard's Add device action links to Django Admin's device creation form. The inventory page (`/devices/`) supports GET search across name, ID, IP, and location, plus type and status filters. Filters only query records and do not modify them.

MTV request flow: browser -> URL route -> view -> model/ORM -> SQLite -> template -> browser.

## Seed data

```bash
python manage.py seed_devices
python manage.py seed_devices
```

The command defines 15 practice devices (5 Routers, 5 Switches, 5 Servers) across Chennai, Bengaluru, Hyderabad, Coimbatore, and Mumbai. On a fresh database the dashboard shows 15 total, 11 Online, 4 Offline, and 5 locations. The second run creates 0 records. `get_or_create(device_id=..., defaults=...)` leaves existing rows unchanged, including learner records, and reports created, existing, and current total counts. If you already have records, dashboard totals reflect the full database and can be higher than the seed-only totals.

## Tests and checks

```bash
python manage.py check
python manage.py test devices
```

Seed tests run against Django's temporary test database, not the local learner database. They cover idempotency, preservation of a matching existing record, expected seed composition, dashboard totals, inventory search/filters, empty state, model behavior, and Admin registration.

## Evidence checklist

- Admin Devices page shows Add and Change actions; test create/change/delete with a practice record if desired.
- Dashboard shows database-backed totals; for a fresh database seeded only with this command, expect 15 / 11 / 4 / 5.
- Inventory search by name, ID, IP, and location; combine type and status filters; verify Clear and Add device.
- Capture output from both seed runs and a passing `python manage.py test devices`.
- Capture dashboard and Admin screenshots for the capstone submission.