"""Offline unit tests verifying testbed YAML, Jinja2 templates, TextFSM parsers, and helpers."""

from pathlib import Path
import pytest

from framework.cli_parser import CliParser
from framework.config_builder import ConfigBuilder
from framework.wait_utils import wait_for_condition
from testbed.testbed_schema import load_testbed


def test_load_testbed_yaml_valid() -> None:
    tb = load_testbed("testbed/testbed.yaml")
    assert tb.devices["dut"].hostname == "192.168.223.133"
    assert tb.devices["tr"].hostname == "192.168.223.134"
    assert len(tb.links) == 3


def test_jinja2_templates_render_cleanly() -> None:
    cb = ConfigBuilder("configs")
    assert cb.render_vlan(100, description="LAB", access_interface="ethernet1/1/1")
    assert cb.render_vlan(100, delete=True) == ["no interface vlan 100"]
    assert cb.render_switchport("ethernet1/1/1", mode="trunk", allowed_vlans="100,200", native_vlan=100)
    assert cb.render_switchport("ethernet1/1/1", reset=True)
    assert cb.render_lacp(1, members=["ethernet1/1/1", "ethernet1/1/2"], mode="active", min_links=2)
    assert cb.render_lacp(1, members=["ethernet1/1/1"], delete=True)
    assert cb.render_stp(mode="rstp", priority=4096, interface="ethernet1/1/1", portfast=True)
    assert cb.render_lldp(enable=True, timer=15, holdtime=3, interface="ethernet1/1/1", intf_enable=False)
    assert cb.render_mac(aging_time=60, static_mac="00:11:22:33:44:55", vlan_id=100, interface="ethernet1/1/1")
    assert cb.render_storm_control("ethernet1/1/1", traffic_type="broadcast", rate=10, action="shutdown")
    assert cb.render_interface_state("ethernet1/1/1", admin_up=False) == [
        "interface ethernet1/1/1",
        "shutdown",
    ]


def test_all_textfsm_templates_compile_and_parse() -> None:
    parser = CliParser("parsers")
    template_files = list(Path("parsers").glob("*.textfsm"))
    assert len(template_files) == 10

    vlan_sample = (
        "Codes: * - Default VLAN\n"
        "    NUM    Status    Description   Q Ports\n"
        "*   1      Active                  A Eth1/1/1\n"
        "    100    Active    LAB           T Eth1/1/1\n"
    )
    vlans = parser.parse_show_vlan(vlan_sample)
    assert len(vlans) == 2
    assert vlans[1]["vlan_id"] == "100"

    lldp_sample = (
        "Loc PortID          Rem Host Name        Rem Port Id          Rem Chassis Id\n"
        "--------------------------------------------------------------------------------\n"
        "ethernet1/1/1       TR                   ethernet1/1/1        30\n"
    )
    neighbors = parser.parse_show_lldp_neighbors(lldp_sample)
    assert len(neighbors) == 1
    assert neighbors[0]["neighbor"] == "TR"

    mac_sample = (
        "VlanId  Mac Address         Type        Interface\n"
        "----------------------------------------------------\n"
        "100     00:11:22:33:44:55   static      ethernet1/1/1\n"
    )
    macs = parser.parse_show_mac_table(mac_sample)
    assert len(macs) == 1
    assert macs[0]["type"] == "static"

    stp_sample = (
        "Root ID    Priority    4096\n"
        "           Address     00:11:22:33:44:00\n"
        "Bridge ID  Priority    32768\n"
        "Eth1/1/1   Root        FWD   2000   128.1   P2p\n"
    )
    stp_rows = parser.parse_show_spanning_tree(stp_sample)
    assert len(stp_rows) == 1
    assert stp_rows[0]["role"] == "Root"

    # Compile check on every remaining TextFSM file
    for tpl in template_files:
        assert isinstance(parser.parse(tpl.name, ""), list)


def test_wait_for_condition_succeeds_and_times_out() -> None:
    attempts = {"count": 0}

    def _eventually_true() -> bool:
        attempts["count"] += 1
        return attempts["count"] >= 2

    assert wait_for_condition(_eventually_true, timeout=5, interval=0, description="retry")

    with pytest.raises(TimeoutError):
        wait_for_condition(lambda: False, timeout=0, interval=0, description="always false")
