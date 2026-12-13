"""Pydantic schema validation and loader for testbed.yaml."""

from pathlib import Path
from typing import Any
import yaml
from pydantic import BaseModel, Field


class InterfaceMap(BaseModel):
    data: list[str] = Field(min_length=1)
    mgmt: str


class DeviceConfig(BaseModel):
    hostname: str
    platform: str
    os_version: str = "TBD"
    device_type: str = "dell_os10"
    username: str
    password: str
    timeout: int = 30
    interfaces: InterfaceMap


class LinkConfig(BaseModel):
    name: str
    dut_intf: str
    tr_intf: str


class DefaultsConfig(BaseModel):
    vlan_range_start: int = 100
    vlan_range_end: int = 200
    stp_mode: str = "rstp"
    lacp_channel_id: int = 1


class TestbedMeta(BaseModel):
    name: str
    description: str = ""


class TestbedConfig(BaseModel):
    testbed: TestbedMeta
    devices: dict[str, DeviceConfig]
    links: list[LinkConfig]
    defaults: DefaultsConfig = DefaultsConfig()

    def get_device_dict(self, role: str) -> dict[str, Any]:
        """Return device config as a plain dict for DeviceManager."""
        return self.devices[role].model_dump()


def load_testbed(path: str | Path = "testbed/testbed.yaml") -> TestbedConfig:
    """Load and validate testbed YAML against TestbedConfig schema."""
    tb_path = Path(path)
    if not tb_path.exists():
        raise FileNotFoundError(f"Testbed file not found: {tb_path}")

    with tb_path.open("r", encoding="utf-8") as fh:
        raw_data = yaml.safe_load(fh)

    return TestbedConfig(**raw_data)
