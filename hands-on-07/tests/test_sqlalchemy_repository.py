from datetime import datetime, timezone
from pathlib import Path
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.main as main_module
from app.db import database
from app.db.models import AlertRow, DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.repositories.analytics_repository import AnalyticsRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService
from scripts.seed_devices import DEMO_DEVICES, seed_devices
from scripts.seed_demo_alerts import DEMO_MESSAGES, backup_database, cleanup_demo_alerts, seed_demo_alerts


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


def test_empty_analytics(sessions):
    with sessions() as session:
        result = AnalyticsRepository(session).get_device_analytics()
        assert (result.total_devices, result.online_count, result.offline_count, result.total_alerts) == (0, 0, 0, 0)
        assert len(result.device_types) == 3
        assert all(item.total_devices == 0 for item in result.device_types)
        assert result.alerts_by_device == []
        assert result.repeated_alert_devices == []
        assert result.latest_alerts == []


def test_analytics_grouping_joins_and_latest_alerts(sessions, device):
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device)
        service.register(device.model_copy(update={"device_id": "SW-102", "name": "Switch", "device_type": "switch", "status": "offline"}))
        service.register(device.model_copy(update={"device_id": "SRV-103", "name": "Server", "device_type": "server"}))
        session.add_all([
            AlertRow(device_id="RTR-101", message="Old", timestamp=timestamp),
            AlertRow(device_id="RTR-101", message="Latest tie", timestamp=timestamp),
            AlertRow(device_id="SW-102", message="Switch alert", timestamp=timestamp),
        ])
    with sessions() as session:
        result = AnalyticsRepository(session).get_device_analytics()
        assert (result.total_devices, result.online_count, result.offline_count, result.total_alerts) == (3, 2, 1, 3)
        by_type = {item.device_type: item for item in result.device_types}
        assert (by_type["router"].online_count, by_type["switch"].offline_count, by_type["server"].online_count) == (1, 1, 1)
        assert {item.device_id: item.alert_count for item in result.alerts_by_device} == {"RTR-101": 2, "SRV-103": 0, "SW-102": 1}
        assert result.repeated_alert_device_count == 1
        assert result.repeated_alert_devices[0].device_id == "RTR-101"
        assert {item.device_id: item.message for item in result.latest_alerts} == {"RTR-101": "Latest tie", "SW-102": "Switch alert"}
        assert all(item.timestamp.utcoffset() == timezone.utc.utcoffset(None) for item in result.latest_alerts)


def test_analytics_endpoint_uses_isolated_database(sessions, device, monkeypatch):
    monkeypatch.setattr(main_module, "engine", sessions.kw["bind"])
    with sessions.begin() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device)
    with TestClient(main_module.app) as client:
        response = client.get("/analytics/devices", headers={"X-Request-ID": "analytics-test"})
        assert response.status_code == 200
        assert response.headers["X-Request-ID"] == "analytics-test"
        data = response.json()
        assert data["total_devices"] == 1
        assert data["alerts_by_device"][0]["alert_count"] == 0
        assert data["latest_alerts"] == []


def test_analytics_handles_alerts_without_a_matching_device(sessions):
    with sessions.begin() as session:
        session.add(AlertRow(device_id="missing", message="Orphan alert", timestamp=datetime.now(timezone.utc)))
    with sessions() as session:
        result = AnalyticsRepository(session).get_device_analytics()
        assert result.total_alerts == 1
        assert result.alerts_by_device == []
        assert result.latest_alerts == []


def test_demo_alerts_are_repeatable_and_cleanup_preserves_existing_data(sessions, device):
    with sessions.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        for device_id in ("RTR-101", "SW-102", "SRV-103"):
            service.register(device.model_copy(update={"device_id": device_id}))
        session.add(AlertRow(device_id="RTR-101", message="Existing alert", timestamp=datetime(2025, 1, 1, tzinfo=timezone.utc)))
    with sessions.begin() as session:
        inserted, skipped = seed_demo_alerts(session)
        assert len(inserted) == 4 and skipped == 0
        assert seed_demo_alerts(session) == ([], 4)
        analytics = AnalyticsRepository(session).get_device_analytics()
        assert analytics.total_alerts == 5
        assert analytics.repeated_alert_device_count >= 1
        assert len([item for item in analytics.latest_alerts if item.message in DEMO_MESSAGES]) == 3
    with sessions.begin() as session:
        assert cleanup_demo_alerts(session) == 4
        assert cleanup_demo_alerts(session) == 0
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert len(service.list()) == 3
        assert all(item.status == "online" for item in service.list())
        assert [alert.message for alert in service.list_alerts()] == ["Existing alert"]


def test_sqlite_backup_contains_existing_records(sessions, device):
    with sessions.begin() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(device)
    database_path = Path(sessions.kw["bind"].url.database)
    backup_path = backup_database(database_path)
    with sqlite3.connect(backup_path) as connection:
        assert connection.execute("SELECT device_id FROM devices").fetchall() == [(device.device_id,)]
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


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