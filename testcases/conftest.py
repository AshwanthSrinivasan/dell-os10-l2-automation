"""Shared pytest fixtures for Dell OS10 L2 automation suite."""

from typing import Generator
import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.constants import DEFAULT_VLAN_ID
from framework.device_manager import DeviceManager
from framework.l2_helpers import cleanup_vlan_pair
from testbed.testbed_schema import TestbedConfig, load_testbed


@pytest.fixture(scope="session")
def testbed() -> TestbedConfig:
    """Load and validate testbed/testbed.yaml once per test session."""
    return load_testbed("testbed/testbed.yaml")


@pytest.fixture(scope="session")
def dut(testbed: TestbedConfig) -> Generator[DeviceManager, None, None]:
    """Session-scoped SSH connection to the DUT switch."""
    device = DeviceManager("dut", testbed.get_device_dict("dut"))
    device.connect()
    yield device
    device.disconnect()


@pytest.fixture(scope="session")
def tr(testbed: TestbedConfig) -> Generator[DeviceManager, None, None]:
    """Session-scoped SSH connection to the TR (Peer) switch."""
    device = DeviceManager("tr", testbed.get_device_dict("tr"))
    device.connect()
    yield device
    device.disconnect()


@pytest.fixture(scope="session")
def cb() -> ConfigBuilder:
    """Session-scoped Jinja2 ConfigBuilder."""
    return ConfigBuilder("configs")


@pytest.fixture(scope="session")
def parser() -> CliParser:
    """Session-scoped TextFSM CliParser."""
    return CliParser("parsers")


@pytest.fixture(scope="session")
def data_links(testbed: TestbedConfig) -> list[tuple[str, str]]:
    """Return list of (dut_intf, tr_intf) pairs from testbed.yaml."""
    return [(link.dut_intf, link.tr_intf) for link in testbed.links]


@pytest.fixture
def vlan_cleanup(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
) -> Generator[list[int], None, None]:
    """Track VLAN IDs created during a test and clean them up afterward."""
    created_vlans: list[int] = []
    yield created_vlans
    vlans_to_remove = created_vlans or [DEFAULT_VLAN_ID]
    cleanup_vlan_pair(dut, tr, cb, vlans_to_remove, data_links)


@pytest.fixture
def lacp_cleanup(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
) -> Generator[tuple[int, list[str], list[str]], None, None]:
    """Track port-channel ID and member ports, deleting them after the test."""
    state: dict = {"channel_id": 1, "dut_members": [], "tr_members": []}
    yield state  # type: ignore[misc]
    cid = state["channel_id"]
    dut_members = state["dut_members"] or [link[0] for link in data_links[:2]]
    tr_members = state["tr_members"] or [link[1] for link in data_links[:2]]
    dut.send_config(cb.render_lacp(cid, members=dut_members, delete=True))
    tr.send_config(cb.render_lacp(cid, members=tr_members, delete=True))


@pytest.fixture
def stp_cleanup(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
) -> Generator[None, None, None]:
    """Reset Spanning Tree overrides on DUT and TR after each STP test."""
    yield
    for dut_intf, tr_intf in data_links:
        dut.send_config(cb.render_stp(interface=dut_intf, reset=True))
        tr.send_config(cb.render_stp(interface=tr_intf, reset=True))
        dut.send_config(cb.render_interface_state(dut_intf, admin_up=True))
        tr.send_config(cb.render_interface_state(tr_intf, admin_up=True))
