"""Inspect the built artifacts and smoke-test each install outside the checkout."""

import email
import os
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
import urllib.request
import zipfile
from html.parser import HTMLParser
from pathlib import Path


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
        ["uv", "version", "--short", "--project", source_dir], text=True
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


def smoke(artifact, version):
    with tempfile.TemporaryDirectory() as path:
        root = Path(path)
        # Exclude inherited project/environment overrides from the clean install.
        env = os.environ.copy()
        for name in ("VIRTUAL_ENV", "PYTHONPATH", "UV_PROJECT_ENVIRONMENT"):
            env.pop(name, None)
        run = {"cwd": root, "env": env, "check": True}
        subprocess.run(["uv", "venv", "--python", sys.executable, ".venv"], **run)
        python = root / ".venv/bin/python"
        cli = python.with_name("resprint")
        subprocess.run(["uv", "pip", "install", "--python", python, artifact], **run)
        installed = subprocess.run(
            [
                python,
                "-c",
                "from importlib.metadata import version; print(version('resprint'))",
            ],
            **run,
            text=True,
            capture_output=True,
        ).stdout.strip()
        assert installed == version, (installed, version)
        subprocess.run([cli, "--help"], **run, stdout=subprocess.DEVNULL)
        result = subprocess.run(
            [cli, "--version"], **run, text=True, capture_output=True
        )
        assert result.stdout.strip() == f"ReSprint {version}"
        assert not result.stderr

        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        with (root / "demo.log").open("w+") as log:
            demo = subprocess.Popen(
                [cli, "--demo", "--port", str(port)],
                cwd=root,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                deadline = time.monotonic() + 15
                while demo.poll() is None:
                    try:
                        with urllib.request.urlopen(
                            f"{url}/healthz", timeout=1
                        ) as response:
                            assert response.read() == b"ok"
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            raise
                        time.sleep(0.2)
                else:
                    raise RuntimeError("Demo stopped before it became ready")
                with urllib.request.urlopen(
                    f"{url}/report?sprint_id=456&tempo_team_id=42", timeout=10
                ) as response:
                    report = response.read().decode("utf-8")
                    assert "ABC-" in report
                    footer = ReportFooter()
                    footer.feed(report)
                    assert footer.text.strip() == f"ReSprint {version}", footer.text
                with urllib.request.urlopen(
                    f"{url}/assets/min/common.min.css", timeout=5
                ) as response:
                    assert response.read()
            except Exception:
                log.seek(0)
                print(log.read(), file=sys.stderr)
                raise
            finally:
                demo.terminate()
                try:
                    demo.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    demo.kill()
                    demo.wait()


if __name__ == "__main__":
    directory = Path(sys.argv[1]).resolve()
    (wheel,) = directory.glob("*.whl")
    (sdist,) = directory.glob("*.tar.gz")
    source_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd()
    version = check_contents(wheel, sdist, source_dir)
    for artifact in (wheel, sdist):
        smoke(artifact, version)
        print(
            f"Qualified {artifact.name} on Python {sys.version.split()[0]}", flush=True
        )
