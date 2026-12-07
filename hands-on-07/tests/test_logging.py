from concurrent.futures import ThreadPoolExecutor
import json
import re

import pytest
import structlog
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.main as main_module
from app.db.database import Base, get_session
from app.logging_config import configure_logging
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'logging.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(main_module, "engine", engine)

    def override_get_session():
        session = factory()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    main_module.app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(main_module.app, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        main_module.app.dependency_overrides.pop(get_session, None)
        engine.dispose()


def read_events(capfd):
    output = capfd.readouterr().out
    return [json.loads(line) for line in output.splitlines() if line.startswith("{")]


@pytest.fixture
def device():
    return {
        "device_id": "RTR-401",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.41",
        "status": "online",
    }


def test_rendered_logs_redact_sensitive_fields(capfd):
    configure_logging()
    structlog.get_logger("netpulse.test").info(
        "redaction_test", token="DEMO-DO-NOT-USE", device_id="RTR-TEST", PASSWORD="fake"
    )
    output = capfd.readouterr().out
    event = json.loads(output.strip())
    assert "DEMO-DO-NOT-USE" not in output
    assert event["token"] == "***"
    assert event["PASSWORD"] == "***"
    assert event["device_id"] == "RTR-TEST"
    assert event["event"] == "redaction_test"
    assert event["level"] == "info"
    assert "timestamp" in event


@pytest.mark.parametrize("provided", [None, "unsafe value", "a" * 65, ""])
def test_generated_request_id(client, capfd, provided):
    headers = {} if provided is None else {"X-Request-ID": provided}
    response = client.get("/health?token=DEMO-DO-NOT-LOG", headers=headers)
    request_id = response.headers["X-Request-ID"]
    assert response.status_code == 200
    assert re.fullmatch(r"[0-9a-f]{32}", request_id)
    events = read_events(capfd)
    completion = [event for event in events if event["event"] == "request_completed"]
    assert len(completion) == 1
    assert completion[0]["request_id"] == request_id
    assert completion[0]["path"] == "/health"
    assert completion[0]["status_code"] == 200
    assert completion[0]["duration_ms"] >= 0
    assert "DEMO-DO-NOT-LOG" not in json.dumps(events)


def test_business_events_share_request_id_and_persist_one_alert(client, capfd, device):
    headers = {"X-Request-ID": "lab-trace-401"}
    response = client.post("/devices", json=device, headers=headers)
    assert response.status_code == 201
    assert response.headers["X-Request-ID"] == "lab-trace-401"
    registration = read_events(capfd)
    assert {event["event"] for event in registration} == {
        "device_registration_requested", "device_registered", "request_completed"
    }
    assert all(event["request_id"] == "lab-trace-401" for event in registration)

    response = client.patch("/devices/RTR-401/status", json={"status": "offline"}, headers=headers)
    assert response.status_code == 200
    events = read_events(capfd)
    assert {event["event"] for event in events} == {
        "device_status_changed", "offline_alert_created", "request_completed"
    }
    assert all(event["request_id"] == "lab-trace-401" for event in events)
    assert all("timestamp" in event and "level" in event for event in events)
    assert next(event for event in events if event["event"] == "request_completed")["path"] == "/devices/{device_id}/status"

    assert client.patch("/devices/RTR-401/status", json={"status": "offline"}, headers=headers).status_code == 200
    repeat_events = read_events(capfd)
    assert [event["event"] for event in repeat_events] == ["request_completed"]
    assert len(client.get("/alerts").json()) == 1
    assert client.get("/devices/RTR-401/probe").json()["simulated"] is True
    assert len(client.get("/alerts").json()) == 1


def test_handled_errors_are_single_safe_warnings(client, capfd, device):
    assert client.post("/devices", json=device).status_code == 201
    read_events(capfd)
    assert client.post("/devices", json=device, headers={"X-Request-ID": "trace-409"}).status_code == 409
    duplicate = read_events(capfd)
    warnings = [event for event in duplicate if event["level"] == "warning"]
    assert len(warnings) == 1
    assert warnings[0]["error_type"] == "DeviceAlreadyExistsError"
    assert warnings[0]["request_id"] == "trace-409"

    response = client.get("/devices/private@example.com?token=DEMO-DO-NOT-LOG", headers={"X-Request-ID": "trace-404"})
    assert response.status_code == 404
    events = read_events(capfd)
    warnings = [event for event in events if event["level"] == "warning"]
    assert len(warnings) == 1
    assert warnings[0]["device_id"] == "[redacted]"
    assert warnings[0]["request_id"] == "trace-404"
    assert "private@example.com" not in json.dumps(events)
    assert "DEMO-DO-NOT-LOG" not in json.dumps(events)
    assert next(event for event in events if event["event"] == "request_completed")["status_code"] == 404
    assert client.patch("/devices/RTR-401/status", json={"status": "invalid"}).status_code == 422


def test_unexpected_error_is_safe_and_rolls_back(client, capfd, device, monkeypatch):
    assert client.post("/devices", json=device).status_code == 201
    read_events(capfd)

    def fail_alert(self, alert):
        raise RuntimeError("DEMO-DO-NOT-LOG")

    monkeypatch.setattr(SQLAlchemyDeviceRepository, "save_alert", fail_alert)
    response = client.patch(
        "/devices/RTR-401/status", json={"status": "offline"}, headers={"X-Request-ID": "trace-error"}
    )
    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "trace-error"
    events = read_events(capfd)
    failures = [event for event in events if event["event"] == "request_failed"]
    assert len(failures) == 1
    assert failures[0]["level"] == "error"
    assert failures[0]["error_type"] == "RuntimeError"
    assert failures[0]["stack_trace"]
    assert "DEMO-DO-NOT-LOG" not in json.dumps(events)
    completions = [event for event in events if event["event"] == "request_completed"]
    assert len(completions) == 1 and completions[0]["status_code"] == 500
    assert all(event["request_id"] == "trace-error" for event in events)
    assert client.get("/devices/RTR-401").json()["status"] == "online"
    assert client.get("/alerts").json() == []


def test_concurrent_requests_keep_distinct_ids(client, capfd):
    request_ids = [f"parallel-{number}" for number in range(8)]
    with ThreadPoolExecutor(max_workers=4) as executor:
        responses = list(executor.map(lambda value: client.get("/health", headers={"X-Request-ID": value}), request_ids))
    assert [response.headers["X-Request-ID"] for response in responses] == request_ids
    events = read_events(capfd)
    completions = [event for event in events if event["event"] == "request_completed"]
    assert sorted(event["request_id"] for event in completions) == sorted(request_ids)