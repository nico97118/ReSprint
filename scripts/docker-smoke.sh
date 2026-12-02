#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
image=${1:-resprint:local}
scratch=$(mktemp -d)
network="resprint-${scratch##*/}"
container=
jira=
phorge=

cleanup() {
  local status=$?
  if (( status != 0 )); then
    for service in "$container" "$jira" "$phorge"; do
      if [[ -n "$service" ]]; then docker logs "$service" >&2 || true; fi
    done
  fi
  for service in "$container" "$jira" "$phorge"; do
    if [[ -n "$service" ]]; then docker rm -f "$service" >/dev/null || true; fi
  done
  docker network rm "$network" >/dev/null 2>&1 || true
  rm -rf "$scratch"
}
trap cleanup EXIT

chmod 755 "$scratch"
cat > "$scratch/settings.toml" <<'TOML'
[jira]
base_url = "https://jira:8000"
project_key = "ABC"
ca_bundle = "fixture-ca.pem"
[resprint]
hours_per_day = 7.5
out_of_sprint_analysis = true
[phorge]
enabled = true
jira_fields = ["customfield_reviews"]
base_url = "https://phorge:8000"
ca_bundle = "/app/fixture-ca.pem"
TOML
chmod 644 "$scratch/settings.toml"

cat > "$scratch/openssl.cnf" <<'CONF'
[req]
prompt = no
distinguished_name = subject
x509_extensions = extensions
[subject]
CN = ReSprint smoke fixture
[extensions]
subjectAltName = DNS:jira,DNS:phorge
basicConstraints = critical,CA:true
keyUsage = critical,digitalSignature,keyEncipherment,keyCertSign
CONF
openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -config "$scratch/openssl.cnf" -keyout "$scratch/fixture-key.pem" \
  -out "$scratch/fixture-ca.pem" >/dev/null 2>&1
chmod 644 "$scratch/fixture-key.pem" "$scratch/fixture-ca.pem"

docker run --rm "$image" resprint --help > "$scratch/help.txt"
grep -Fq -- '--demo' "$scratch/help.txt"
docker run --rm "$image" python -c '
import os
from pathlib import Path
assert os.getuid() == 10001
assert not any(Path("/app", name).exists() for name in
               (".env", "settings.toml", "setting.toml", "profile.toml", "fixture-ca.pem", "fixture-key.pem"))
assert not {"JIRA_API_TOKEN", "PHORGE_API_TOKEN"} & os.environ.keys()
'

docker network create "$network" >/dev/null
fixture_server='
import importlib, sys
from werkzeug.serving import run_simple
fixture = sys.argv[1]
module = importlib.import_module(f"resprint.demo.mock_{fixture}")
app = getattr(module, f"create_mock_{fixture}")()
run_simple("0.0.0.0", 8000, app, threaded=True,
           ssl_context=("/fixtures/ca.pem", "/fixtures/key.pem"))
'

for fixture in jira phorge; do
  id=$(docker run -d --network "$network" --no-healthcheck --network-alias "$fixture" \
    --mount "type=bind,source=$scratch/fixture-ca.pem,target=/fixtures/ca.pem,readonly" \
    --mount "type=bind,source=$scratch/fixture-key.pem,target=/fixtures/key.pem,readonly" \
    "$image" python -c "$fixture_server" "$fixture")
  if [[ "$fixture" == jira ]]; then jira=$id; else phorge=$id; fi
done

# Wait for fixtures before asking the packaged application to generate a report.
docker run --rm -i --network "$network" \
  --mount "type=bind,source=$scratch/fixture-ca.pem,target=/fixtures/ca.pem,readonly" \
  "$image" python - <<'PY'
import ssl
import time
import urllib.error
import urllib.request

context = ssl.create_default_context(cafile='/fixtures/ca.pem')
for name in ('jira', 'phorge'):
    deadline = time.monotonic() + 20
    while True:
        try:
            with urllib.request.urlopen(f'https://{name}:8000/healthz', context=context, timeout=1) as response:
                assert response.read() == b'ok'
            break
        except (OSError, urllib.error.URLError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.2)
PY

runtime_args=(
  --network "$network"
  --env JIRA_API_TOKEN=resprint-demo
  --env PHORGE_API_TOKEN=resprint-demo
  --mount "type=bind,source=$scratch/settings.toml,target=/app/settings.toml,readonly"
  --mount "type=bind,source=$scratch/fixture-ca.pem,target=/app/fixture-ca.pem,readonly"
)
container=$(docker run -d "${runtime_args[@]}" --health-interval 1s \
  --publish 127.0.0.1::5000 "$image")
url="http://$(docker port "$container" 5000/tcp)"
python3 - "$url" <<'PY'
import json
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser

url = sys.argv[1]
deadline = time.monotonic() + 30
while True:
    try:
        with urllib.request.urlopen(url + '/healthz', timeout=3) as response:
            assert response.read() == b'ok'
        break
    except (OSError, urllib.error.URLError):
        if time.monotonic() >= deadline:
            raise
        time.sleep(0.2)

for asset in ('min/common.min.css', 'min/table.min.js', 'vendor/chartjs/chart.umd.js'):
    with urllib.request.urlopen(url + '/assets/' + asset, timeout=3) as response:
        assert response.read(), asset

with urllib.request.urlopen(url + '/', timeout=10) as response:
    assert 'Sprint de démonstration' in response.read().decode()
with urllib.request.urlopen(url + '/participants?sprint_id=456&tempo_team_id=42', timeout=10) as response:
    assert 'Alice Martin' in response.read().decode()
with urllib.request.urlopen(url + '/report?sprint_id=456&tempo_team_id=42', timeout=30) as response:
    report = response.read().decode()
assert 'À clôturer' in report
assert 'Équipe architecture' in report
assert 'issue-review-warning' in report

class ExportParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_export = False
        self.data = ''
    def handle_starttag(self, tag, attrs):
        self.in_export = tag == 'script' and dict(attrs).get('id') == 'report-export-json'
    def handle_endtag(self, tag):
        if tag == 'script':
            self.in_export = False
    def handle_data(self, data):
        if self.in_export:
            self.data += data

parser = ExportParser()
parser.feed(report)
data = json.loads(parser.data)
heavy = next(item for item in data['completed'] if item['key'] == 'ABC-12')
assert heavy['total_seconds'] == 111600
assert len(heavy['comments']) == 3
assert [item['key'] for item in data['out_of_sprint']] == ['ABC-11']
reviews = {item['id']: item for item in data['code_reviews']['items']}
assert reviews[102]['ready_to_close'] is True
assert reviews[103]['pending_required_approval_count'] == 1
assert reviews[108]['issue_keys'] == ['ABC-8']
assert reviews[109]['state'] == 'unknown'
assert 110 not in reviews
PY

for (( attempt=0; attempt<20; attempt++ )); do
  health=$(docker inspect --format '{{.State.Health.Status}}' "$container")
  if [[ "$health" == healthy ]]; then break; fi
  sleep 1
done
test "$health" = healthy
docker run --rm "${runtime_args[@]}" "$image" \
  resprint --sprint-id 456 --tempo-team-id 42 --format json > "$scratch/report.json"
python3 - "$scratch/report.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding='utf-8') as stream:
    report = json.load(stream)
assert len(report['completed']) == 4
assert len(report['code_reviews']['items']) == 8
assert report['code_reviews']['counts']['unknown'] == 1
PY
docker stop --time 10 "$container" >/dev/null
test "$(docker inspect --format '{{.State.ExitCode}}' "$container")" = 0
docker rm "$container" >/dev/null
container=

# Recreate Gunicorn with the same CA and an explicit, read-only TOML.
python3 - "$scratch" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1])
configuration = (root / "settings.toml").read_text()
for section in ("jira", "phorge"):
    header = f"[{section}]\n"
    configuration = configuration.replace(header, header + 'api_token = "resprint-demo"\n')
(root / "profile.toml").write_text(configuration)
PY
chmod 644 "$scratch/profile.toml"
cp "$scratch/profile.toml" "$scratch/profile.before"
cp "$scratch/fixture-ca.pem" "$scratch/ca.before"
for attempt in initial replacement; do
  echo "Checking the $attempt container with the same mounted profile and CA"
  container=$(docker run -d --network "$network" --env RESPRINT_CONFIG=/app/profile.toml \
    --mount "type=bind,source=$scratch/profile.toml,target=/app/profile.toml,readonly" \
    --mount "type=bind,source=$scratch/fixture-ca.pem,target=/app/fixture-ca.pem,readonly" \
    "$image")
  docker exec -i "$container" python - <<'PY'
import time
import urllib.request

base = "http://127.0.0.1:5000"
deadline = time.monotonic() + 20
while True:
    try:
        with urllib.request.urlopen(base + "/healthz", timeout=1) as response:
            assert response.read() == b"ok"
        break
    except OSError:
        if time.monotonic() >= deadline:
            raise
        time.sleep(0.2)
with urllib.request.urlopen(base + "/report?sprint_id=456&tempo_team_id=42", timeout=30) as response:
    html = response.read().decode("utf-8")
    assert "À clôturer" in html and "Équipe architecture" in html
    assert "resprint-demo" not in html
PY
  docker stop --time 10 "$container" >/dev/null
  test "$(docker inspect --format '{{.State.ExitCode}}' "$container")" = 0
  docker rm "$container" >/dev/null
  container=
done
cmp "$scratch/profile.before" "$scratch/profile.toml"
cmp "$scratch/ca.before" "$scratch/fixture-ca.pem"
echo "Docker smoke passed: non-root Gunicorn, TLS fixtures, env and TOML tokens, exports and container replacement."
