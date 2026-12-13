"""MAC aging timer configuration and dynamic aging tests (MAC_003-004)."""

import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.constants import DEFAULT_VLAN_ID, DUT_VLAN100_IP, TR_VLAN100_ADDR, TR_VLAN100_IP
from framework.device_manager import DeviceManager
from framework.l2_helpers import setup_vlan_pair
from framework.wait_utils import wait_for_condition


@pytest.mark.mac
@pytest.mark.traffic
def test_mac_aging_timer_expiry(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    parser: CliParser,
    data_links: list[tuple[str, str]],
    vlan_cleanup: list[int],
) -> None:
    """MAC_003: Configure short aging-time (15s) and verify dynamic MAC expires."""
    dut_intf, tr_intf = data_links[0]
    vlan_cleanup.append(DEFAULT_VLAN_ID)

    dut.send_config(cb.render_mac(aging_time=15))
    try:
        setup_vlan_pair(
            dut, tr, cb, DEFAULT_VLAN_ID, dut_intf, tr_intf,
            mode="access", dut_ip=DUT_VLAN100_IP, tr_ip=TR_VLAN100_IP,
        )
        assert dut.ping(TR_VLAN100_ADDR)

        def _mac_aged_out() -> bool:
            rows = parser.parse_show_mac_table(
                dut.send_command(f"show mac address-table vlan {DEFAULT_VLAN_ID}")
            )
            return not any(r.get("type", "").lower() == "dynamic" for r in rows)

        assert wait_for_condition(_mac_aged_out, timeout=45, interval=5, description="MAC aging expiry")
    finally:
        dut.send_config(cb.render_mac(reset_aging=True))


@pytest.mark.mac
def test_mac_custom_aging_time_config(dut: DeviceManager, cb: ConfigBuilder) -> None:
    """MAC_004: Configure custom MAC aging-time (60s) and verify CLI persistence."""
    dut.send_config(cb.render_mac(aging_time=60))
    try:
        raw = dut.send_command("show mac address-table aging-time")
        assert "60" in raw
    finally:
        dut.send_config(cb.render_mac(reset_aging=True))
