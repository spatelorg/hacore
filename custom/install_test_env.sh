#!/usr/bin/env bash
# Test environment for the integrations this fork changes. Versions come from this release's own pins.
# If a new release's tests fail on a missing module, add the package name here.
set -euo pipefail
cd "$(dirname "$0")/.."

packages=(
  SQLAlchemy aiohasupervisor aiousbwatcher bleak bleak-retry-connector bluetooth-adapters
  bluetooth-auto-recovery bluetooth-data-tools dbus-fast fnv-hash-fast ha-silabs-firmware-client habluetooth
  home-assistant-frontend ifaddr matter-ble-proxy matter-python-client psutil-home-assistant pygbl pyroute2 python-otbr-api serialx
  universal-silabs-flasher zeroconf zha zha-quirks
)
pins=()
for package in "${packages[@]}"; do
  if pin=$(grep -m1 -iE "^${package}(\[[^]]*\])?==" requirements_all.txt); then
    pins+=("$pin")
  else
    echo "note: this release no longer pins $package" >&2
  fi
done

uv venv -q --clear .venv
export VIRTUAL_ENV=$PWD/.venv
uv pip install -q -r requirements.txt -r requirements_test.txt -e . -e packages/pytest-homeassistant
uv pip install -q -c homeassistant/package_constraints.txt "${pins[@]}"
.venv/bin/python -m script.translations develop --all >/dev/null
