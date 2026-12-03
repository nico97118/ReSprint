"""Inspect the built artifacts and smoke-test each install outside the checkout."""

import argparse
import email
import hashlib
import json
import os
import platform
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
import urllib.request
import zipfile
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path

UV = shutil.which("uv")
UVX = shutil.which("uvx")
REPORT_PATH = "/report?sprint_id=456&tempo_team_id=42"
TOKEN = "resprint-demo"
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def check_contents(wheel, sdist, source_dir):
    project = tomllib.loads((source_dir / "pyproject.toml").read_text())["project"]
    source = source_dir / "src"
    package_files = {
        file.relative_to(source).as_posix()
        for file in (source / "resprint").rglob("*")
        if file.is_file() and "__pycache__" not in file.parts
    }
    for prefix in ("resprint/frontend/templates/", "resprint/frontend/static/"):
        assert any(p.startswith(prefix) for p in package_files), prefix
    version = subprocess.check_output(
        [UV, "--no-config", "version", "--short", "--project", source_dir], text=True
    ).strip()
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        dist_info = f"resprint-{version}.dist-info"
        expected = package_files | {
            f"{dist_info}/{name}"
            for name in (
                "METADATA",
                "WHEEL",
                "entry_points.txt",
                "RECORD",
                "licenses/LICENSE",
                "licenses/NOTICE",
            )
        }
        assert names == expected, {
            "missing": expected - names,
            "extra": names - expected,
        }
        metadata = email.message_from_bytes(archive.read(f"{dist_info}/METADATA"))
        assert metadata["Name"] == project["name"]
        assert metadata["Version"] == version
        assert metadata["Requires-Python"] == project["requires-python"]
        assert metadata["License-Expression"] == "Apache-2.0"
        assert set(metadata.get_all("License-File")) == {"LICENSE", "NOTICE"}
        dependencies = {
            entry.split(";", 1)[0].strip()
            for entry in metadata.get_all("Requires-Dist")
        }
        assert dependencies == set(project["dependencies"]) | set(
            project["optional-dependencies"]["server"]
        ), dependencies
        entry_points = archive.read(f"{dist_info}/entry_points.txt").decode()
        assert "resprint = resprint.cli:main" in entry_points

    expected = {f"src/{name}" for name in package_files} | {
        ".env.example",
        ".gitignore",
        "AUTHORS.md",
        "LICENSE",
        "NOTICE",
        "README.md",
        "settings.toml.example",
        "pyproject.toml",
        "PKG-INFO",
    }
    prefix = f"resprint-{version}/"
    with tarfile.open(sdist) as archive:
        members = archive.getmembers()
        assert all(
            member.isfile() and member.name.startswith(prefix) for member in members
        )
        names = {member.name.removeprefix(prefix) for member in members}
        assert names == expected, {
            "missing": expected - names,
            "extra": names - expected,
        }
        metadata = email.message_from_bytes(
            archive.extractfile(f"{prefix}PKG-INFO").read()
        )
        assert metadata["Name"] == project["name"]
        assert metadata["Version"] == version
    return version


class ReportFooter(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_footer = False
        self.text = ""

    def handle_starttag(self, tag, attrs):
        if tag == "footer" and ("class", "page-footer") in attrs:
            self.in_footer = True

    def handle_endtag(self, tag):
        if tag == "footer":
            self.in_footer = False

    def handle_data(self, data):
        if self.in_footer:
            self.text += data


def isolated_environment(root):
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("UV_", "PIP_", "PYTHON", "XDG_"))
        and key
        not in {
            "VIRTUAL_ENV",
            "JIRA_API_TOKEN",
            "PHORGE_API_TOKEN",
            "RESPRINT_CONFIG",
            "CONDA_PREFIX",
            "REQUESTS_CA_BUNDLE",
            "CURL_CA_BUNDLE",
            "SSL_CERT_FILE",
            "SSL_CERT_DIR",
            "NETRC",
        }
    }
    for key in (
        "HOME",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "XDG_DATA_HOME",
        "XDG_CACHE_HOME",
        "XDG_BIN_HOME",
    ):
        directory = root / key.lower()
        directory.mkdir()
        env[key] = str(directory)
    # Keep Git and the checkout off PATH. uvx's POSIX launcher uses these two
    # standard utilities to find its interpreter in the isolated cache.
    if os.name == "nt":
        env["PATH"] = str(Path(env["SYSTEMROOT"]) / "System32")
    else:
        bin_dir = root / "runtime-bin"
        bin_dir.mkdir()
        for name in ("dirname", "realpath"):
            executable = shutil.which(name)
            if executable:
                (bin_dir / name).symlink_to(executable)
        env["PATH"] = str(bin_dir)
    env["NO_PROXY"] = "*"
    env["UV_NO_CONFIG"] = "1"
    env["UV_CACHE_DIR"] = str(root / "uv-cache")
    return env


def run(args, cwd, env, *, capture=False, check=True):
    return subprocess.run(
        args,
        cwd=cwd,
        env=env,
        check=check,
        timeout=180,
        text=True,
        capture_output=capture,
    )


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def fetch(url, timeout=15):
    with HTTP.open(url, timeout=timeout) as result:
        return result.read().decode("utf-8")


@contextmanager
def http_process(command, url, cwd, env, *, stop=None, group=False):
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as log:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=group,
        )
        try:
            deadline = time.monotonic() + 20
            while process.poll() is None:
                try:
                    if fetch(url + "/healthz", timeout=1) == "ok":
                        break
                except OSError:
                    pass
                if time.monotonic() >= deadline:
                    raise RuntimeError(f"Timed out starting {command[0]}")
                time.sleep(0.1)
            else:
                raise RuntimeError(
                    f"Server exited before readiness: {process.returncode}"
                )
            yield url
        except Exception:
            log.seek(0)
            print("".join(log.readlines()[-35:]), file=sys.stderr)
            raise
        finally:
            if process.poll() is None:
                if group:
                    os.killpg(process.pid, signal.SIGTERM)
                elif os.name == "nt":
                    # The console-script launcher can own a separate Python process.
                    run(
                        [
                            Path(env["SYSTEMROOT"]) / "System32/taskkill.exe",
                            "/T",
                            "/F",
                            "/PID",
                            str(process.pid),
                        ],
                        cwd,
                        env,
                        capture=True,
                    )
                else:
                    process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    if group:
                        os.killpg(process.pid, signal.SIGKILL)
                    else:
                        process.kill()
                    process.wait(timeout=5)
                    raise
            if stop is not None and os.name != "nt":
                assert process.returncode == stop, (command[0], process.returncode)


def report(url, version, *, full=False):
    html = fetch(url + REPORT_PATH)
    assert "ABC-" in html
    footer = ReportFooter()
    footer.feed(html)
    assert footer.text.strip() == f"ReSprint {version}", footer.text
    if full:
        assert "À clôturer" in html and "Équipe architecture" in html
        assert TOKEN not in html
        assert "Alice Martin" in fetch(
            url + "/participants?sprint_id=456&tempo_team_id=42"
        )
    assert fetch(url + "/assets/min/common.min.css")
    assert fetch(url + "/assets/min/report.min.js")
    return html


def app(command, version, cwd, env, *, full=False, default_port=False):
    port = 5000 if default_port else free_port()
    if not default_port:
        command = [*command, "--port", str(port)]
    with http_process(
        command,
        f"http://127.0.0.1:{port}",
        cwd,
        env,
        stop=143,
    ) as url:
        return report(url, version, full=full)


def verify_version(command, version, cwd, env):
    result = run([*command, "--version"], cwd, env, capture=True)
    assert result.stdout.strip() == f"ReSprint {version}"
    assert not result.stderr


def install(artifact, root, env):
    venv = root / ".venv"
    run([UV, "venv", "--python", sys.executable, venv], root, env)
    if os.name == "nt":
        python = venv / "Scripts/python.exe"
        cli = python.with_name("resprint.exe")
    else:
        python = venv / "bin/python"
        cli = python.with_name("resprint")
    run([UV, "pip", "install", "--no-sources", "--python", python, artifact], root, env)
    return python, cli


def smoke(artifact, version, source, previous=None):
    with tempfile.TemporaryDirectory() as path:
        root = Path(path)
        env = isolated_environment(root)
        python, cli = install(artifact, root, env)
        installed = run(
            [
                python,
                "-c",
                "from importlib.metadata import version; print(version('resprint'))",
            ],
            root,
            env,
            capture=True,
        ).stdout.strip()
        assert installed == version, (installed, version)
        assert "--demo" in run([cli, "--help"], root, env, capture=True).stdout
        verify_version([cli], version, root, env)
        app([cli, "--demo"], version, root, env)
        if previous:
            tool_journey(root, env, python, cli, artifact, previous, source, version)
            print(
                "Qualified uvx demo, tool install, upgrade, uninstall and reinstall",
                flush=True,
            )


def profile(jira, phorge, *, tokens):
    token = f'api_token = "{TOKEN}"\n' if tokens else ""
    return (
        f'[jira]\nbase_url = "{jira}"\nproject_key = "ABC"\n'
        f'ca_bundle = "fixture-ca.pem"\n{token}'
        f'\n[phorge]\nenabled = true\nbase_url = "{phorge}"\n'
        f'jira_fields = ["customfield_reviews"]\n{token}'
    )


def check_configured_paths(cli, cwd, env, user_config, settings, ca, version):
    other = cwd.parent / "other profile"
    other.mkdir()
    (other / "fixture-ca.pem").write_bytes(ca)
    explicit = other / "alternate.toml"
    explicit.write_text(settings, encoding="utf-8")
    (other / ".env").write_text(f"JIRA_API_TOKEN={TOKEN}\nPHORGE_API_TOKEN={TOKEN}\n")
    # Explicit profile wins over both user configuration and RESPRINT_CONFIG.
    explicit_env = env | {"RESPRINT_CONFIG": str(cwd / "missing.toml")}
    app([cli, "--config", explicit], version, cwd, explicit_env, full=True)
    app([cli], version, cwd, env | {"RESPRINT_CONFIG": str(explicit)}, full=True)

    # Legacy fallback is tested before a user profile is created.
    assert not user_config.exists()
    legacy = cwd / "setting.toml"
    legacy_ca = cwd / "fixture-ca.pem"
    legacy.write_text(settings, encoding="utf-8")
    legacy_ca.write_bytes(ca)
    tokens = {"JIRA_API_TOKEN": TOKEN, "PHORGE_API_TOKEN": TOKEN}
    app([cli], version, cwd, env | tokens, full=True)
    legacy.unlink()
    legacy_ca.unlink()


def tool_journey(root, env, python, cli, candidate, previous, source_dir, version):
    cwd = root / "outside checkout"
    cwd.mkdir()
    user_config = Path(
        run(
            [
                python,
                "-c",
                "from platformdirs import user_config_path; "
                'print(user_config_path("resprint", appauthor=False))',
            ],
            cwd,
            env,
            capture=True,
        ).stdout.strip()
    )
    assert user_config.is_relative_to(root), user_config
    print(f"Native profile directory: {user_config.relative_to(root)}", flush=True)
    ca = Path(
        run(
            [python, "-c", "import certifi; print(certifi.where())"],
            cwd,
            env,
            capture=True,
        ).stdout.strip()
    ).read_bytes()

    missing = run([cli], cwd, env, capture=True, check=False)
    assert missing.returncode == 1
    assert str(user_config / "settings.toml") in missing.stderr
    assert "resprint --demo" in missing.stderr and "Traceback" not in missing.stderr

    wheelhouse = root / "wheelhouse"
    wheelhouse.mkdir()
    dependencies = root / "runtime.txt"
    project = tomllib.loads((source_dir / "pyproject.toml").read_text())["project"]
    dependencies.write_text("\n".join(project["dependencies"]) + "\n", encoding="utf-8")
    run(
        [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--disable-pip-version-check",
            "--index-url",
            "https://pypi.org/simple",
            "--only-binary=:all:",
            "--dest",
            wheelhouse,
            "-r",
            dependencies,
        ],
        cwd,
        env | {"PIP_CONFIG_FILE": os.devnull},
    )
    shutil.copy2(previous, wheelhouse)
    tool_bin = root / "tool-bin"
    tool = tool_bin / ("resprint.exe" if os.name == "nt" else "resprint")
    tools_env = env | {
        "UV_TOOL_DIR": str(root / "uv-tools"),
        "UV_TOOL_BIN_DIR": str(tool_bin),
        "UV_PYTHON": sys.executable,
        "UV_PYTHON_DOWNLOADS": "never",
        "UV_OFFLINE": "1",
        "UV_FIND_LINKS": str(wheelhouse),
        "UV_PRERELEASE": "allow",
        "PATH": os.pathsep.join(filter(None, (str(tool_bin), env["PATH"]))),
    }
    run([UV, "tool", "install", "--no-index", "resprint"], cwd, tools_env)
    verify_version([tool], "0.0.0", cwd, tools_env)

    ports = [free_port(), free_port()]
    assert ports[0] != ports[1]
    jira, phorge = [f"http://127.0.0.1:{port}" for port in ports]
    with (
        http_process(
            [python, "-m", "resprint.demo.mock_jira", "--port", str(ports[0])],
            jira,
            cwd,
            env,
        ),
        http_process(
            [python, "-m", "resprint.demo.mock_phorge", "--port", str(ports[1])],
            phorge,
            cwd,
            env,
        ),
    ):
        check_configured_paths(
            cli,
            cwd,
            env,
            user_config,
            profile(jira, phorge, tokens=False),
            ca,
            version,
        )

        user_config.mkdir(parents=True)
        settings = user_config / "settings.toml"
        certificate = user_config / "fixture-ca.pem"
        secrets = user_config / ".env"
        export = cwd / "review.json"
        settings.write_text(profile(jira, phorge, tokens=True), encoding="utf-8")
        certificate.write_bytes(ca)
        secrets.write_text("# Retain this profile-local file\n", encoding="utf-8")
        html = app([tool], "0.0.0", cwd, tools_env, full=True)
        _, marker, payload = html.partition('id="report-export-json">')
        assert marker, "Missing JSON export in the web report"
        exported_json = payload.split("</script>", 1)[0]
        assert len(json.loads(exported_json)["completed"]) == 4
        export.write_text(exported_json, encoding="utf-8")
        protected = {
            file: file.read_bytes() for file in (settings, certificate, secrets, export)
        }

        shutil.copy2(candidate, wheelhouse)
        uvx_env = tools_env | {"UV_TOOL_DIR": str(root / "uvx-tools")}
        verify_version(
            [UVX, "--quiet", "--no-index", "--from", candidate, "resprint"],
            version,
            cwd,
            uvx_env,
        )
        demo_port = free_port()
        with http_process(
            [UVX, "--no-index", "resprint", "--demo", "--port", str(demo_port)],
            f"http://127.0.0.1:{demo_port}",
            cwd,
            uvx_env,
            group=True,
        ) as url:
            report(url, version)
        run([UV, "tool", "upgrade", "--no-index", "resprint"], cwd, tools_env)
        verify_version([tool], version, cwd, tools_env)
        app([tool], version, cwd, tools_env, full=True, default_port=True)
        run([UV, "tool", "uninstall", "resprint"], cwd, tools_env)
        assert not tool.exists()
        assert all(
            file.read_bytes() == contents for file, contents in protected.items()
        )
        run([UV, "tool", "install", "--no-index", "resprint"], cwd, tools_env)
        verify_version([tool], version, cwd, tools_env)
        app([tool], version, cwd, tools_env, full=True)
        run([UV, "tool", "install", "--no-index", "--force", candidate], cwd, tools_env)
        verify_version([tool], version, cwd, tools_env)
        assert all(
            file.read_bytes() == contents for file, contents in protected.items()
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--upgrade-from", type=Path)
    parser.add_argument("--verify-checksums", action="store_true")
    args = parser.parse_args()
    (wheel,) = args.dist.resolve().glob("*.whl")
    (sdist,) = args.dist.resolve().glob("*.tar.gz")
    if args.verify_checksums:
        expected = []
        for artifact in (wheel, sdist):
            with artifact.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            expected.append(f"{digest}  {artifact.name}")
        manifest = (wheel.parent / "SHA256SUMS").read_text().splitlines()
        assert sorted(manifest) == sorted(expected), (
            "Artifact checksum verification failed"
        )
    source = args.source.resolve()
    version = check_contents(wheel, sdist, source)
    if args.upgrade_from:
        if os.name == "nt":
            parser.error("The full uv tool journey currently requires POSIX signals.")
        if UVX is None:
            parser.error("The full uv tool journey requires uvx.")
    for artifact in (wheel, sdist):
        previous = (
            args.upgrade_from.resolve()
            if args.upgrade_from and artifact == wheel
            else None
        )
        smoke(artifact, version, source, previous)
        print(
            f"Qualified {artifact.name} on {platform.system()} {platform.machine()} "
            f"with Python {platform.python_version()}",
            flush=True,
        )
