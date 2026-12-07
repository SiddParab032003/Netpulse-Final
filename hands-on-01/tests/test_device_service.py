from datetime import timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import get_service
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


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
def client(service):
    app.dependency_overrides[get_service] = lambda: service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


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
    assert client.get("/devices/missing").status_code == 404
    assert client.patch("/devices/missing/status", json={"status": "offline"}).status_code == 404
    for field, value in [("ip_address", "::1"), ("status", "unknown"), ("device_type", "desktop")]:
        payload = device.model_dump(mode="json")
        payload[field] = value
        assert client.post("/devices", json=payload).status_code == 422
    schema = client.get("/openapi.json").json()
    assert sum(len(methods) for methods in schema["paths"].values()) == 6
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}"]["get"]["responses"]
    assert "404" in schema["paths"]["/devices/{device_id}/status"]["patch"]["responses"]