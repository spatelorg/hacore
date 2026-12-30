#!/usr/bin/env bash
# Boot the official Home Assistant image with the bundle and check that every custom part is really in use.
set -euo pipefail

bundle=$(cd "$1" && pwd)
read_bundle() { python3 -c "import json,sys;b=json.load(open('$bundle/bundle.json'));print($1)"; }
release=$(read_bundle "b['release']")
components=$(read_bundle "' '.join(b['components'])")
want=$(read_bundle "b['frontend']['version']")

config=$(mktemp -d)
cp -R "$bundle/custom_components" "$config/"
cat > "$config/configuration.yaml" <<'YAML'
http:
frontend:
history:
energy:
logger:
  default: info
YAML

name=ha-custom-smoke-$$
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" -p 127.0.0.1:18123:8123 -v "$config:/config" "ghcr.io/home-assistant/home-assistant:$release" >/dev/null

fail() { echo "::error::$1"; docker logs "$name" 2>&1 | grep -E 'ERROR|WARNING|Traceback' -A8 | tail -60; exit 1; }

for _ in $(seq 60); do
  code=$(curl -s -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:18123/manifest.json || true)
  [ "$code" = 200 ] && break
  sleep 3
done
[ "$code" = 200 ] || fail "Home Assistant did not start"

got=$(cat "$config/custom_components/frontend/hass_frontend/custom-release.txt")
[ "$got" = "$want" ] || fail "dashboard is $got, expected $want"

page=$(curl -sL http://127.0.0.1:18123/)
# A new instance answers with its onboarding page, which comes from the same folder.
script=$(grep -oE 'frontend_latest/[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.js' <<<"$page" | head -1)
[ -n "$script" ] && [ -f "$config/custom_components/frontend/hass_frontend/$script" ] || fail "the custom dashboard is not being served"
curl -sf -o /dev/null "http://127.0.0.1:18123/$script" || fail "$script does not load"

here=$(cd "$(dirname "$0")" && pwd)
docker exec -i "$name" python3 - < "$here/smoke_client.py" || fail "the smoke test client failed"

logs=$(docker logs "$name" 2>&1)
grep -q 'Setup of domain energy took' <<<"$logs" || fail "energy did not set up"
for component in $components; do
  grep -q "We found a custom integration $component " <<<"$logs" || fail "$component is not loaded from the bundle"
  # Import every platform: matter has no config entry here, so it would otherwise stay unloaded.
  docker exec -w /config "$name" python3 -c "
import importlib, pathlib, sys
sys.path.insert(0, '/config')
for path in sorted(pathlib.Path('custom_components/$component').rglob('*.py')):
    importlib.import_module('.'.join(path.with_suffix('').parts).removesuffix('.__init__'))
" || fail "$component does not import"
done
if grep -E 'ERROR' <<<"$logs" | grep -E "custom_components\.|homeassistant\.(setup|loader|config)"; then
  fail "errors while starting"
fi
echo "Home Assistant $release started with: $components, dashboard $got"
