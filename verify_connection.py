"""Quick connectivity check for DUT and TR over Netmiko."""

import yaml
from netmiko import ConnectHandler


def main() -> None:
    with open("testbed/testbed.yaml", "r", encoding="utf-8") as f:
        tb = yaml.safe_load(f)

    for name, dev in tb["devices"].items():
        print(f"\n--- Connecting to {name.upper()} ({dev['hostname']}) ---")
        conn = ConnectHandler(
            device_type=dev["device_type"],
            host=dev["hostname"],
            username=dev["username"],
            password=dev["password"],
            timeout=dev.get("timeout", 30),
        )
        version_out = conn.send_command("show version")
        print(version_out)
        conn.disconnect()
        print(f"--- {name.upper()} disconnected cleanly ---")


if __name__ == "__main__":
    main()
