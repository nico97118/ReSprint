"""Verify qualified GitHub Release assets and select missing index uploads."""

import argparse
import json
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from release_artifacts import MANIFEST, python_version, release_manifest

INDEXES = {"pypi": "https://pypi.org", "testpypi": "https://test.pypi.org"}


def published_digests(index, version):
    try:
        with urllib.request.urlopen(
            f"{INDEXES[index]}/pypi/resprint/{version}/json", timeout=30
        ) as response:
            entries = json.load(response)["urls"]
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return {}
        raise

    digests = {}
    for entry in entries:
        name = entry["filename"]
        if name in digests:
            raise ValueError(f"The index returned duplicate filenames: {name}")
        digests[name] = entry["digests"]["sha256"]
    return digests


def select(source, destination, repository, tag, commit, index):
    version = python_version(tag, stable_only=True)
    file = source / MANIFEST
    manifest = json.loads(file.read_text(encoding="utf-8"))
    expected = release_manifest(
        source,
        repository,
        tag,
        commit,
        manifest["workflow_ref"],
        manifest["workflow_sha"],
    )
    if manifest != expected:
        raise ValueError(
            "Release manifest differs from the tag, source SHA or distributions"
        )
    subprocess.run(
        [
            "gh",
            "attestation",
            "verify",
            str(file),
            "--repo",
            repository,
            "--cert-identity",
            f"https://github.com/{expected['workflow_ref']}",
            "--signer-digest",
            expected["workflow_sha"],
            "--deny-self-hosted-runners",
        ],
        stdout=sys.stderr,
        check=True,
        timeout=120,
    )
    digests = expected["sha256"]
    published = published_digests(index, version)
    for name, digest in published.items():
        if digests.get(name) != digest:
            raise ValueError(f"{index} already has a different distribution: {name}")
    missing = digests.keys() - published.keys()
    destination.mkdir()
    for name in sorted(missing):
        shutil.copyfile(source / name, destination / name)
    return len(missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("commit")
    parser.add_argument("repository")
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--index", choices=INDEXES, default="pypi")
    args = parser.parse_args()
    try:
        print(
            select(
                args.source,
                args.destination,
                args.repository,
                args.tag,
                args.commit,
                args.index,
            )
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
        zipfile.BadZipFile,
        tarfile.TarError,
    ) as error:
        sys.exit(f"Cannot promote release distributions: {error}")


if __name__ == "__main__":
    main()
