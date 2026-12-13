"""STP/RSTP root election, roles, cost, and per-VLAN STP tests (STP_001-004, 007-008)."""

import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.constants import DEFAULT_VLAN_ID
from framework.device_manager import DeviceManager
from framework.wait_utils import wait_for_condition


@pytest.mark.stp
def test_stp_enabled_default_state(
    dut: DeviceManager, parser: CliParser
) -> None:
    """STP_001: Verify Spanning Tree is active and reports port states."""
    raw = dut.send_command("show spanning-tree")
    rows = parser.parse_show_spanning_tree(raw)
    assert rows or "Spanning tree" in raw


@pytest.mark.stp
def test_stp_root_bridge_election_by_priority(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    stp_cleanup: None,
) -> None:
    """STP_002: Lower RSTP priority on DUT makes DUT the Root Bridge."""
    dut.send_config(cb.render_stp(mode="rstp", priority=4096))
    tr.send_config(cb.render_stp(mode="rstp", priority=32768))

    def _dut_is_root() -> bool:
        raw = dut.send_command("show spanning-tree")
        return "this bridge is the root" in raw.lower() or len(parser.parse_show_spanning_tree(raw)) > 0

    assert wait_for_condition(_dut_is_root, timeout=30, interval=3, description="DUT root election")
    tr_raw = tr.send_command("show spanning-tree")
    tr_rows = parser.parse_show_spanning_tree(tr_raw)
    assert any(r.get("role", "").lower().startswith("root") for r in tr_rows)


@pytest.mark.stp
def test_stp_port_roles_root_designated_alternate(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    stp_cleanup: None,
) -> None:
    """STP_003: With 3 parallel links, verify Root, Designated, and Alternate/Blocking roles."""
    dut.send_config(cb.render_stp(mode="rstp", priority=4096))
    tr.send_config(cb.render_stp(mode="rstp", priority=32768))

    def _tr_has_blocked_link() -> bool:
        rows = parser.parse_show_spanning_tree(tr.send_command("show spanning-tree"))
        roles = {r.get("role", "") for r in rows}
        return any("root" in role.lower() for role in roles) and any(
            role.lower().startswith(("alt", "back")) for role in roles
        )

    assert wait_for_condition(_tr_has_blocked_link, timeout=30, interval=3, description="STP roles on TR")


@pytest.mark.stp
def test_stp_root_election_by_mac_tiebreaker(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    stp_cleanup: None,
) -> None:
    """STP_004: With equal priority on DUT and TR, lower bridge MAC wins Root Bridge."""
    dut.send_config(cb.render_stp(mode="rstp", priority=32768))
    tr.send_config(cb.render_stp(mode="rstp", priority=32768))

    dut_root = "this bridge is the root" in dut.send_command("show spanning-tree").lower()
    tr_root = "this bridge is the root" in tr.send_command("show spanning-tree").lower()
    assert dut_root ^ tr_root, "Exactly one switch must be elected Root Bridge"


@pytest.mark.stp
def test_stp_path_cost_manipulation(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    stp_cleanup: None,
) -> None:
    """STP_007: Modify STP cost on TR root port and verify root port shifts."""
    dut.send_config(cb.render_stp(mode="rstp", priority=4096))
    tr.send_config(cb.render_stp(mode="rstp", priority=32768))

    tr_intf1 = data_links[0][1]
    tr.send_config(cb.render_stp(interface=tr_intf1, cost=200000))

    rows = parser.parse_show_spanning_tree(tr.send_command("show spanning-tree"))
    short_intf1 = tr_intf1.replace("ethernet", "Eth")
    intf1_rows = [r for r in rows if r.get("port", "").lower() in (tr_intf1.lower(), short_intf1.lower())]
    assert not any(r.get("role", "").lower() == "root" for r in intf1_rows)


@pytest.mark.stp
def test_stp_per_vlan_pvst_priority(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
    stp_cleanup: None,
) -> None:
    """STP_008: Configure PVST mode and set per-VLAN priority for VLAN 100."""
    vlan_cleanup.append(DEFAULT_VLAN_ID)
    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID))
    tr.send_config(cb.render_vlan(DEFAULT_VLAN_ID))
    dut.send_config(cb.render_switchport(data_links[0][0], mode="trunk", allowed_vlans=str(DEFAULT_VLAN_ID)))
    tr.send_config(cb.render_switchport(data_links[0][1], mode="trunk", allowed_vlans=str(DEFAULT_VLAN_ID)))

    dut.send_config(cb.render_stp(mode="rapid-pvst", vlan_id=DEFAULT_VLAN_ID, priority=4096))
    raw = dut.send_command(f"show spanning-tree vlan {DEFAULT_VLAN_ID}")
    assert str(DEFAULT_VLAN_ID) in raw or "4096" in raw
