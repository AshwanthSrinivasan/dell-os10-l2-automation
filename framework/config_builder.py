"""Jinja2 template renderer for Dell OS10 L2 configurations."""

from pathlib import Path
from typing import Any
from jinja2 import Environment, FileSystemLoader


class ConfigBuilder:
    """Loads and renders Jinja2 CLI configuration templates."""

    def __init__(self, template_dir: str = "configs") -> None:
        self.template_path = Path(template_dir)
        self.env = Environment(
            loader=FileSystemLoader(str(self.template_path)),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def render(self, template_name: str, **kwargs: Any) -> list[str]:
        """Render any template by file name into a clean list of CLI commands."""
        template = self.env.get_template(template_name)
        rendered = template.render(**kwargs)
        return [line.strip() for line in rendered.splitlines() if line.strip()]

    def render_vlan(
        self,
        vlan_id: int | str,
        description: str | None = None,
        ip_address: str | None = None,
        access_interface: str | None = None,
        delete: bool = False,
    ) -> list[str]:
        """Render VLAN creation, deletion, SVI IP, or access port assignment."""
        return self.render(
            "vlan_config.j2",
            vlan_id=vlan_id,
            description=description,
            ip_address=ip_address,
            access_interface=access_interface,
            delete=delete,
        )

    def render_switchport(
        self,
        interface: str,
        mode: str = "access",
        access_vlan: int | str | None = None,
        allowed_vlans: str | None = None,
        add_vlans: str | None = None,
        remove_vlans: str | None = None,
        native_vlan: int | str | None = None,
        reset: bool = False,
    ) -> list[str]:
        """Render L2 switchport access/trunk configuration or reset."""
        return self.render(
            "switchport_config.j2",
            interface=interface,
            mode=mode,
            access_vlan=access_vlan,
            allowed_vlans=allowed_vlans,
            add_vlans=add_vlans,
            remove_vlans=remove_vlans,
            native_vlan=native_vlan,
            reset=reset,
        )

    def render_lacp(
        self,
        channel_id: int | str,
        members: list[str] | None = None,
        mode: str = "active",
        min_links: int | None = None,
        fallback: bool = False,
        remove_members: list[str] | None = None,
        delete: bool = False,
    ) -> list[str]:
        """Render port-channel and LACP member configuration."""
        return self.render(
            "lacp_config.j2",
            channel_id=channel_id,
            members=members or [],
            mode=mode,
            min_links=min_links,
            fallback=fallback,
            remove_members=remove_members or [],
            delete=delete,
        )

    def render_stp(
        self,
        mode: str | None = None,
        priority: int | None = None,
        vlan_id: int | None = None,
        interface: str | None = None,
        cost: int | None = None,
        portfast: bool | None = None,
        bpduguard: bool | None = None,
        rootguard: bool | None = None,
        reset: bool = False,
    ) -> list[str]:
        """Render Spanning Tree (STP/RSTP/PVST) configuration."""
        return self.render(
            "stp_config.j2",
            mode=mode,
            priority=priority,
            vlan_id=vlan_id,
            interface=interface,
            cost=cost,
            portfast=portfast,
            bpduguard=bpduguard,
            rootguard=rootguard,
            reset=reset,
        )

    def render_lldp(
        self,
        enable: bool | None = None,
        interface: str | None = None,
        intf_enable: bool | None = None,
        timer: int | None = None,
        holdtime: int | None = None,
        reset: bool = False,
    ) -> list[str]:
        """Render LLDP global and per-interface configuration."""
        return self.render(
            "lldp_config.j2",
            enable=enable,
            interface=interface,
            intf_enable=intf_enable,
            timer=timer,
            holdtime=holdtime,
            reset=reset,
        )

    def render_mac(
        self,
        aging_time: int | None = None,
        static_mac: str | None = None,
        vlan_id: int | None = None,
        interface: str | None = None,
        delete_static: bool = False,
        reset_aging: bool = False,
    ) -> list[str]:
        """Render MAC aging-time and static MAC configuration."""
        return self.render(
            "mac_config.j2",
            aging_time=aging_time,
            static_mac=static_mac,
            vlan_id=vlan_id,
            interface=interface,
            delete_static=delete_static,
            reset_aging=reset_aging,
        )

    def render_storm_control(
        self,
        interface: str,
        traffic_type: str = "broadcast",
        rate: int | None = None,
        action: str | None = None,
        remove: bool = False,
    ) -> list[str]:
        """Render interface storm-control rate and action configuration."""
        return self.render(
            "storm_control_config.j2",
            interface=interface,
            traffic_type=traffic_type,
            rate=rate,
            action=action,
            remove=remove,
        )

    def render_interface_state(self, interface: str, admin_up: bool = True) -> list[str]:
        """Render shutdown / no shutdown on an interface."""
        return self.render("interface_state.j2", interface=interface, admin_up=admin_up)
