import asyncio
from datetime import timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

import app.main as main_module
from app.main import app
from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import get_service
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


@pytest.fixture
def service():
    return DeviceService(InMemoryDeviceRepository())


@pytest.fixture
def device():
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


@pytest.fixture
def client(service, tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(main_module, "engine", engine)
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_registration(service, device):
    registered = service.register(device)
    assert registered == service.get(device.device_id)
    assert service.list() == [registered]
    assert registered.status == "online"


def test_duplicate_registration(service, device):
    service.register(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)


def test_missing_device(service):
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")
    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", "offline")


def test_initial_offline_registration_has_no_alert(service, device):
    device.status = "offline"
    service.register(device)
    assert service.list_alerts() == []


def test_offline_transition_alert_and_repeated_update(service, device):
    service.register(device)
    assert service.update_status(device.device_id, "offline").status == "offline"
    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert "offline" in alerts[0].message
    assert alerts[0].timestamp.utcoffset() == timezone.utc.utcoffset(None)
    service.update_status(device.device_id, "offline")
    assert len(service.list_alerts()) == 1
    service.update_status(device.device_id, "online")
    service.update_status(device.device_id, "offline")
    assert len(service.list_alerts()) == 2


def test_repository_returns_copies(service, device):
    registered = service.register(device)
    registered.name = "Changed"
    service.list()[0].status = "offline"
    assert service.get(device.device_id).name == device.name
    assert service.get(device.device_id).status == "online"
    service.update_status(device.device_id, "offline")
    service.list_alerts()[0].message = "Changed"
    assert service.list_alerts()[0].message != "Changed"


def test_empty_summary(service):
    assert service.get_device_summary() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_populated_summary(service, device):
    service.register(device)
    service.register(device.model_copy(update={"device_id": "SW-102", "device_type": "switch"}))
    service.register(device.model_copy(update={"device_id": "RTR-103"}))
    service.update_status("RTR-101", "offline")
    assert service.get_device_summary() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_summary_route(client, device):
    assert client.post("/devices", json=device.model_dump(mode="json")).status_code == 201
    assert client.get("/devices/summary").json() == {
        "total_devices": 1,
        "online_count": 1,
        "offline_count": 0,
        "device_types": ["router"],
    }


def test_list_filters_and_pagination(client, device):
    for number in range(25, 0, -1):
        payload = device.model_dump(mode="json")
        payload.update(
            device_id=f"device-{number:02}",
            name=f"{'Cisco' if number % 2 else 'Branch'} {number}",
            device_type="router" if number % 2 else "switch",
            status="online" if number % 2 else "offline",
        )
        assert client.post("/devices", json=payload).status_code == 201

    devices = client.get("/devices").json()
    assert len(devices) == 25
    assert [item["device_id"] for item in devices] == sorted(item["device_id"] for item in devices)
    assert len(client.get("/devices", params={"offset": 1}).json()) == 20
    assert client.get("/devices", params={"limit": 5, "offset": 5}).json() == devices[5:10]
    filtered = client.get("/devices", params={"status": "online", "device_type": "router", "search": "cIsCo"}).json()
    assert len(filtered) == 13
    assert all(item["status"] == "online" and item["device_type"] == "router" for item in filtered)
    for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        assert client.get("/devices", params=params).status_code == 422


def test_simulated_probe():
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }


def test_probe_route_does_not_change_device_or_alerts(client, device):
    assert client.post("/devices", json=device.model_dump(mode="json")).status_code == 201
    client.patch("/devices/RTR-101/status", json={"status": "offline"})
    before_device = client.get("/devices/RTR-101").json()
    before_alerts = client.get("/alerts").json()
    assert client.get("/devices/RTR-101/probe").json() == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
    assert client.get("/devices/RTR-101").json() == before_device
    assert client.get("/alerts").json() == before_alerts
    assert client.get("/devices/missing/probe").status_code == 404


def test_api_walkthrough(client, device):
    payload = device.model_dump(mode="json")
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/devices", json=payload).status_code == 201
    assert client.post("/devices", json=payload).status_code == 409
    assert client.get("/devices").json()[0]["device_id"] == device.device_id
    assert client.get(f"/devices/{device.device_id}").status_code == 200
    for _ in range(2):
        response = client.patch(f"/devices/{device.device_id}/status", json={"status": "offline"})
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == device.device_id


def test_api_errors_and_schema(client, device):
    assert client.get("/devices/missing").json() == {"detail": "Device not found"}
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "unknown"}).status_code == 422
    payload = device.model_dump(mode="json")
    assert client.post("/devices", json=payload).status_code == 201
    duplicate = client.post("/devices", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Device ID already exists"}
    for field, value in [("ip_address", "::1"), ("status", "unknown"), ("device_type", "desktop"), ("name", ""), ("name", "   ")]:
        payload = device.model_dump(mode="json")
        payload[field] = value
        assert client.post("/devices", json=payload).status_code == 422
    schema = client.get("/openapi.json").json()
    assert sum(len(methods) for methods in schema["paths"].values()) == 8
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/probe"]["get"]["responses"]