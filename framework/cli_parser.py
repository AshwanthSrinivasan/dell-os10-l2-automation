"""TextFSM-based CLI output parser for Dell OS10 show commands."""

from pathlib import Path
from typing import Any
import textfsm


class CliParser:
    """Parses raw Dell OS10 show command text into structured Python dicts."""

    def __init__(self, parser_dir: str = "parsers") -> None:
        self.parser_path = Path(parser_dir)

    def parse(self, template_name: str, raw_output: str) -> list[dict[str, Any]]:
        """Parse raw CLI text using a TextFSM template and return a list of dicts."""
        template_file = self.parser_path / template_name
        if not template_file.exists():
            raise FileNotFoundError(f"TextFSM template not found: {template_file}")

        with template_file.open("r", encoding="utf-8") as fh:
            fsm = textfsm.TextFSM(fh)
            parsed_rows = fsm.ParseText(raw_output)

        headers = [h.lower() for h in fsm.header]
        return [dict(zip(headers, row)) for row in parsed_rows]

    def parse_show_vlan(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_vlan.textfsm", raw_output)

    def parse_show_interface_switchport(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_interface_switchport.textfsm", raw_output)

    def parse_show_port_channel_summary(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_port_channel_summary.textfsm", raw_output)

    def parse_show_lacp(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_lacp.textfsm", raw_output)

    def parse_show_spanning_tree(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_spanning_tree.textfsm", raw_output)

    def parse_show_lldp_neighbors(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_lldp_neighbors.textfsm", raw_output)

    def parse_show_lldp_neighbors_detail(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_lldp_neighbors_detail.textfsm", raw_output)

    def parse_show_mac_table(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_mac_address_table.textfsm", raw_output)

    def parse_show_interface_status(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_interface_status.textfsm", raw_output)

    def parse_show_storm_control(self, raw_output: str) -> list[dict[str, Any]]:
        return self.parse("show_storm_control.textfsm", raw_output)
