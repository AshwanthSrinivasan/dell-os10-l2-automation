# Dell OS10 L2 Feature Test Automation Suite

Automated Layer 2 system test suite for **Dell SmartFabric OS10** (`S5248F-VM` / GNS3 virtual lab) built with **Python**, **pytest**, **Netmiko**, **Jinja2**, **TextFSM**, and **Pydantic**.

## Project Structure

```text
d:\PROJECTS\Network\
├── configs/                  # Jinja2 CLI configuration templates (.j2)
├── framework/                # Core automation library
│   ├── cli_parser.py         # TextFSM parser wrapper
│   ├── config_builder.py     # Jinja2 renderer
│   ├── constants.py          # Timeouts and default test parameters
│   ├── device_manager.py     # Netmiko SSH wrapper + live CLI stream + reload/ping
│   ├── l2_helpers.py         # Shared L2 setup/cleanup/counter helpers
│   └── wait_utils.py         # Poll-based wait utilities
├── parsers/                  # TextFSM templates for OS10 show commands
├── testbed/
│   ├── testbed.yaml          # DUT & TR management IPs, credentials, data links
│   └── testbed_schema.py     # Pydantic validator for testbed.yaml
├── testcases/
│   ├── conftest.py           # Session & per-test fixtures
│   └── l2/                   # 66 L2 test cases (VLAN, LACP, STP, LLDP, MAC, Storm Control)
├── tests_unit/               # Offline framework self-tests
├── pytest.ini                # Pytest markers, HTML & JUnit XML report config
└── requirements.txt
```

## Setup

```powershell
cd D:\PROJECTS\Network
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Verify SSH connectivity to GNS3 `DUT` (`192.168.223.133`) and `TR` (`192.168.223.134`):

```powershell
python verify_connection.py
```

## Running Tests

```powershell
# Run full L2 suite (generates reports/report.html & reports/junit.xml)
pytest

# Run by feature marker
pytest -m vlan
pytest -m lacp
pytest -m stp
pytest -m lldp
pytest -m mac
pytest -m storm_control

# Skip device reload tests for fast regression
pytest -m "not reload"

# Run offline framework self-tests (no GNS3 switches required)
pytest tests_unit -o addopts="-v"
```
