"""MAC address learning, static MAC, move, flush, and LAG learning tests (MAC_001-002, 005-010)."""

import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.constants import (
    DEFAULT_PORT_CHANNEL_ID,
    DEFAULT_VLAN_ID,
    DUT_VLAN100_IP,
    DUT_VLAN200_IP,
    SECONDARY_VLAN_ID,
    TR_VLAN100_ADDR,
    TR_VLAN100_IP,
    TR_VLAN200_ADDR,
    TR_VLAN200_IP,
)
from framework.device_manager import DeviceManager
from framework.l2_helpers import setup_vlan_pair
from framework.wait_utils import wait_for_lacp_up

TEST_STATIC_MAC = "00:11:22:33:44:55"


@pytest.mark.mac
@pytest.mark.traffic
def test_mac_dynamic_learning_access_port(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """MAC_001: Verify dynamic MAC learning in VLAN 100 on access port."""
    dut_intf, tr_intf = data_links[0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    setup_vlan_pair(
        dut, tr, cb, DEFAULT_VLAN_ID, dut_intf, tr_intf,
        mode="access", dut_ip=DUT_VLAN100_IP, tr_ip=TR_VLAN100_IP,
    )
    assert dut.ping(TR_VLAN100_ADDR)
    rows = parser.parse_show_mac_table(dut.send_command("show mac address-table"))
    assert any(str(r.get("vlan")) == str(DEFAULT_VLAN_ID) for r in rows)


@pytest.mark.mac
@pytest.mark.traffic
def test_mac_learning_on_trunk_port(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """MAC_002: Verify MAC learning with VLAN tag over trunk link."""
    dut_intf, tr_intf = data_links[0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    setup_vlan_pair(
        dut, tr, cb, DEFAULT_VLAN_ID, dut_intf, tr_intf,
        mode="trunk", dut_ip=DUT_VLAN100_IP, tr_ip=TR_VLAN100_IP,
    )
    assert dut.ping(TR_VLAN100_ADDR)
    rows = parser.parse_show_mac_table(dut.send_command("show mac address-table"))
    assert any(str(r.get("vlan")) == str(DEFAULT_VLAN_ID) for r in rows)


@pytest.mark.mac
def test_mac_static_entry_config(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """MAC_005: Configure static MAC entry and verify it appears as static."""
    dut_intf = data_links[0][0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, access_interface=dut_intf))
    dut.send_config(
        cb.render_mac(static_mac=TEST_STATIC_MAC, vlan_id=DEFAULT_VLAN_ID, interface=dut_intf)
    )
    try:
        rows = parser.parse_show_mac_table(dut.send_command("show mac address-table"))
        assert any(
            TEST_STATIC_MAC in r.get("mac_address", "").lower()
            and r.get("type", "").lower() == "static"
            for r in rows
        )
    finally:
        dut.send_config(
            cb.render_mac(
                static_mac=TEST_STATIC_MAC, vlan_id=DEFAULT_VLAN_ID, interface=dut_intf, delete_static=True
            )
        )


@pytest.mark.mac
@pytest.mark.reload
def test_mac_static_survives_reload(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """MAC_006: Save static MAC entry, reload DUT, and verify persistence."""
    dut_intf = data_links[0][0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, access_interface=dut_intf))
    dut.send_config(
        cb.render_mac(static_mac=TEST_STATIC_MAC, vlan_id=DEFAULT_VLAN_ID, interface=dut_intf)
    )
    try:
        dut.save_config()
        dut.reload_device()
        rows = parser.parse_show_mac_table(dut.send_command("show mac address-table"))
        assert any(TEST_STATIC_MAC in r.get("mac_address", "").lower() for r in rows)
    finally:
        dut.send_config(
            cb.render_mac(
                static_mac=TEST_STATIC_MAC, vlan_id=DEFAULT_VLAN_ID, interface=dut_intf, delete_static=True
            )
        )


@pytest.mark.mac
@pytest.mark.traffic
def test_mac_move_between_ports(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """MAC_007: Verify MAC table updates port when peer traffic shifts from link 1 to link 2."""
    vlan_cleanup.append(DEFAULT_VLAN_ID)
    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=DUT_VLAN100_IP))
    tr.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=TR_VLAN100_IP))

    for dut_intf, tr_intf in data_links[:2]:
        dut.send_config(cb.render_switchport(dut_intf, mode="access", access_vlan=DEFAULT_VLAN_ID))
        tr.send_config(cb.render_switchport(tr_intf, mode="access", access_vlan=DEFAULT_VLAN_ID))

    dut.send_config(cb.render_interface_state(data_links[1][0], admin_up=False))
    assert dut.ping(TR_VLAN100_ADDR)
    dut.send_config(cb.render_interface_state(data_links[1][0], admin_up=True))
    dut.send_config(cb.render_interface_state(data_links[0][0], admin_up=False))
    try:
        assert dut.ping(TR_VLAN100_ADDR)
        rows = parser.parse_show_mac_table(dut.send_command("show mac address-table"))
        assert any("1/1/2" in r.get("port", "") for r in rows)
    finally:
        dut.send_config(cb.render_interface_state(data_links[0][0], admin_up=True))


@pytest.mark.mac
@pytest.mark.traffic
def test_mac_clear_dynamic_table(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """MAC_008: Clear dynamic MAC entries and verify removal."""
    dut_intf, tr_intf = data_links[0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    setup_vlan_pair(
        dut, tr, cb, DEFAULT_VLAN_ID, dut_intf, tr_intf,
        mode="access", dut_ip=DUT_VLAN100_IP, tr_ip=TR_VLAN100_IP,
    )
    assert dut.ping(TR_VLAN100_ADDR)
    dut.send_command("clear mac address-table dynamic")
    rows = parser.parse_show_mac_table(dut.send_command(f"show mac address-table vlan {DEFAULT_VLAN_ID}"))
    dynamic_rows = [r for r in rows if r.get("type", "").lower() == "dynamic"]
    assert len(dynamic_rows) == 0


@pytest.mark.mac
@pytest.mark.lacp
@pytest.mark.integration
@pytest.mark.traffic
def test_mac_learning_on_port_channel(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
    vlan_cleanup: list[int],
) -> None:
    """MAC_009: Verify MAC address is learned against port-channel interface."""
    cid = DEFAULT_PORT_CHANNEL_ID
    po_intf = f"port-channel {cid}"
    dut_members = [link[0] for link in data_links[:2]]
    tr_members = [link[1] for link in data_links[:2]]
    lacp_cleanup.update({"channel_id": cid, "dut_members": dut_members, "tr_members": tr_members})
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_lacp(cid, members=dut_members, mode="active"))
    tr.send_config(cb.render_lacp(cid, members=tr_members, mode="active"))
    wait_for_lacp_up(dut, cid, parser)

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=DUT_VLAN100_IP))
    tr.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=TR_VLAN100_IP))
    dut.send_config(cb.render_switchport(po_intf, mode="trunk", allowed_vlans=str(DEFAULT_VLAN_ID)))
    tr.send_config(cb.render_switchport(po_intf, mode="trunk", allowed_vlans=str(DEFAULT_VLAN_ID)))

    assert dut.ping(TR_VLAN100_ADDR)
    rows = parser.parse_show_mac_table(dut.send_command("show mac address-table"))
    assert any("port-channel" in r.get("port", "").lower() or f"po{cid}" in r.get("port", "").lower() for r in rows)


@pytest.mark.mac
@pytest.mark.traffic
def test_mac_learning_multiple_vlans(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """MAC_010: Verify MAC entries are segregated properly across VLAN 100 and VLAN 200."""
    dut_intf, tr_intf = data_links[0]
    vlan_cleanup.extend([DEFAULT_VLAN_ID, SECONDARY_VLAN_ID])

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=DUT_VLAN100_IP))
    dut.send_config(cb.render_vlan(SECONDARY_VLAN_ID, ip_address=DUT_VLAN200_IP))
    tr.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=TR_VLAN100_IP))
    tr.send_config(cb.render_vlan(SECONDARY_VLAN_ID, ip_address=TR_VLAN200_IP))

    dut.send_config(cb.render_switchport(dut_intf, mode="trunk", allowed_vlans="100,200"))
    tr.send_config(cb.render_switchport(tr_intf, mode="trunk", allowed_vlans="100,200"))

    assert dut.ping(TR_VLAN100_ADDR)
    assert dut.ping(TR_VLAN200_ADDR)
    rows = parser.parse_show_mac_table(dut.send_command("show mac address-table"))
    learned_vlans = {str(r.get("vlan")) for r in rows}
    assert {str(DEFAULT_VLAN_ID), str(SECONDARY_VLAN_ID)}.issubset(learned_vlans)
