"""VLAN traffic, isolation, reload persistence, and LACP integration tests (VLAN_007-009, 011, 015)."""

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
from framework.l2_helpers import get_switchport_info, get_vlan_entry, setup_vlan_pair
from framework.wait_utils import wait_for_lacp_up


@pytest.mark.vlan
@pytest.mark.traffic
def test_vlan_access_port_traffic(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_007: Verify traffic passes between access ports in the same VLAN."""
    dut_intf, tr_intf = data_links[0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    setup_vlan_pair(
        dut, tr, cb, DEFAULT_VLAN_ID, dut_intf, tr_intf,
        mode="access", dut_ip=DUT_VLAN100_IP, tr_ip=TR_VLAN100_IP,
    )
    assert dut.ping(TR_VLAN100_ADDR), "Ping failed across access ports in VLAN 100"


@pytest.mark.vlan
@pytest.mark.traffic
def test_vlan_isolation_different_vlans(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_008: Verify L2 traffic isolation between mismatched VLANs (100 vs 200)."""
    dut_intf, tr_intf = data_links[0]
    vlan_cleanup.extend([DEFAULT_VLAN_ID, SECONDARY_VLAN_ID])

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=DUT_VLAN100_IP, access_interface=dut_intf))
    tr.send_config(cb.render_vlan(SECONDARY_VLAN_ID, ip_address=TR_VLAN200_IP, access_interface=tr_intf))

    assert not dut.ping(TR_VLAN200_ADDR, count=3), "Traffic leaked across isolated VLANs"


@pytest.mark.vlan
@pytest.mark.traffic
def test_vlan_trunk_passes_multiple_vlans(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_009: Verify trunk link carries traffic for multiple VLANs (100 and 200)."""
    dut_intf, tr_intf = data_links[0]
    vlan_cleanup.extend([DEFAULT_VLAN_ID, SECONDARY_VLAN_ID])

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=DUT_VLAN100_IP))
    dut.send_config(cb.render_vlan(SECONDARY_VLAN_ID, ip_address=DUT_VLAN200_IP))
    tr.send_config(cb.render_vlan(DEFAULT_VLAN_ID, ip_address=TR_VLAN100_IP))
    tr.send_config(cb.render_vlan(SECONDARY_VLAN_ID, ip_address=TR_VLAN200_IP))

    dut.send_config(cb.render_switchport(dut_intf, mode="trunk", allowed_vlans="100,200"))
    tr.send_config(cb.render_switchport(tr_intf, mode="trunk", allowed_vlans="100,200"))

    assert dut.ping(TR_VLAN100_ADDR), "VLAN 100 traffic failed on trunk"
    assert dut.ping(TR_VLAN200_ADDR), "VLAN 200 traffic failed on trunk"


@pytest.mark.vlan
@pytest.mark.reload
def test_vlan_persistence_after_reload(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_011: Verify saved VLAN and access port configuration survives reload."""
    dut_intf = data_links[0][0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, access_interface=dut_intf))
    dut.save_config()
    dut.reload_device()

    entry = get_vlan_entry(dut, parser, DEFAULT_VLAN_ID)
    assert entry is not None, "VLAN 100 lost after reload"
    sp = get_switchport_info(dut, parser, dut_intf)
    assert sp.get("access_vlan") == str(DEFAULT_VLAN_ID)


@pytest.mark.vlan
@pytest.mark.lacp
@pytest.mark.integration
@pytest.mark.traffic
def test_vlan_over_lacp_port_channel(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    lacp_cleanup: dict,
    vlan_cleanup: list[int],
) -> None:
    """VLAN_015: Verify tagged VLAN traffic flows across an LACP port-channel."""
    dut_members = [link[0] for link in data_links[:2]]
    tr_members = [link[1] for link in data_links[:2]]
    cid = DEFAULT_PORT_CHANNEL_ID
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

    assert dut.ping(TR_VLAN100_ADDR), "VLAN 100 traffic failed over LACP port-channel"
