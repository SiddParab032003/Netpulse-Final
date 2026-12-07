from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory() as directory:
        database_path = Path(directory) / "crud_demo.db"
        engine = create_engine(f"sqlite:///{database_path}")
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as session:
                device = DeviceRow(
                    device_id="DEMO-1",
                    name="Demo Router",
                    device_type="router",
                    ip_address="192.168.10.1",
                    status="online",
                )
                session.add(device)
                session.commit()
                print("Create: registered DEMO-1")

                device = session.get(DeviceRow, "DEMO-1")
                print(f"Read: {device.device_id} is {device.status}")

                device.status = "offline"
                session.commit()
                print(f"Update: {device.device_id} is {device.status}")

                session.delete(device)
                session.commit()
                print(f"Delete: DEMO-1 exists: {session.get(DeviceRow, 'DEMO-1') is not None}")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()