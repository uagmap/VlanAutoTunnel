# VLAN Tunnel Automation Tool

This project is a CLI tool for tracing VLAN paths across mixed-vendor switches and applying VLAN/tagging changes hop-by-hop.

## What It Does

- Resolves switches by name/alias/IP via Zabbix.
- Probes switch connectivity and captures full Telnet session logs.
- Looks up MAC addresses on supported vendors.
- Finds a free VLAN on L3 switches using vendor-specific rules.
- Builds a dry-run VLAN path plan (`plan`).
- Applies VLAN/tagging changes live (`deploy`).

Supported vendor drivers in current code:

- `cisco_ios`
- `snr`
- `snr_s2970` (`SNR-S2970*` series)
- `snr_s5xxx`
- `eltex_mes`
- `arista`
- `bdcom_gpon` (`bdcom.gp3600` / `bdcom.gpon`, creates GPON ONU VLAN profiles)
- `fd160`
- `GR-EP-OLT1-4` local auth only
- `GR-EP-OLT2-8-2AC`, management-VLAN MAC tracing (see `site.management_vlan`)
- `generic_telnet` (fallback)

## Requirements

- Python 3.10+
- Network access to target switches over Telnet
- Zabbix API access if Zabbix resolution is enabled

## Installation

```powershell
cd C:\path\to\repo
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
```

## Configuration

Copy .env.example to .env and fill in with your credentials.
Copy config.example.yaml to config.yaml and fill in with your working constraints.

### 1) `.env`

Set credentials and API settings in `.env`:

```dotenv
VLAN_TELNET_USERNAME=your_username
VLAN_TELNET_PASSWORD=your_password
VLAN_TELNET_SECRET=your_enable_secret

# Optional vendor-local override for GR-EP-OLT1-4.
# Username defaults to root when omitted; password is required for this vendor.
# VLAN_GR_EP_OLT1_TELNET_USERNAME=root
# VLAN_GR_EP_OLT1_TELNET_PASSWORD=local_password

VLAN_ZABBIX_URL=https://zabbix.example.com/zabbix
VLAN_ZABBIX_API_TOKEN=your_api_token
# Optional fallback (if token is not used):
# VLAN_ZABBIX_USERNAME=api_user
# VLAN_ZABBIX_PASSWORD=api_password
```

### 2) `config.yaml`

```yaml
log_directory: logs

telnet:
  username_env: VLAN_TELNET_USERNAME
  password_env: VLAN_TELNET_PASSWORD
  secret_env: VLAN_TELNET_SECRET
  port: 23
  timeout_seconds: 20
  global_delay_factor: 1.5

zabbix:
  enabled: true
  url_env: VLAN_ZABBIX_URL
  api_token_env: VLAN_ZABBIX_API_TOKEN
  username_env: VLAN_ZABBIX_USERNAME
  password_env: VLAN_ZABBIX_PASSWORD
  search_field: host

# Numbering plan. Omit the block to keep the defaults shown here.
site:
  access_prefix: "10.20."
  l3_prefix: "10.30.1."
  management_vlan: 10
  shared_vlan: 20
  shared_alt_vlan: 21
  shared_port_re: "^POOL\\d+"
  static_port_re: "^DEDIC\\d+"

l3_mapping:
  overrides:
    - subnet: 10.20.30.0/24
      l3_ip: 10.0.0.1

vlan_ranges:
  - start: 100
    end: 199
  - start: 1000
    end: 1099
```

Notes:

- Secrets should stay in `.env`, not hardcoded in `config.yaml`.
- If `zabbix.enabled: true`, you must provide URL plus either API token or username/password.
- `site` sets the numbering plan: an access switch at `<access_prefix>X.Y` is assumed to hang off the L3 gateway `<l3_prefix>X`, and path tracing follows switch self-MACs learned on `management_vlan`.
- `l3_mapping.overrides` is evaluated before the default L3 derivation rule.
- If multiple override subnets match, the most specific CIDR (largest prefix length) wins.

## Usage

```text
vlan [-h] [--nodebug] {resolve,probe,mac,find-vlan,check,plan,deploy} ...

vlan probe SWITCH [--l3 L3_SWITCH_NAME_OR_IP]
vlan find-vlan L3_SWITCH_NAME_OR_IP
vlan check SWITCH PORT [--client-ip IP] [--l3 L3_SWITCH] [--vlan-alt 21]
vlan plan DEST_SWITCH [DEST_PORT] [--l3 L3_SWITCH] [--vlan VLAN_ID] [-n COUNT]
vlan deploy DEST_SWITCH [DEST_PORT] [--l3 L3_SWITCH] [--vlan VLAN_ID] [-n COUNT]
# -n COUNT: provision COUNT free VLANs along the same path (default 1; not combinable with --vlan)
```

Commands:

- `resolve`: Resolve a switch name/alias/IP to the final host record the tool will use.
- `probe`: Verify switch connectivity (runs "show version")
- `mac`: Search a switch MAC table for a specific MAC and show where it is learned.
- `find-vlan`: Find the first free VLAN on the selected L3.
- `check`: Live layered client access check on a port (link, counters, MAC/VLAN, L3, optional ARP).
- `plan`: Build a dry-run hop-by-hop VLAN path plan (what would be changed, without applying).
- `deploy`: Execute the hop-by-hop VLAN path changes live on the traced switches.

| flag | what it does |
| --- | --- |
| `-h`, `--help` | Show CLI help. |
| `--nodebug` | Quiet mode: hide live switch connect/command output. Still prints chosen VLAN and the change summary. Live output is on by default. |
| `--l3 L3_SWITCH` | Manually override L3 switch selection. |
| `--vlan VLAN_ID` | Use a fixed VLAN instead of automatic free-VLAN selection in `deploy` and `plan`. |

Notes:

- `DEST_PORT` is optional for `plan`/`deploy`; if omitted, the tool asks the matched L3 switch for `show ip arp <destination IP>` and uses that MAC. Destination self-MAC discovery remains a fallback if ARP does not return a usable MAC.
- In `plan`/`deploy`, if `--vlan` is omitted the tool auto-selects a free VLAN from configured ranges.
- On OLT devices, deploy/trace aborts when downlink resolves to ONU terminal-style interfaces (`gponX/Y:Z`).

## Logs

- Session logs are written to `log_directory` (default: `logs/`).
- Filenames are generated as `<host>_YYYYMMDD_HHMMSS.log`.

## Troubleshooting

- `Required setting ... is missing`: check `.env` variable names and values.
- `Unable to auto-match L3 ...`: provide `--l3` explicitly or add in config.yaml as an override map.
- `Unable to discover L3 trace MAC on VLAN <n>`: verify L3 MAC-table output and that `site.management_vlan` is visible on that device.
- `Vendor driver ... cannot ...`: platform support for that operation is not implemented for the selected vendor.
- Telnet authentication/session errors: verify credentials, access ACLs, and session limits.

## Tests

```powershell
python -m unittest discover -s tests
```
