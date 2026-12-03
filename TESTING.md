# Testing ReSprint

[README](README.md) · [Contributing](CONTRIBUTING.md)

ReSprint tests run against fakes and local Jira, Tempo and Phorge fixtures.
No production account, token or external service is required. Dependency and
browser installation need network access unless already cached.

## Setup

Run commands from the repository root. Install Python development dependencies
with uv and frontend dependencies with npm:

```bash
uv sync --dev --locked
npm ci
```

Python 3.11 or later is supported; the default interpreter is 3.13. CI uses
Node.js 22. Node.js is also needed by Python tests that execute the frontend
duration formatter. Browser tests additionally require Playwright browsers;
Docker smoke tests require Docker, Bash, host `python3` and OpenSSL.

## Test suites

| Suite | Entry points | Infrastructure | Checks |
| --- | --- | --- | --- |
| Python without integration marker | `tests/test_*.py`, excluding `test_demo.py` | Fakes, monkeypatching, temporary files, Flask test clients; Node.js for duration checks | Classification, configuration, client contracts, exports, rendering and error handling. |
| Python integration | [tests/test_demo.py](tests/test_demo.py) | Real HTTP clients, loopback fixture servers, CLI subprocesses | Complete reports, API payloads, pagination, demo lifecycle and isolation. |
| Browser | [tests/e2e/report.spec.js](tests/e2e/report.spec.js) | Playwright browsers and an owned demo process | Navigation, filtering, sorting, charts, details, exports and theme behavior. |
| Docker smoke | [scripts/docker-smoke.sh](scripts/docker-smoke.sh) | Built image, temporary Docker network, Jira/Tempo and Phorge containers | Packaged runtime, assets, web report and its embedded export. |

## Python tests

```bash
# Full Python suite
uv run --locked pytest
# Fast feedback without integration fixture servers and demo subprocesses
uv run --locked pytest -m "not integration"
# Real HTTP clients and CLI/demo integration
uv run --locked pytest -m integration
# Focus on one module
uv run --locked pytest tests/test_analyzer.py
```

The `integration` marker is declared in [pyproject.toml](pyproject.toml) and
applied to `tests/test_demo.py`. Flask test clients in other tests exercise
requests in process without starting a listening web server.

Shared autouse fixtures in [tests/conftest.py](tests/conftest.py) restore the
frontend language and root/application logging levels after each test.

### Local service fixtures

[resprint.demo.demo_services](src/resprint/demo/__init__.py) is a context manager
that starts two threaded HTTP services:

- A Jira fixture that also serves Tempo endpoints.
- A Phorge fixture for Differential reviews and identity lookup.

Each binds to a free port on `127.0.0.1`. The context yields isolated `Settings`
containing fixture URLs and fictional credentials. On exit it shuts down the
servers, joins their threads and closes sockets. The context does not load
production configuration or environment credentials.

The same fixture implementations support Python integration tests, the demo
used by Playwright, and Docker smoke tests. See [the demo guide](docs/demo.md)
for the dataset, supported JQL and standalone fixture commands. These fixtures
model the APIs used by ReSprint; they do not establish compatibility with every
deployed Jira, Tempo or Phorge version.

### Coverage

```bash
uv run --locked pytest --cov --cov-report=term-missing --cov-report=html --cov-report=xml
```

Coverage measures all Python modules under `src/resprint`, including demo code
and unimported modules, with branch measurement enabled. The configured gate is
**97% combined statement/branch coverage**. It is not a branch-only threshold.
CLI subprocess coverage is collected through coverage.py's `subprocess` patch.

Open `htmlcov/index.html` to inspect missing lines and branch destinations;
`coverage.xml` provides machine-readable output. Use the full suite for the
global gate: a focused selection can legitimately fail it. Python coverage does
not measure templates or JavaScript.

## Browser tests

```bash
npx playwright install chromium firefox
# Linux hosts needing browser system libraries:
# npx playwright install --with-deps chromium firefox
npm run minify:check
npm run test:e2e
```

[playwright.config.js](playwright.config.js) starts
`uv run --locked resprint --demo --port 8765` and waits for `/healthz`. Leave
`127.0.0.1:8765` free: existing servers are not reused. The demo ignores `.env`,
`settings.toml` and production tokens, and starts its upstream fixtures on free
loopback ports. Playwright stops the demo process with SIGTERM when finished.

The same scenarios run on desktop Chromium, desktop Firefox and mobile Chromium
with Pixel 7 emulation. Each test has an independent browser context. Tests run
in parallel, with two workers in CI; retries are disabled.

Tests exercise the committed minified assets served by Flask. Regenerate assets
with `npm run assets` after frontend changes, as described in
[CONTRIBUTING.md](CONTRIBUTING.md#frontend-assets).

For debugging and results:

```bash
npm run test:e2e:ui
npx playwright show-report
```

The HTML report is written to `playwright-report/`; failure screenshots and
traces are retained under `test-results/`. Assertions also detect uncaught
JavaScript exceptions and failed asset responses. Mobile emulation verifies
behavior at a small viewport; it does not establish physical-device coverage
or pixel-level visual accuracy.

## Qualify built Python distributions

The shared [qualification workflow](.github/workflows/qualify-distributions.yml)
builds one candidate wheel and sdist and verifies their SHA-256 digests on each
runner before installation. It runs outside the checkout with an isolated home
and PATH, using fictitious data from the installed fixture servers. It checks
metadata, resources and demo on all runners. The full uv tool journey runs on
Linux x86-64 and macOS ARM64 with Python 3.13. Release staging uses the Linux
matrix, which also runs artifact smoke tests on Python 3.11, 3.12 and 3.14.

For a separate native rehearsal, run **CI** manually on the candidate branch
or tag and enable **Qualify Python distributions on macOS and Windows**.
The distribution job builds a candidate from the selected ref and runs on
macOS ARM64, macOS Intel and Windows x64 using Python 3.13. Its result is
independent of release staging. On Windows, the smoke test terminates the
process tree during cleanup. POSIX jobs also assert the application exit code
on SIGTERM.

To reproduce the full journey locally, use uv and a Python environment with
pip installed. Keep port 5000 available for the post-upgrade bare command.
Use an absolute path for `repo` and run the first commands from its checkout:

```bash
repo="$PWD"
scratch=$(mktemp -d)
mkdir "$scratch/source" "$scratch/previous"
git archive HEAD | tar -xf - -C "$scratch/source"
git archive HEAD | tar -xf - -C "$scratch/previous"
uv build --no-sources --out-dir "$scratch/dist" "$scratch/source"
uv version 0.0.0 --frozen --project "$scratch/previous"
uv build --wheel --no-sources --out-dir "$scratch/upgrade" "$scratch/previous"
uv venv --seed --python 3.13 "$scratch/qualifier"
"$scratch/qualifier/bin/python" "$repo/scripts/qualify-distributions.py" \
  "$scratch/dist" "$scratch/source" --upgrade-from "$scratch/upgrade/"*.whl
```

The version `0.0.0` is a synthetic upgrade fixture built from a separate
source snapshot. It proves installation changes, successful report generation
after upgrade and reinstall, and preservation of profiles, secrets,
certificates and exports. It does not represent migration from an older
product configuration format. The tool commands resolve from an isolated
wheelhouse. Public dependencies are fetched from PyPI, while the two ReSprint
wheels come from the build. Neither PyPI nor TestPyPI receives an upload.

## Docker smoke tests

```bash
docker build -t resprint:local .
bash scripts/docker-smoke.sh resprint:local
```

The smoke script creates a temporary configuration, an ephemeral test CA and a dedicated Docker
network. It starts Jira/Tempo and Phorge fixture containers from the same image,
then starts the application with fictional tokens and a read-only configuration
mount. Upstream fixtures listen on port 8000 inside their containers; the web
application publishes container port 5000 on a free host loopback port.

Checks cover UID 10001, CLI availability, health probes, bundled assets,
participant selection, a web report and its embedded JSON export. Assertions include pagination totals, out-of-sprint issues and review
readiness. No real Jira, Tempo or Phorge service is contacted.

An EXIT trap prints service logs on failure and removes service containers,
the temporary network and temporary files. The built image remains available.
See [Docker deployment](docs/deployment.md) for normal application hosting.

## Continuous integration

[.github/workflows/ci.yml](.github/workflows/ci.yml) runs on pushes and pull
requests targeting `dev` or `release/**`, and on manual dispatch. Dependencies
are installed from `uv.lock` and `package-lock.json`. Pull requests and pushes
that change the release manifest run the full suite. Ordinary pushes run the
demo and web smoke tests on Python 3.14. A manual CI dispatch runs the full
suite and distribution qualification.

| Job | Environment | Checks and artifacts |
| --- | --- | --- |
| Quality | Ubuntu, default Python, Node.js 22 | Ruff format/lint and minified asset consistency; five-minute timeout. |
| Python | Ubuntu, Python 3.11/3.13/3.14, Node.js 22 | Full suite and JUnit reports on all versions, plus the coverage gate and XML/HTML coverage reports on Python 3.14. |
| Browser | Ubuntu, default Python, Node.js 22, Chromium/Firefox | Playwright scenarios; HTML report and failure traces/screenshots. |
| Docker | Ubuntu and Docker | Image build and smoke script against local fixtures. |
| Distribution qualification | Linux x86-64 by default; macOS ARM64, macOS Intel and Windows x64 on request | Release staging uses Linux. Manual CI dispatch can select the native matrix. |

Python, browser and Docker jobs have ten-minute timeouts. Python and browser
artifacts are retained for 14 days, including on failure when produced. Newer
PR runs cancel superseded runs for the same PR. Push runs are independent. Repository permissions are
read-only; CI checks generated assets without committing changes.

Git hooks run Ruff, pytest and relevant minified-asset checks, and reject `.env`
commits. They do not run the browser or Docker suites. See
[.pre-commit-config.yaml](.pre-commit-config.yaml) for their exact triggers.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| `node` missing during Python tests | Install Node.js; CI uses version 22. |
| Socket permission error in integration tests | Run in an environment permitting loopback listeners. Use `-m "not integration"` for work that does not need this suite. |
| Playwright browser executable or libraries missing | Run the browser installation command above; Linux may require `--with-deps`. |
| Playwright server startup fails | Free port 8765 and inspect the demo startup output. An existing server is deliberately not reused. |
| Minified assets differ from sources | Run `npm run assets` and include generated files with the source change. |
| Coverage fails for one test module | Run plain pytest for focused feedback and the full coverage command for the gate. |
| Docker smoke startup fails | Check Docker availability, host `python3`, and the service logs printed by the script. |
