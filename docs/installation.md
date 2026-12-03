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

For shared hosting, see [Docker deployment](deployment.md). The local server
is intended for a single workstation and listens on loopback. A shared
instance requires an authenticated reverse proxy and network isolation.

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
