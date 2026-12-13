"""Shared L2 test helper functions to avoid duplicate logic across test modules."""

import re
from typing import Any

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.device_manager import DeviceManager


def get_vlan_entry(
    device: DeviceManager, parser: CliParser, vlan_id: int | str
) -> dict[str, Any] | None:
    """Return parsed 'show vlan' dict for a specific VLAN ID, or None."""
    raw = device.send_command("show vlan")
    vlans = parser.parse_show_vlan(raw)
    return next((v for v in vlans if str(v["vlan_id"]) == str(vlan_id)), None)


def get_switchport_info(
    device: DeviceManager, parser: CliParser, interface: str
) -> dict[str, Any]:
    """Return parsed switchport attributes from running-config for an interface."""
    raw = device.send_command(f"show running-configuration interface {interface}")
    rows = parser.parse_show_interface_switchport(raw)
    if not rows:
        return {}
    info = rows[0]
    if not info.get("mode"):
        info["mode"] = "access"
    # In Dell OS10, 'switchport access vlan <id>' on a trunk port sets the native/untagged VLAN
    if info.get("mode") == "trunk" and info.get("access_vlan") and not info.get("native_vlan"):
        info["native_vlan"] = info["access_vlan"]
    return info


def setup_vlan_pair(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    vlan_id: int,
    dut_intf: str,
    tr_intf: str,
    mode: str = "access",
    dut_ip: str | None = None,
    tr_ip: str | None = None,
) -> None:
    """Create matching VLAN, switchport mode, and optional SVI IPs on DUT and TR."""
    dut.send_config(cb.render_vlan(vlan_id, ip_address=dut_ip))
    tr.send_config(cb.render_vlan(vlan_id, ip_address=tr_ip))

    if mode == "access":
        dut.send_config(cb.render_switchport(dut_intf, mode="access", access_vlan=vlan_id))
        tr.send_config(cb.render_switchport(tr_intf, mode="access", access_vlan=vlan_id))
    elif mode == "trunk":
        dut.send_config(cb.render_switchport(dut_intf, mode="trunk", allowed_vlans=str(vlan_id)))
        tr.send_config(cb.render_switchport(tr_intf, mode="trunk", allowed_vlans=str(vlan_id)))


def cleanup_vlan_pair(
    dut: DeviceManager,
    tr: DeviceManager,
    cb: ConfigBuilder,
    vlan_ids: list[int],
    interfaces: list[tuple[str, str]],
) -> None:
    """Reset interfaces and remove test VLANs on both DUT and TR."""
    for dut_intf, tr_intf in interfaces:
        dut.send_config(cb.render_switchport(dut_intf, reset=True))
        tr.send_config(cb.render_switchport(tr_intf, reset=True))
    for vid in vlan_ids:
        dut.send_config(cb.render_vlan(vid, delete=True))
        tr.send_config(cb.render_vlan(vid, delete=True))


def get_tx_rx_packets(device: DeviceManager, interface: str) -> tuple[int, int]:
    """Extract (rx_packets, tx_packets) from OS10 'show interface <intf>' output."""
    raw = device.send_command(f"show interface {interface}")
    rx_match = re.search(r"Input statistics:\s+(\d+)\s+packets", raw, re.IGNORECASE)
    tx_match = re.search(r"Output statistics:\s+(\d+)\s+packets", raw, re.IGNORECASE)
    rx = int(rx_match.group(1)) if rx_match else 0
    tx = int(tx_match.group(1)) if tx_match else 0
    return rx, tx
