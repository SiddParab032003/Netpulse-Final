from datetime import timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.main as main_module
from app.db import database
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService
from scripts.seed_devices import DEMO_DEVICES, seed_devices


@pytest.fixture
def sessions(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False}
    )
    database.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", factory)
    yield factory
    engine.dispose()


@pytest.fixture
def device():
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_persistence_and_business_rules(sessions, device):
    with sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device)
        service.register(device.model_copy(update={"device_id": "SW-102", "device_type": "switch"}))
        with pytest.raises(DeviceAlreadyExistsError):
            service.register(device)
        with pytest.raises(DeviceNotFoundError):
            service.get("missing")
        assert service.update_status(device.device_id, "offline").status == "offline"
        service.update_status(device.device_id, "offline")

    with sessions() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get(device.device_id).status == "offline"
        assert service.get_device_summary() == {
            "total_devices": 2,
            "online_count": 1,
            "offline_count": 1,
            "device_types": ["router", "switch"],
        }
        alerts = service.list_alerts()
        assert len(alerts) == 1
        assert alerts[0].device_id == device.device_id
        assert alerts[0].timestamp.utcoffset() == timezone.utc.utcoffset(None)


def test_initial_offline_registration_has_no_alert(sessions, device):
    device.status = "offline"
    with sessions.begin() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device)
    with sessions() as session:
        assert SQLAlchemyDeviceRepository(session).list_alerts() == []


def test_seed_is_idempotent_and_preserves_existing_devices(sessions, device):
    with sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device)
        assert seed_devices(service) == (15, 0)
    with sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert seed_devices(service) == (0, 15)
        devices = service.list()
        assert len(devices) == 16
        assert service.get(device.device_id).name == device.name
        seeded = {item.name: (item.device_type, str(item.ip_address), item.status) for item in devices}
        for name, device_type, ip_address, status in DEMO_DEVICES:
            assert seeded[name] == (device_type, ip_address, status)
        assert service.list_alerts() == []


def test_seed_skips_existing_demo_ip_without_overwriting(sessions, device):
    device = DeviceCreate(**{**device.model_dump(), "ip_address": "192.168.60.11"})
    with sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device)
        assert seed_devices(service) == (14, 1)
        assert service.get(device.device_id).name == device.name
        assert len(service.list()) == 15


def test_unit_of_work_rolls_back_status_and_alert(sessions, device):
    with sessions.begin() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device)

    dependency = database.get_session()
    session = next(dependency)
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    service.update_status(device.device_id, "offline")
    session.flush()
    with pytest.raises(RuntimeError, match="simulated failure"):
        dependency.throw(RuntimeError("simulated failure"))

    with sessions() as session:
        assert session.get(DeviceRow, device.device_id).status == "online"
        assert SQLAlchemyDeviceRepository(session).list_alerts() == []


def test_database_api_commits_before_response_and_rolls_back_failures(sessions, device, monkeypatch):
    monkeypatch.setattr(main_module, "engine", sessions.kw["bind"])
    with TestClient(main_module.app, raise_server_exceptions=False) as client:
        payload = device.model_dump(mode="json")
        assert client.post("/devices", json=payload).status_code == 201
        with sessions() as session:
            assert session.get(DeviceRow, device.device_id).status == "online"
        assert client.post("/devices", json=payload).status_code == 409
        assert client.get("/devices/missing").status_code == 404
        assert client.patch("/devices/RTR-101/status", json={"status": "invalid"}).status_code == 422

        with monkeypatch.context() as failure:
            def fail_alert(self, alert):
                raise RuntimeError("simulated alert failure")

            failure.setattr(SQLAlchemyDeviceRepository, "save_alert", fail_alert)
            assert client.patch("/devices/RTR-101/status", json={"status": "offline"}).status_code == 500

        assert client.get("/devices/RTR-101").json()["status"] == "online"
        assert client.get("/alerts").json() == []
        for _ in range(2):
            assert client.patch("/devices/RTR-101/status", json={"status": "offline"}).status_code == 200
        assert len(client.get("/alerts").json()) == 1
        assert client.get("/devices/RTR-101/probe").json()["simulated"] is True
        assert client.get("/devices/RTR-101").json()["status"] == "offline"
        assert len(client.get("/alerts").json()) == 1


def test_commit_failure_returns_error_before_response(sessions, device, monkeypatch):
    monkeypatch.setattr(main_module, "engine", sessions.kw["bind"])

    def failing_session():
        session = sessions()
        def fail_commit():
            raise RuntimeError("simulated commit failure")
        session.commit = fail_commit
        return session

    monkeypatch.setattr(database, "SessionLocal", failing_session)
    with TestClient(main_module.app, raise_server_exceptions=False) as client:
        assert client.post("/devices", json=device.model_dump(mode="json")).status_code == 500
    with sessions() as session:
        assert session.get(DeviceRow, device.device_id) is None