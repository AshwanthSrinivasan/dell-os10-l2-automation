"""SSH device connection and CLI execution wrapper for Dell OS10."""

import logging
import re
import time
from typing import Any

from netmiko import (
    ConnectHandler,
    NetmikoAuthenticationException,
    NetmikoTimeoutException,
    ReadTimeout,
)

from framework.constants import RELOAD_INITIAL_DELAY, RELOAD_WAIT_TIMEOUT
from framework.wait_utils import wait_for_tcp_port


def _build_logger(name: str) -> logging.Logger:
    """Create a logger that streams live commands and output to the terminal."""
    logger = logging.getLogger(f"device.{name}")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        formatter = logging.Formatter("%(asctime)s [%(name)s] %(message)s", "%H:%M:%S")
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    return logger


class DeviceManager:
    """Manages an SSH session to a Dell OS10 switch via Netmiko."""

    def __init__(self, name: str, device_config: dict[str, Any]) -> None:
        self.name = name.upper()
        self.config = device_config
        self.host = device_config["hostname"]
        self.conn: Any = None
        self.logger = _build_logger(self.name)

    def connect(self, retries: int = 2) -> None:
        """Open an SSH connection to the switch with retry for slow GNS3 VM prompts."""
        if self.is_alive():
            return

        timeout = self.config.get("timeout", 30)
        self.logger.info(f"Connecting to {self.host} via SSH...")
        for attempt in range(1, retries + 1):
            try:
                self.conn = ConnectHandler(
                    device_type=self.config["device_type"],
                    host=self.host,
                    username=self.config["username"],
                    password=self.config["password"],
                    conn_timeout=timeout,
                    banner_timeout=timeout,
                    auth_timeout=timeout,
                    read_timeout_override=max(timeout, 60),
                )
                self.logger.info(f"Connected! Prompt: {self.conn.find_prompt()}")
                return
            except (NetmikoTimeoutException, NetmikoAuthenticationException, ReadTimeout) as exc:
                self.logger.warning(f"Attempt {attempt}/{retries} failed for {self.host}: {exc}")
                if attempt == retries:
                    raise
                time.sleep(2)

    def disconnect(self) -> None:
        """Close the SSH connection cleanly."""
        if self.conn is not None:
            self.conn.disconnect()
            self.conn = None
            self.logger.info("Disconnected cleanly.")

    def is_alive(self) -> bool:
        """Return True if the SSH session is currently active."""
        return self.conn is not None and self.conn.is_alive()

    def send_command(self, command: str) -> str:
        """Run a single operational (show/clear/ping) command and return output."""
        if not self.is_alive():
            self.connect()

        self.logger.info(f">>> {command}")
        output = self.conn.send_command(command)
        self.logger.info(f"<<<\n{output.strip()}")
        return output

    def send_config(self, commands: list[str]) -> str:
        """Enter config mode, send a list of CLI commands, and exit config mode."""
        if not self.is_alive():
            self.connect()

        for cmd in commands:
            self.logger.info(f">>> (cfg) {cmd}")
        output = self.conn.send_config_set(commands)
        self.logger.info(f"<<<\n{output.strip()}")
        return output

    def save_config(self) -> str:
        """Save running configuration to startup configuration."""
        if not self.is_alive():
            self.connect()

        self.logger.info(">>> write memory")
        output = self.conn.save_config()
        self.logger.info(f"<<< {output.strip()}")
        return output

    def reload_device(self, wait_time: int = RELOAD_WAIT_TIMEOUT) -> None:
        """Reload the switch and wait until SSH returns."""
        if not self.is_alive():
            self.connect()

        self.logger.info(">>> reload (confirming reboot)")
        try:
            self.conn.send_command_timing("reload")
            self.conn.send_command_timing("yes")
        except Exception:
            # Connection drops as soon as the switch reboots
            pass
        finally:
            self.conn = None

        self.logger.info(f"Waiting {RELOAD_INITIAL_DELAY}s before polling SSH on {self.host}...")
        time.sleep(RELOAD_INITIAL_DELAY)
        wait_for_tcp_port(self.host, port=22, timeout=wait_time, interval=5)
        self.connect()

    def ping(self, target_ip: str, count: int = 5) -> bool:
        """Send ICMP ping from the switch and return True if at least one reply succeeds."""
        output = self.send_command(f"ping -c {count} {target_ip}")
        match = re.search(r"(\d+)\s+packets received", output)
        if match:
            return int(match.group(1)) > 0
        return "0% packet loss" in output or "!!" in output
