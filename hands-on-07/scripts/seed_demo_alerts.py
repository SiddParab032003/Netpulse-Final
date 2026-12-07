import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.database import engine, get_session
from app.db.models import AlertRow, DeviceRow


DEMO_MESSAGES = (
    "[NETPULSE H7 DEMO] Link observation 1 of 4",
    "[NETPULSE H7 DEMO] Link observation 2 of 4",
    "[NETPULSE H7 DEMO] Link observation 3 of 4",
    "[NETPULSE H7 DEMO] Link observation 4 of 4",
)


def backup_database(database_path: Path) -> Path:
    database_path = database_path.resolve()
    if not database_path.is_file():
        raise FileNotFoundError(f"Database not found: {database_path}")
    backup_dir = database_path.parent / "backups"
    with closing(sqlite3.connect(f"{database_path.as_uri()}?mode=ro", uri=True)) as source:
        tables = {row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if not {"devices", "alerts"}.issubset(tables):
            raise RuntimeError("The database must contain devices and alerts tables")
        backup_dir.mkdir(exist_ok=True)
        backup_path = backup_dir / f"netpulse-hands-on-7-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}.db"
        with closing(sqlite3.connect(backup_path)) as destination:
            source.backup(destination)
    return backup_path


def seed_demo_alerts(session: Session) -> tuple[list[int], int]:
    existing = set(session.scalars(select(AlertRow.message).where(AlertRow.message.in_(DEMO_MESSAGES))))
    missing = [message for message in DEMO_MESSAGES if message not in existing]
    devices = session.scalars(select(DeviceRow).order_by(DeviceRow.device_id).limit(3)).all()
    if missing and len(devices) < 3:
        raise ValueError("At least three existing devices are required to seed demo alerts")

    timestamp = datetime.now(timezone.utc)
    assignments = (0, 0, 1, 2)
    inserted = []
    for index, message in enumerate(DEMO_MESSAGES):
        if message in existing:
            continue
        alert = AlertRow(device_id=devices[assignments[index]].device_id, message=message, timestamp=timestamp - timedelta(seconds=3 - index))
        session.add(alert)
        inserted.append(alert)
    session.flush()
    return [alert.id for alert in inserted], len(DEMO_MESSAGES) - len(missing)


def cleanup_demo_alerts(session: Session) -> int:
    result = session.execute(delete(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES)))
    return result.rowcount


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up SQLite and add or remove marked Hands-on 7 demo alerts.")
    parser.add_argument("--cleanup", action="store_true", help="Remove only marked Hands-on 7 demo alerts")
    args = parser.parse_args()
    if engine.url.database is None:
        raise RuntimeError("A file-backed SQLite database is required")
    backup_path = backup_database(Path(engine.url.database))
    print(f"Backup: {backup_path}")
    with contextmanager(get_session)() as session:
        if args.cleanup:
            removed = cleanup_demo_alerts(session)
        else:
            inserted, skipped = seed_demo_alerts(session)
    if args.cleanup:
        print(f"Removed demo alerts: {removed}")
    else:
        print(f"Inserted demo alert IDs: {inserted}; skipped: {skipped}")


if __name__ == "__main__":
    main()