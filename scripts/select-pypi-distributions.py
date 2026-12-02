"""Verify the release checksums and select distributions missing from PyPI."""

import hashlib
import json
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path


def main():
    version, source, destination = sys.argv[1:]
    source = Path(source)
    destination = Path(destination)
    expected = {
        f"resprint-{version}-py3-none-any.whl",
        f"resprint-{version}.tar.gz",
    }
    checksums = {}
    for line in (source / "SHA256SUMS").read_text().splitlines():
        digest, filename = line.split(maxsplit=1)
        if filename not in expected or filename in checksums:
            sys.exit(f"Unexpected checksum entry: {filename}")
        checksums[filename] = digest
    if checksums.keys() != expected:
        sys.exit("SHA256SUMS must cover both distributions")
    for filename, digest in checksums.items():
        with (source / filename).open("rb") as distribution:
            if hashlib.file_digest(distribution, "sha256").hexdigest() != digest:
                sys.exit(f"Checksum mismatch: {filename}")

    try:
        with urllib.request.urlopen(
            f"https://pypi.org/pypi/resprint/{version}/json", timeout=30
        ) as response:
            published = {
                entry["filename"]: entry["digests"]["sha256"]
                for entry in json.load(response)["urls"]
            }
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        published = {}

    for filename, digest in published.items():
        if checksums.get(filename) != digest:
            sys.exit(f"PyPI already has a different distribution: {filename}")

    missing = expected - published.keys()
    destination.mkdir()
    for filename in sorted(missing):
        shutil.copyfile(source / filename, destination / filename)
    print(len(missing))


if __name__ == "__main__":
    main()
