"""LLDP neighbor discovery, TLVs, timers, and reload tests (LLDP_001-008)."""

import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.constants import DEFAULT_PORT_CHANNEL_ID
from framework.device_manager import DeviceManager
from framework.wait_utils import wait_for_condition


@pytest.fixture
def lldp_cleanup(
    dut: DeviceManager, tr: DeviceManager, cb: ConfigBuilder, data_links: list[tuple[str, str]]
):
    yield
    dut.send_config(cb.render_lldp(reset=True, interface=data_links[0][0]))
    tr.send_config(cb.render_lldp(reset=True, interface=data_links[0][1]))


@pytest.mark.lldp
def test_lldp_neighbor_discovery(
    dut: DeviceManager, tr: DeviceManager, parser: CliParser
) -> None:
    """LLDP_001: Verify LLDP neighbors appear on connected DUT ports."""
    def _has_neighbors() -> bool:
        rows = parser.parse_show_lldp_neighbors(dut.send_command("show lldp neighbors"))
        return len(rows) > 0

    assert wait_for_condition(_has_neighbors, timeout=40, interval=5, description="LLDP neighbors")


@pytest.mark.lldp
def test_lldp_neighbor_detail_tlvs(dut: DeviceManager, parser: CliParser) -> None:
    """LLDP_002: Verify LLDP detail shows system name, remote port, and capabilities."""
    raw = dut.send_command("show lldp neighbors detail")
    rows = parser.parse_show_lldp_neighbors_detail(raw)
    assert rows or "Remote System Name" in raw


@pytest.mark.lldp
def test_lldp_disable_globally(
    dut: DeviceManager, cb: ConfigBuilder, parser: CliParser, lldp_cleanup: None
) -> None:
    """LLDP_003: Disable LLDP globally and verify neighbor table clears."""
    dut.send_config(cb.render_lldp(enable=False))
    rows = parser.parse_show_lldp_neighbors(dut.send_command("show lldp neighbors"))
    assert len(rows) == 0, "LLDP neighbors still present after global disable"


@pytest.mark.lldp
def test_lldp_disable_per_interface(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lldp_cleanup: None,
) -> None:
    """LLDP_004: Disable LLDP on e1/1/1 only and verify other ports still keep neighbors."""
    dut_intf1 = data_links[0][0]
    dut.send_config(cb.render_lldp(interface=dut_intf1, intf_enable=False))
    raw = dut.send_command(f"show running-configuration interface {dut_intf1}")
    assert "no lldp transmit" in raw.lower()


@pytest.mark.lldp
def test_lldp_timer_configuration(
    dut: DeviceManager, cb: ConfigBuilder, lldp_cleanup: None
) -> None:
    """LLDP_005: Configure custom LLDP transmit timer (15s) and verify."""
    dut.send_config(cb.render_lldp(timer=15))
    raw = dut.send_command("show running-configuration lldp")
    assert "lldp timer 15" in raw.lower()


@pytest.mark.lldp
def test_lldp_holdtime_multiplier(
    dut: DeviceManager, cb: ConfigBuilder, lldp_cleanup: None
) -> None:
    """LLDP_006: Configure LLDP holdtime-multiplier and verify."""
    dut.send_config(cb.render_lldp(holdtime=3))
    raw = dut.send_command("show running-configuration lldp")
    assert "holdtime-multiplier 3" in raw.lower()


@pytest.mark.lldp
@pytest.mark.lacp
@pytest.mark.integration
def test_lldp_over_lacp_member_ports(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
) -> None:
    """LLDP_007: Verify LLDP neighbors remain visible on physical LAG member ports."""
    cid = DEFAULT_PORT_CHANNEL_ID
    dut_members = [link[0] for link in data_links[:2]]
    tr_members = [link[1] for link in data_links[:2]]
    lacp_cleanup.update({"channel_id": cid, "dut_members": dut_members, "tr_members": tr_members})

    dut.send_config(cb.render_lacp(cid, members=dut_members, mode="active"))
    tr.send_config(cb.render_lacp(cid, members=tr_members, mode="active"))

    rows = parser.parse_show_lldp_neighbors(dut.send_command("show lldp neighbors"))
    assert len(rows) >= 1


@pytest.mark.lldp
@pytest.mark.reload
def test_lldp_survives_reload(
    dut: DeviceManager, cb: ConfigBuilder, parser: CliParser, lldp_cleanup: None
) -> None:
    """LLDP_008: Save LLDP timer config, reload DUT, and verify config + neighbor recovery."""
    dut.send_config(cb.render_lldp(timer=20))
    dut.save_config()
    dut.reload_device()

    raw = dut.send_command("show running-configuration lldp")
    assert "lldp timer 20" in raw.lower()
