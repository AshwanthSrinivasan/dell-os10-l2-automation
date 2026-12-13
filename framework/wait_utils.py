"""Poll-based wait helpers to avoid brittle fixed sleeps."""

import socket
import time
from typing import Callable


def wait_for_condition(
    predicate: Callable[[], bool],
    timeout: int = 60,
    interval: int = 3,
    description: str = "condition",
) -> bool:
    """Poll predicate() until it returns True or timeout expires."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if predicate():
                return True
        except Exception:
            pass
        time.sleep(interval)
    raise TimeoutError(f"Timed out after {timeout}s waiting for: {description}")


def wait_for_tcp_port(host: str, port: int = 22, timeout: int = 300, interval: int = 5) -> bool:
    """Wait until a TCP port (e.g. SSH 22) becomes reachable after reload."""
    def _can_connect() -> bool:
        with socket.create_connection((host, port), timeout=3):
            return True

    return wait_for_condition(
        _can_connect,
        timeout=timeout,
        interval=interval,
        description=f"{host}:{port} to accept TCP connections",
    )


def wait_for_link_up(device: object, interface: str, parser: object, timeout: int = 45) -> bool:
    """Poll 'show interface status' until the target interface operational status is up."""
    def _is_up() -> bool:
        raw = device.send_command(f"show interface {interface} status")
        rows = parser.parse_show_interface_status(raw)
        return any(row.get("status", "").lower() == "up" for row in rows)

    return wait_for_condition(_is_up, timeout=timeout, interval=3, description=f"{interface} link up")


def wait_for_lacp_up(device: object, channel_id: int | str, parser: object, timeout: int = 45) -> bool:
    """Poll 'show port-channel summary' until port-channel is Up (U)."""
    def _is_lacp_up() -> bool:
        raw = device.send_command("show port-channel summary")
        rows = parser.parse_show_port_channel_summary(raw)
        return any(
            str(row.get("channel_id")) == str(channel_id) and "U" in row.get("status", "").upper()
            for row in rows
        )

    return wait_for_condition(
        _is_lacp_up,
        timeout=timeout,
        interval=3,
        description=f"port-channel {channel_id} up",
    )


def wait_for_stp_forwarding(
    device: object, interface: str, parser: object, timeout: int = 30
) -> bool:
    """Poll 'show spanning-tree' until interface enters Forwarding state."""
    short_intf = interface.replace("ethernet", "Eth")

    def _is_forwarding() -> bool:
        raw = device.send_command("show spanning-tree")
        rows = parser.parse_show_spanning_tree(raw)
        return any(
            row.get("port", "").lower() in (interface.lower(), short_intf.lower())
            and row.get("state", "").lower() in ("forwarding", "forw", "fwd")
            for row in rows
        )

    return wait_for_condition(
        _is_forwarding,
        timeout=timeout,
        interval=2,
        description=f"STP forwarding on {interface}",
    )
