# Install ReSprint

[Back to README](../README.md)

## Install from PyPI

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and use a
Python version supported by the distribution (minimum 3.11). Python 3.13 is
the reference for the complete tool lifecycle. uv can provision Python.

Try [ReSprint on PyPI](https://pypi.org/project/resprint/) with fictional Jira,
Tempo and Phorge data and no credentials.

```bash
uvx resprint --demo
```

Open [localhost:5000](http://127.0.0.1:5000/) and use Ctrl+C to stop. If the
port is occupied, use `uvx resprint --demo --port 5001`.

Install the stable release for regular use.

```bash
uv tool install resprint
resprint --version
```

If your shell cannot find the installed command, run `uv tool update-shell`
and open a fresh shell.

Run `resprint` to start the local web interface. On first launch, ReSprint
prints the expected profile path if the file is missing. The
[configuration guide](configuration.md) shows a local
`settings.toml` with an optional plaintext token and the managed deployment
variant using environment variables. It also covers dotenv priority, file
permissions and custom certificate authorities.

The local server listens on loopback and is intended for a single workstation.
For shared hosting, see [Linux server installation](#install-on-a-linux-server)
or [Docker deployment](deployment.md).

## Install on a Linux server

On a Linux host with systemd and Python 3.11 or later, install ReSprint with
the `server` extra, which adds Gunicorn. Make sure your Python installation
includes `venv` and `pip`. Replace `VERSION` with the PyPI release you want
to deploy.

```bash
sudo useradd --system --user-group --no-create-home resprint
sudo install -d -o root -g resprint -m 0750 /etc/resprint
sudo python3 -m venv /opt/resprint/venv
sudo /opt/resprint/venv/bin/python -m pip install 'resprint[server]==VERSION'
```

Set up `/etc/resprint/settings.toml` with owner `root:resprint` and mode
`0640`. Create `/etc/resprint/credentials.env` owned by root with mode
`0600`. Add `JIRA_API_TOKEN` and, if enabled, `PHORGE_API_TOKEN` to that file
as `KEY=value` entries. See the [configuration guide](configuration.md) for
profile settings, credentials and custom certificate authorities.

Save this unit as `/etc/systemd/system/resprint.service`.

```ini
[Unit]
Description=ReSprint

[Service]
User=resprint
Group=resprint
Environment=RESPRINT_CONFIG=/etc/resprint/settings.toml
EnvironmentFile=/etc/resprint/credentials.env
ExecStart=/opt/resprint/venv/bin/gunicorn --bind 127.0.0.1:5000 --workers 2 --timeout 300 --no-control-socket resprint.frontend.wsgi:create_application()
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now resprint.service
curl --fail http://127.0.0.1:5000/healthz
sudo journalctl -u resprint.service
```

The health endpoint checks that the web process responds independently of
Jira, Tempo and Phorge. For users to access the service, put it behind an
authenticated HTTPS reverse proxy on the same host and keep Gunicorn bound
to loopback. Allow enough time at the proxy for report generation and omit
query strings from its access logs. Viewers use the configured Jira account's
permissions.

To update, install the new pinned version in the same virtual environment,
run `sudo systemctl restart resprint.service` and check `/healthz` again.

## Install a GitHub release wheel

To try a prerelease or install a specific GitHub build, download the wheel
from a published [GitHub Release](https://github.com/nico97118/ReSprint/releases)
that includes Python distributions. Use the exact downloaded filename below.

```bash
uvx --from ./resprint-VERSION-py3-none-any.whl resprint --demo
uv tool install ./resprint-VERSION-py3-none-any.whl
```

## Update or uninstall

For a PyPI installation, run `uv tool upgrade resprint`.
If you installed a release wheel directly, update by installing the new wheel
with `uv tool install --force ./resprint-VERSION-py3-none-any.whl`.
Use `uv tool uninstall resprint` to remove the tool. Your configuration, CA
files, secrets and exported reports remain where you stored them. To remove
a profile too, deliberately delete its files after backing up anything you
want to keep.

## Platform qualification

| Platform | Qualification |
| --- | --- |
| Linux x86-64 and macOS ARM64 | Required distribution qualification for GitHub release staging. The Python 3.13 job covers the full uv lifecycle. |
| macOS Intel and Windows x86-64 | Advisory artifact smoke test. |
| Linux ARM64 and FreeBSD | Future native qualification. |

See the [test matrix](../TESTING.md#qualify-built-python-distributions) for
runner and Python coverage. The same wheel and sdist are exercised across the matrix.

## Run from a checkout

To run the demo from source before installing a release:

```bash
git clone https://github.com/nico97118/ReSprint.git
cd ReSprint
uv run --locked --no-dev resprint --demo
```

Use [CONTRIBUTING.md](../CONTRIBUTING.md) to set up the development environment
and run the source tests.
