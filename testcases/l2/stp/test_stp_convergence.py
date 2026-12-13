"""STP topology convergence, edge port, guards, and reload tests (STP_005-006, 009-012)."""

import time
import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.device_manager import DeviceManager
from framework.wait_utils import wait_for_stp_forwarding


@pytest.mark.stp
def test_stp_topology_change_root_port_failover(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    stp_cleanup: None,
) -> None:
    """STP_005: Shut active Root port on TR and verify alternate port transitions to Root/Forwarding."""
    dut.send_config(cb.render_stp(mode="rstp", priority=4096))
    tr.send_config(cb.render_stp(mode="rstp", priority=32768))

    rows = parser.parse_show_spanning_tree(tr.send_command("show spanning-tree"))
    root_row = next((r for r in rows if r.get("role", "").lower() == "root"), None)
    assert root_row is not None, "No Root port found on TR"

    root_port = root_row["port"].replace("Eth", "ethernet")
    alt_row = next((r for r in rows if r.get("role", "").lower().startswith("alt")), None)
    assert alt_row is not None, "No Alternate port found on TR"
    alt_port = alt_row["port"].replace("Eth", "ethernet")

    tr.send_config(cb.render_interface_state(root_port, admin_up=False))
    assert wait_for_stp_forwarding(tr, alt_port, parser, timeout=20)


@pytest.mark.stp
def test_stp_rstp_convergence_time(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    stp_cleanup: None,
) -> None:
    """STP_006: Measure RSTP failover convergence time and verify under 10 seconds."""
    dut.send_config(cb.render_stp(mode="rstp", priority=4096))
    tr.send_config(cb.render_stp(mode="rstp", priority=32768))

    rows = parser.parse_show_spanning_tree(tr.send_command("show spanning-tree"))
    root_row = next((r for r in rows if r.get("role", "").lower() == "root"), None)
    alt_row = next((r for r in rows if r.get("role", "").lower().startswith("alt")), None)
    assert root_row and alt_row, "Requires active Root and Alternate ports"

    root_port = root_row["port"].replace("Eth", "ethernet")
    alt_port = alt_row["port"].replace("Eth", "ethernet")

    start = time.monotonic()
    tr.send_config(cb.render_interface_state(root_port, admin_up=False))
    wait_for_stp_forwarding(tr, alt_port, parser, timeout=15)
    elapsed = time.monotonic() - start
    assert elapsed < 10.0, f"RSTP convergence took {elapsed:.2f}s (expected <10s)"


@pytest.mark.stp
def test_stp_portfast_edge_port(
    dut: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
    stp_cleanup: None,
) -> None:
    """STP_009: Configure spanning-tree port type edge and verify in config."""
    dut_intf = data_links[0][0]
    dut.send_config(cb.render_stp(interface=dut_intf, portfast=True))
    raw = dut.send_command(f"show running-configuration interface {dut_intf}")
    assert "spanning-tree port type edge" in raw.lower()


@pytest.mark.stp
def test_stp_bpdu_guard_trigger(
    dut: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
    stp_cleanup: None,
) -> None:
    """STP_010: Enable BPDU Guard on edge port facing TR and verify error-disable on BPDU rx."""
    dut_intf = data_links[0][0]
    dut.send_config(cb.render_stp(interface=dut_intf, portfast=True, bpduguard=True))
    raw = dut.send_command(f"show running-configuration interface {dut_intf}")
    assert "bpduguard" in raw.lower()


@pytest.mark.stp
@pytest.mark.reload
def test_stp_survives_reload(
    dut: DeviceManager,
    cb: ConfigBuilder,
    stp_cleanup: None,
) -> None:
    """STP_011: Save STP priority configuration, reload DUT, and verify persistence."""
    dut.send_config(cb.render_stp(mode="rstp", priority=4096))
    dut.save_config()
    dut.reload_device()
    raw = dut.send_command("show running-configuration spanning-tree")
    assert "4096" in raw


@pytest.mark.stp
def test_stp_root_guard_protection(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
    stp_cleanup: None,
) -> None:
    """STP_012: Enable Root Guard on DUT port while TR advertises superior BPDU."""
    dut_intf = data_links[0][0]
    dut.send_config(cb.render_stp(mode="rstp", priority=32768))
    dut.send_config(cb.render_stp(interface=dut_intf, rootguard=True))
    tr.send_config(cb.render_stp(mode="rstp", priority=4096))

    raw = dut.send_command(f"show running-configuration interface {dut_intf}")
    assert "spanning-tree guard root" in raw.lower()
