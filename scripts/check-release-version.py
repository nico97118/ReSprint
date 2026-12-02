"""Check the release policy against the dispatched checkout."""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

SEMVER = re.compile(
    r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-(alpha|beta|rc)\.([1-9][0-9]*))?"
)


def version_key(match):
    if match is None:
        sys.exit("Invalid previous manifest version")
    channel_rank = {"alpha": 0, "beta": 1, "rc": 2, None: 3}
    return (
        int(match[1]),
        int(match[2]),
        int(match[3]),
        channel_rank[match[4]],
        int(match[5] or 0),
    )


def main():
    branch = os.environ["BRANCH"]
    mode = sys.argv[1]
    config = json.loads(Path("release-please-config.json").read_text())
    version = json.loads(Path(".release-please-manifest.json").read_text())["."]
    match = SEMVER.fullmatch(version)
    if not match:
        sys.exit(f"Invalid manifest version: {version}")

    release_config = config | config["packages"]["."]
    legacy_beta = branch == "release/1.2" and config.get("bootstrap-sha") == (
        "1788e865d8078ec683872bba5687b68f07f589a5"
    )
    if branch != "dev":
        series = f"{match[1]}.{match[2]}"
        bootstrap = legacy_beta and mode == "prepare" and version == "1.2.0-beta.2"
        if (
            branch != f"release/{series}"
            or (match[4] and not bootstrap)
            or version == "0.0.0"
        ):
            sys.exit("Maintenance branch must match a stable manifest version")
        if (
            release_config.get("versioning") != "always-bump-patch"
            or release_config.get("release-as") is not None
        ):
            sys.exit("Maintenance branches require patch-only configuration")

    if mode == "prepare":
        print(version)
        return

    if mode != "stage" or version == "0.0.0":
        sys.exit("Staging requires a merged release PR")

    previous = json.loads(
        subprocess.check_output(
            ["git", "show", "HEAD^:.release-please-manifest.json"], text=True
        )
    )["."]
    if previous == "0.0.0":
        if version not in {"1.3.0-alpha.1", "1.3.0-beta.1"}:
            sys.exit("The first release must start the 1.3.0 prerelease cycle")
    elif version_key(match) <= version_key(SEMVER.fullmatch(previous)):
        sys.exit("Release version must advance the previous manifest version")

    if branch != "dev":
        expected = f"{match[1]}.{match[2]}.{int(match[3]) - 1}"
        first_stable = legacy_beta and previous == "1.2.0-beta.2" and version == "1.2.0"
        if previous != expected and not first_stable:
            sys.exit("Maintenance releases must advance by exactly one patch")

    project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    lock = tomllib.loads(Path("uv.lock").read_text())
    package = next(
        package for package in lock["package"] if package["name"] == "resprint"
    )
    canonical = version
    if match[4]:
        channel = {"alpha": "a", "beta": "b", "rc": "rc"}[match[4]]
        canonical = f"{match[1]}.{match[2]}.{match[3]}{channel}{match[5]}"
    if {project["version"], package["version"]} - {version, canonical}:
        sys.exit("Manifest, project and lockfile versions differ")
    print(f"v{version}")


if __name__ == "__main__":
    main()
