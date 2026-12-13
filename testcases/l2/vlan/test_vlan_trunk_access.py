"""VLAN access, trunk, native VLAN, and modification test cases (VLAN_004-006, 013-014)."""

import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.constants import DEFAULT_VLAN_ID, SECONDARY_VLAN_ID
from framework.device_manager import DeviceManager
from framework.l2_helpers import get_switchport_info


@pytest.mark.vlan
def test_vlan_assign_access_port(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_004: Assign interface as access port in VLAN 100."""
    dut_intf = data_links[0][0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, access_interface=dut_intf))
    sp = get_switchport_info(dut, parser, dut_intf)
    assert sp.get("mode", "").lower() == "access"
    assert sp.get("access_vlan") == str(DEFAULT_VLAN_ID)


@pytest.mark.vlan
def test_vlan_assign_trunk_port(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_005: Configure trunk port allowing VLANs 100 and 200."""
    dut_intf = data_links[0][0]
    vlan_cleanup.extend([DEFAULT_VLAN_ID, SECONDARY_VLAN_ID])

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID))
    dut.send_config(cb.render_vlan(SECONDARY_VLAN_ID))
    dut.send_config(cb.render_switchport(dut_intf, mode="trunk", allowed_vlans="100,200"))

    sp = get_switchport_info(dut, parser, dut_intf)
    assert sp.get("mode", "").lower() == "trunk"
    assert "100" in sp.get("trunk_vlans", "") and "200" in sp.get("trunk_vlans", "")


@pytest.mark.vlan
def test_vlan_native_vlan_on_trunk(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_006: Configure native VLAN 100 on a trunk port carrying VLAN 200."""
    dut_intf = data_links[0][0]
    vlan_cleanup.extend([DEFAULT_VLAN_ID, SECONDARY_VLAN_ID])

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID))
    dut.send_config(cb.render_vlan(SECONDARY_VLAN_ID))
    dut.send_config(
        cb.render_switchport(
            dut_intf, mode="trunk", allowed_vlans="200", native_vlan=DEFAULT_VLAN_ID
        )
    )

    sp = get_switchport_info(dut, parser, dut_intf)
    assert sp.get("mode", "").lower() == "trunk"
    assert sp.get("native_vlan") == str(DEFAULT_VLAN_ID)


@pytest.mark.vlan
def test_vlan_modify_access_port_vlan(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_013: Change access port VLAN assignment from 100 to 200."""
    dut_intf = data_links[0][0]
    vlan_cleanup.extend([DEFAULT_VLAN_ID, SECONDARY_VLAN_ID])

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, access_interface=dut_intf))
    dut.send_config(cb.render_vlan(SECONDARY_VLAN_ID, access_interface=dut_intf))

    sp = get_switchport_info(dut, parser, dut_intf)
    assert sp.get("access_vlan") == str(SECONDARY_VLAN_ID)


@pytest.mark.vlan
def test_vlan_trunk_dynamic_add_remove(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_014: Dynamically add and remove allowed VLANs on a trunk port."""
    dut_intf = data_links[0][0]
    vlan_cleanup.extend([DEFAULT_VLAN_ID, SECONDARY_VLAN_ID])

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID))
    dut.send_config(cb.render_vlan(SECONDARY_VLAN_ID))
    dut.send_config(cb.render_switchport(dut_intf, mode="trunk", allowed_vlans="100"))

    dut.send_config(cb.render_switchport(dut_intf, mode="trunk", add_vlans="200"))
    sp_added = get_switchport_info(dut, parser, dut_intf)
    assert "200" in sp_added.get("trunk_vlans", "")

    dut.send_config(cb.render_switchport(dut_intf, mode="trunk", remove_vlans="100"))
    sp_removed = get_switchport_info(dut, parser, dut_intf)
    assert "100" not in sp_removed.get("trunk_vlans", "")
    assert "200" in sp_removed.get("trunk_vlans", "")
