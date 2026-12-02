"""Bind qualified Python distributions to a release and its staging workflow."""

import email
import hashlib
import json
import re
import tarfile
import zipfile
from pathlib import Path

MANIFEST = "release-manifest.json"
SEMVER = re.compile(
    r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-(alpha|beta|rc)\.([1-9][0-9]*))?"
)
STAGE_WORKFLOW = ".github/workflows/stage-release.yml"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def python_version(tag, *, stable_only=False):
    match = SEMVER.fullmatch(tag.removeprefix("v")) if tag.startswith("v") else None
    if not match or (stable_only and match[4]) or tag == "v0.0.0":
        raise ValueError(f"Invalid release tag: {tag}")
    base = ".".join(match.group(1, 2, 3))
    if match[4]:
        channel = {"alpha": "a", "beta": "b", "rc": "rc"}[match[4]]
        return f"{base}{channel}{match[5]}"
    return base


def distribution_digests(source, version):
    wheel = f"resprint-{version}-py3-none-any.whl"
    sdist = f"resprint-{version}.tar.gz"
    files = {path.name for path in source.iterdir()}
    if files - {MANIFEST} != {wheel, sdist, "SHA256SUMS"}:
        raise ValueError("Expected exactly the release wheel, sdist and checksum file")
    digests = {name: digest(source / name) for name in (wheel, sdist)}
    expected = [f"{value}  {name}" for name, value in digests.items()]
    checksums = (source / "SHA256SUMS").read_text().splitlines()
    if sorted(checksums) != sorted(expected):
        raise ValueError("SHA256SUMS differs from the release distribution bytes")
    with zipfile.ZipFile(source / wheel) as archive:
        wheel_info = archive.read(f"resprint-{version}.dist-info/METADATA")
    with tarfile.open(source / sdist) as archive:
        info = archive.extractfile(f"resprint-{version}/PKG-INFO")
        if info is None:
            raise ValueError("Missing PKG-INFO in sdist")
        sdist_info = info.read()
    for name, info in ((wheel, wheel_info), (sdist, sdist_info)):
        metadata = email.message_from_bytes(info)
        if metadata.get_all("Name") != ["resprint"] or metadata.get_all("Version") != [
            version
        ]:
            raise ValueError(f"Distribution metadata differs from release tag: {name}")
    return digests


def release_manifest(source, repository, tag, commit, workflow_ref, workflow_sha):
    version = python_version(tag)
    prefix = f"{repository}/{STAGE_WORKFLOW}@"
    series = ".".join(version.split(".")[:2])
    if not workflow_ref.startswith(prefix) or workflow_ref.removeprefix(prefix) not in {
        "refs/heads/dev",
        f"refs/heads/release/{series}",
    }:
        raise ValueError(
            "Release signer must be the staging workflow on its release branch"
        )
    for sha in (commit, workflow_sha):
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError("Commit and signer must be full Git SHAs")
    return {
        "schema": 1,
        "repository": repository,
        "tag": tag,
        "source_sha": commit,
        "version": version,
        "workflow_ref": workflow_ref,
        "workflow_sha": workflow_sha,
        "sha256": distribution_digests(source, version),
    }


def record(source, repository, tag, commit, workflow_ref, workflow_sha):
    manifest = release_manifest(
        source, repository, tag, commit, workflow_ref, workflow_sha
    )
    with (source / MANIFEST).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(manifest, stream, sort_keys=True, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    import sys

    source, *identity = sys.argv[1:]
    try:
        record(Path(source), *identity)
    except (
        OSError,
        ValueError,
        KeyError,
        zipfile.BadZipFile,
        tarfile.TarError,
    ) as error:
        sys.exit(f"Cannot record distribution provenance: {error}")
