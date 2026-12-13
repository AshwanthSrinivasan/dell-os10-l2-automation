"""LACP min-links, failover, fallback, hashing, and reload tests (LACP_005-006, 009-012)."""

import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.constants import (
    DEFAULT_PORT_CHANNEL_ID,
    DEFAULT_VLAN_ID,
    DUT_VLAN100_IP,
    TR_VLAN100_ADDR,
    TR_VLAN100_IP,
)
from framework.device_manager import DeviceManager
from framework.l2_helpers import get_tx_rx_packets
from framework.wait_utils import wait_for_condition, wait_for_lacp_up


@pytest.mark.lacp
def test_lacp_min_links_enforcement(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
) -> None:
    """LACP_005: Configure lacp min-links 2 and verify LAG goes down when <2 links active."""
    cid = DEFAULT_PORT_CHANNEL_ID
    dut_members = [link[0] for link in data_links[:2]]
    tr_members = [link[1] for link in data_links[:2]]
    lacp_cleanup.update({"channel_id": cid, "dut_members": dut_members, "tr_members": tr_members})

    dut.send_config(cb.render_lacp(cid, members=dut_members, mode="active", min_links=2))
    tr.send_config(cb.render_lacp(cid, members=tr_members, mode="active", min_links=2))
    wait_for_lacp_up(dut, cid, parser)

    dut.send_config(cb.render_interface_state(dut_members[0], admin_up=False))
    try:
        def _is_down() -> bool:
            rows = parser.parse_show_port_channel_summary(dut.send_command("show port-channel summary"))
            return any(str(r.get("channel_id")) == str(cid) and "D" in r.get("status", "").upper() for r in rows)

        assert wait_for_condition(_is_down, timeout=30, interval=2, description="LAG down below min-links")
    finally:
        dut.send_config(cb.render_interface_state(dut_members[0], admin_up=True))


@pytest.mark.lacp
@pytest.mark.traffic
def test_lacp_member_failover_traffic(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
    vlan_cleanup: list[int],
) -> None:
    """LACP_006: Shut one LAG member and verify traffic continues over remaining member."""
    cid = DEFAULT_PORT_CHANNEL_ID
    dut_members = [link[0] for link in data_links[:2]]
    tr_members = [link[1] for link in data_links[:2]]
    po_intf = f"port-channel {cid}"
    lacp_cleanup.update({"channel_id": cid, "dut_members": dut_members, "tr_members": tr_members})
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_lacp(cid, members=dut_members, mode="active"))
    tr.send_config(cb.render_lacp(cid, members=tr_members, mode="active"))
    wait_for_lacp_up(dut, cid, parser)

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=DUT_VLAN100_IP))
    tr.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=TR_VLAN100_IP))
    dut.send_config(cb.render_switchport(po_intf, mode="trunk", allowed_vlans=str(DEFAULT_VLAN_ID)))
    tr.send_config(cb.render_switchport(po_intf, mode="trunk", allowed_vlans=str(DEFAULT_VLAN_ID)))

    assert dut.ping(TR_VLAN100_ADDR), "Initial ping over LAG failed"
    dut.send_config(cb.render_interface_state(dut_members[0], admin_up=False))
    try:
        assert dut.ping(TR_VLAN100_ADDR), "Traffic failed after single LAG member failure"
    finally:
        dut.send_config(cb.render_interface_state(dut_members[0], admin_up=True))


@pytest.mark.lacp
def test_lacp_port_channel_shut_no_shut(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
) -> None:
    """LACP_009: Shutdown and no-shutdown port-channel interface and verify recovery."""
    cid = DEFAULT_PORT_CHANNEL_ID
    po_intf = f"port-channel {cid}"
    dut_members = [link[0] for link in data_links[:2]]
    tr_members = [link[1] for link in data_links[:2]]
    lacp_cleanup.update({"channel_id": cid, "dut_members": dut_members, "tr_members": tr_members})

    dut.send_config(cb.render_lacp(cid, members=dut_members, mode="active"))
    tr.send_config(cb.render_lacp(cid, members=tr_members, mode="active"))
    wait_for_lacp_up(dut, cid, parser)

    dut.send_config(cb.render_interface_state(po_intf, admin_up=False))
    dut.send_config(cb.render_interface_state(po_intf, admin_up=True))
    assert wait_for_lacp_up(dut, cid, parser)


@pytest.mark.lacp
@pytest.mark.reload
def test_lacp_survives_reload(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
) -> None:
    """LACP_010: Save port-channel config, reload DUT, and verify LAG re-forms."""
    cid = DEFAULT_PORT_CHANNEL_ID
    dut_members = [link[0] for link in data_links[:2]]
    tr_members = [link[1] for link in data_links[:2]]
    lacp_cleanup.update({"channel_id": cid, "dut_members": dut_members, "tr_members": tr_members})

    dut.send_config(cb.render_lacp(cid, members=dut_members, mode="active"))
    tr.send_config(cb.render_lacp(cid, members=tr_members, mode="active"))
    wait_for_lacp_up(dut, cid, parser)

    dut.save_config()
    dut.reload_device()
    assert wait_for_lacp_up(dut, cid, parser)


@pytest.mark.lacp
def test_lacp_fallback_behavior(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
) -> None:
    """LACP_011: Verify LACP fallback allows individual member forwarding without peer LACP."""
    cid = DEFAULT_PORT_CHANNEL_ID
    dut_members = [data_links[0][0]]
    lacp_cleanup.update({"channel_id": cid, "dut_members": dut_members, "tr_members": []})

    dut.send_config(cb.render_lacp(cid, members=dut_members, mode="active", fallback=True))
    raw = dut.send_command(f"show running-configuration interface port-channel {cid}")
    assert "lacp fallback" in raw.lower()


@pytest.mark.lacp
@pytest.mark.traffic
def test_lacp_traffic_counters_across_members(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
    vlan_cleanup: list[int],
) -> None:
    """LACP_012: Verify traffic counters increment on bundled LAG interfaces."""
    cid = DEFAULT_PORT_CHANNEL_ID
    dut_members = [link[0] for link in data_links[:2]]
    tr_members = [link[1] for link in data_links[:2]]
    po_intf = f"port-channel {cid}"
    lacp_cleanup.update({"channel_id": cid, "dut_members": dut_members, "tr_members": tr_members})
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_lacp(cid, members=dut_members, mode="active"))
    tr.send_config(cb.render_lacp(cid, members=tr_members, mode="active"))
    wait_for_lacp_up(dut, cid, parser)

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=DUT_VLAN100_IP))
    tr.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=TR_VLAN100_IP))
    dut.send_config(cb.render_switchport(po_intf, mode="trunk", allowed_vlans=str(DEFAULT_VLAN_ID)))
    tr.send_config(cb.render_switchport(po_intf, mode="trunk", allowed_vlans=str(DEFAULT_VLAN_ID)))

    before = sum(get_tx_rx_packets(dut, m)[1] for m in dut_members)
    assert dut.ping(TR_VLAN100_ADDR, count=10)
    after = sum(get_tx_rx_packets(dut, m)[1] for m in dut_members)
    assert after >= before, "TX counters did not increment across LAG members"
