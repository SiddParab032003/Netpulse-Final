from datetime import datetime
from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, ConfigDict


class DeviceCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "device_id": "RTR-101",
                "name": "Branch Router",
                "device_type": "router",
                "ip_address": "192.168.10.1",
                "status": "online",
            }
        }
    )

    device_id: str
    name: str
    device_type: Literal["router", "switch", "server"]
    ip_address: IPv4Address
    status: Literal["online", "offline"] = "online"


class DeviceResponse(DeviceCreate):
    pass


class DeviceSummary(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    device_types: list[Literal["router", "switch", "server"]]


class ProbeResponse(BaseModel):
    device_id: str
    reachable: bool
    simulated: bool


class StatusUpdate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"status": "offline"}})

    status: Literal["online", "offline"]


class AlertResponse(BaseModel):
    device_id: str
    message: str
    timestamp: datetime