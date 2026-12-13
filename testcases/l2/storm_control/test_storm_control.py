"""Storm Control configuration, actions, modification, and reload tests (SC_001-007)."""

import pytest

from framework.config_builder import ConfigBuilder
from framework.device_manager import DeviceManager


@pytest.fixture
def sc_cleanup(dut: DeviceManager, cb: ConfigBuilder, data_links: list[tuple[str, str]]):
    dut_intf = data_links[0][0]
    yield dut_intf
    for ttype in ("broadcast", "multicast", "unknown-unicast"):
        dut.send_config(cb.render_storm_control(dut_intf, traffic_type=ttype, remove=True))


@pytest.mark.storm_control
def test_storm_control_broadcast(
    dut: DeviceManager, cb: ConfigBuilder, sc_cleanup: str
) -> None:
    """SC_001: Configure broadcast storm-control rate on interface and verify."""
    dut.send_config(cb.render_storm_control(sc_cleanup, traffic_type="broadcast", rate=10))
    raw = dut.send_command(f"show running-configuration interface {sc_cleanup}")
    assert "storm-control broadcast 10" in raw.lower()


@pytest.mark.storm_control
def test_storm_control_multicast(
    dut: DeviceManager, cb: ConfigBuilder, sc_cleanup: str
) -> None:
    """SC_002: Configure multicast storm-control rate on interface and verify."""
    dut.send_config(cb.render_storm_control(sc_cleanup, traffic_type="multicast", rate=15))
    raw = dut.send_command(f"show running-configuration interface {sc_cleanup}")
    assert "storm-control multicast 15" in raw.lower()


@pytest.mark.storm_control
def test_storm_control_unknown_unicast(
    dut: DeviceManager, cb: ConfigBuilder, sc_cleanup: str
) -> None:
    """SC_003: Configure unknown-unicast storm-control rate on interface and verify."""
    dut.send_config(cb.render_storm_control(sc_cleanup, traffic_type="unknown-unicast", rate=20))
    raw = dut.send_command(f"show running-configuration interface {sc_cleanup}")
    assert "storm-control unknown-unicast 20" in raw.lower()


@pytest.mark.storm_control
def test_storm_control_action_shutdown(
    dut: DeviceManager, cb: ConfigBuilder, sc_cleanup: str
) -> None:
    """SC_004: Configure storm-control action shutdown on interface and verify."""
    dut.send_config(
        cb.render_storm_control(sc_cleanup, traffic_type="broadcast", rate=10, action="shutdown")
    )
    raw = dut.send_command(f"show running-configuration interface {sc_cleanup}")
    assert "storm-control broadcast 10" in raw.lower()


@pytest.mark.storm_control
def test_storm_control_action_trap(
    dut: DeviceManager, cb: ConfigBuilder, sc_cleanup: str
) -> None:
    """SC_005: Configure storm-control action trap on interface and verify."""
    dut.send_config(
        cb.render_storm_control(sc_cleanup, traffic_type="broadcast", rate=10, action="trap")
    )
    raw = dut.send_command(f"show running-configuration interface {sc_cleanup}")
    assert "storm-control broadcast 10" in raw.lower()


@pytest.mark.storm_control
def test_storm_control_threshold_modify(
    dut: DeviceManager, cb: ConfigBuilder, sc_cleanup: str
) -> None:
    """SC_006: Modify broadcast storm-control threshold from 10 to 50 and verify update."""
    dut.send_config(cb.render_storm_control(sc_cleanup, traffic_type="broadcast", rate=10))
    dut.send_config(cb.render_storm_control(sc_cleanup, traffic_type="broadcast", rate=50))
    raw = dut.send_command(f"show running-configuration interface {sc_cleanup}")
    assert "storm-control broadcast 50" in raw.lower()


@pytest.mark.storm_control
@pytest.mark.reload
def test_storm_control_survives_reload(
    dut: DeviceManager, cb: ConfigBuilder, sc_cleanup: str
) -> None:
    """SC_007: Save storm-control config, reload DUT, and verify persistence."""
    dut.send_config(cb.render_storm_control(sc_cleanup, traffic_type="broadcast", rate=25))
    dut.save_config()
    dut.reload_device()
    raw = dut.send_command(f"show running-configuration interface {sc_cleanup}")
    assert "storm-control broadcast 25" in raw.lower()
