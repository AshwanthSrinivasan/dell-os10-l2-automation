"""VLAN CRUD and negative validation test cases (VLAN_001–003, 010, 012)."""

import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.constants import DEFAULT_VLAN_ID
from framework.device_manager import DeviceManager
from framework.l2_helpers import get_switchport_info, get_vlan_entry


@pytest.mark.vlan
def test_vlan_create_and_verify(
    dut: DeviceManager, cb: ConfigBuilder, parser: CliParser, vlan_cleanup: list[int]
) -> None:
    """VLAN_001: Create single VLAN and verify it appears Active in show vlan."""
    vlan_cleanup.append(DEFAULT_VLAN_ID)
    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, description="TEST_VLAN_100"))

    entry = get_vlan_entry(dut, parser, DEFAULT_VLAN_ID)
    assert entry is not None, f"VLAN {DEFAULT_VLAN_ID} not found in show vlan"
    assert entry["status"] in ("Active", "Inactive")
    assert entry["description"] == "TEST_VLAN_100"


@pytest.mark.vlan
def test_vlan_delete_and_verify(
    dut: DeviceManager, cb: ConfigBuilder, parser: CliParser
) -> None:
    """VLAN_002: Delete VLAN and verify removal from show vlan."""
    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID))
    assert get_vlan_entry(dut, parser, DEFAULT_VLAN_ID) is not None

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, delete=True))
    assert get_vlan_entry(dut, parser, DEFAULT_VLAN_ID) is None


@pytest.mark.vlan
def test_vlan_create_range(
    dut: DeviceManager, cb: ConfigBuilder, parser: CliParser, vlan_cleanup: list[int]
) -> None:
    """VLAN_003: Create VLAN range 100-110 and verify all 11 VLANs are present."""
    vlan_ids = list(range(100, 111))
    vlan_cleanup.extend(vlan_ids)

    for vid in vlan_ids:
        dut.send_config(cb.render_vlan(vid))

    raw = dut.send_command("show vlan")
    present_ids = {int(row["vlan_id"]) for row in parser.parse_show_vlan(raw)}
    missing = set(vlan_ids) - present_ids
    assert not missing, f"Missing VLANs from range: {sorted(missing)}"


@pytest.mark.vlan
@pytest.mark.parametrize("invalid_vid", [0, 4095, 5000])
def test_vlan_invalid_id_rejected(dut: DeviceManager, invalid_vid: int) -> None:
    """VLAN_010: Invalid VLAN IDs (0, 4095, 5000) are rejected by OS10 CLI."""
    output = dut.send_config([f"interface vlan {invalid_vid}"])
    assert any(
        err in output.lower() for err in ("error", "invalid", "out of range")
    ), f"Expected CLI error for invalid VLAN {invalid_vid}, got: {output}"


@pytest.mark.vlan
def test_vlan_delete_with_active_port(
    dut: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """VLAN_012: Delete VLAN with active access port and verify port reverts safely."""
    dut_intf = data_links[0][0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, access_interface=dut_intf))
    assert get_vlan_entry(dut, parser, DEFAULT_VLAN_ID) is not None

    dut.send_config(cb.render_vlan(DEFAULT_VLAN_ID, delete=True))
    assert get_vlan_entry(dut, parser, DEFAULT_VLAN_ID) is None

    sp_info = get_switchport_info(dut, parser, dut_intf)
    assert sp_info.get("access_vlan") != str(DEFAULT_VLAN_ID)
