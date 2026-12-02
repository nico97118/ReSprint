import importlib
import io
import json
import subprocess
import tarfile
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import Mock

import pytest

REPOSITORY = "nico97118/ReSprint"
TAG = "v1.3.0"
VERSION = "1.3.0"
COMMIT = "a" * 40
WORKFLOW_SHA = "b" * 40
WORKFLOW_REF = f"{REPOSITORY}/.github/workflows/stage-release.yml@refs/heads/dev"


@pytest.fixture
def scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return (
        importlib.import_module("release_artifacts"),
        importlib.import_module("select-pypi-distributions"),
    )


def make_distributions(source, artifacts, version, *, metadata_version=None):
    info = f"Name: resprint\nVersion: {metadata_version or version}\n\n".encode()
    wheel = source / f"resprint-{version}-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(f"resprint-{version}.dist-info/METADATA", info)
    sdist = source / f"resprint-{version}.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        member = tarfile.TarInfo(f"resprint-{version}/PKG-INFO")
        member.size = len(info)
        archive.addfile(member, io.BytesIO(info))
    hashes = {path.name: artifacts.digest(path) for path in (wheel, sdist)}
    (source / "SHA256SUMS").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in hashes.items())
    )
    return hashes


@pytest.fixture
def staged(tmp_path, scripts):
    artifacts, _ = scripts
    source = tmp_path / "dist"
    source.mkdir()
    hashes = make_distributions(source, artifacts, VERSION)
    artifacts.record(source, REPOSITORY, TAG, COMMIT, WORKFLOW_REF, WORKFLOW_SHA)
    return source, hashes


@pytest.mark.parametrize(
    ("tag", "canonical"),
    [
        ("v1.3.0", "1.3.0"),
        ("v1.3.0-alpha.1", "1.3.0a1"),
        ("v1.3.0-beta.2", "1.3.0b2"),
        ("v1.3.0-rc.3", "1.3.0rc3"),
    ],
)
def test_stage_binds_semver_to_canonical_package_metadata(
    scripts, tmp_path, tag, canonical
):
    artifacts, _ = scripts
    hashes = make_distributions(tmp_path, artifacts, canonical)
    artifacts.record(tmp_path, REPOSITORY, tag, COMMIT, WORKFLOW_REF, WORKFLOW_SHA)
    manifest = json.loads((tmp_path / artifacts.MANIFEST).read_text())
    assert manifest["version"] == canonical
    assert manifest["repository"] == REPOSITORY
    assert manifest["tag"] == tag
    assert manifest["source_sha"] == COMMIT
    assert manifest["workflow_sha"] == WORKFLOW_SHA
    assert manifest["sha256"] == hashes


@pytest.mark.parametrize("tag", ["v0.0.0", "1.3.0", "v1.03.0", "v1.3.0-beta.1"])
def test_publish_preserves_stable_tag_policy(scripts, tag):
    artifacts, _ = scripts
    with pytest.raises(ValueError, match="Invalid release tag"):
        artifacts.python_version(tag, stable_only=True)


def test_stage_rejects_bad_metadata_even_with_valid_checksums(scripts, tmp_path):
    artifacts, _ = scripts
    make_distributions(tmp_path, artifacts, VERSION, metadata_version="1.4.0")
    with pytest.raises(ValueError, match="metadata differs"):
        artifacts.record(tmp_path, REPOSITORY, TAG, COMMIT, WORKFLOW_REF, WORKFLOW_SHA)
    assert not (tmp_path / artifacts.MANIFEST).exists()


def test_only_dev_or_matching_maintenance_can_sign(staged, scripts):
    artifacts, _ = scripts
    source, _ = staged
    maintenance = WORKFLOW_REF.replace("heads/dev", "heads/release/1.3")
    result = artifacts.release_manifest(
        source, REPOSITORY, TAG, COMMIT, maintenance, WORKFLOW_SHA
    )
    assert result["workflow_ref"] == maintenance
    for branch in ("refs/heads/feature/example", "refs/heads/release/1.2"):
        workflow = WORKFLOW_REF.replace("refs/heads/dev", branch)
        with pytest.raises(ValueError, match="Release signer"):
            artifacts.release_manifest(
                source, REPOSITORY, TAG, COMMIT, workflow, WORKFLOW_SHA
            )


@pytest.mark.parametrize("index", ["pypi", "testpypi"])
@pytest.mark.parametrize("already_published", [0, 1, 2])
def test_select_exact_bytes_and_recover_partial_upload(
    scripts, staged, tmp_path, monkeypatch, index, already_published
):
    artifacts, publish = scripts
    source, hashes = staged
    attestation = Mock()
    monkeypatch.setattr(publish.subprocess, "run", attestation)
    published = dict(list(hashes.items())[:already_published])
    index_check = Mock(return_value=published)
    monkeypatch.setattr(publish, "published_digests", index_check)
    destination = tmp_path / "upload"
    assert publish.select(source, destination, REPOSITORY, TAG, COMMIT, index) == (
        2 - already_published
    )
    files = {path.name: path.read_bytes() for path in destination.iterdir()}
    assert files == {
        name: (source / name).read_bytes() for name in hashes.keys() - published.keys()
    }
    index_check.assert_called_once_with(index, VERSION)
    command = attestation.call_args.args[0]
    assert command[:4] == [
        "gh",
        "attestation",
        "verify",
        str(source / artifacts.MANIFEST),
    ]
    assert (
        command[command.index("--cert-identity") + 1]
        == f"https://github.com/{WORKFLOW_REF}"
    )
    assert command[command.index("--signer-digest") + 1] == WORKFLOW_SHA
    assert "--deny-self-hosted-runners" in command
    assert attestation.call_args.kwargs["check"] is True


@pytest.mark.parametrize(
    "change", ["tag-target", "manifest-hash", "artifact", "foreign-asset"]
)
def test_mismatched_release_stops_before_attestation_or_index(
    staged, scripts, tmp_path, monkeypatch, change
):
    artifacts, publish = scripts
    source, hashes = staged
    commit = COMMIT
    if change == "tag-target":
        commit = "c" * 40
    elif change == "manifest-hash":
        path = source / artifacts.MANIFEST
        manifest = json.loads(path.read_text())
        manifest["sha256"][next(iter(hashes))] = "c" * 64
        path.write_text(json.dumps(manifest))
    elif change == "artifact":
        (source / next(iter(hashes))).write_bytes(b"changed")
    else:
        (source / "resprint-other.whl").touch()
    attestation = Mock()
    index_check = Mock()
    monkeypatch.setattr(publish.subprocess, "run", attestation)
    monkeypatch.setattr(publish, "published_digests", index_check)
    with pytest.raises(ValueError):
        publish.select(source, tmp_path / "upload", REPOSITORY, TAG, commit, "pypi")
    attestation.assert_not_called()
    index_check.assert_not_called()
    assert not (tmp_path / "upload").exists()


def test_attestation_failure_stops_promotion(staged, scripts, tmp_path, monkeypatch):
    _, publish = scripts
    source, _ = staged
    index_check = Mock()
    monkeypatch.setattr(publish, "published_digests", index_check)
    monkeypatch.setattr(
        publish.subprocess,
        "run",
        Mock(side_effect=subprocess.CalledProcessError(1, ["gh"])),
    )
    with pytest.raises(subprocess.CalledProcessError):
        publish.select(source, tmp_path / "upload", REPOSITORY, TAG, COMMIT, "pypi")
    index_check.assert_not_called()
    assert not (tmp_path / "upload").exists()


@pytest.mark.parametrize("different_filename", [False, True])
def test_index_collision_does_not_prepare_partial_upload(
    staged, scripts, tmp_path, monkeypatch, different_filename
):
    _, publish = scripts
    source, hashes = staged
    monkeypatch.setattr(publish.subprocess, "run", Mock())
    name = "resprint-unknown.whl" if different_filename else next(iter(hashes))
    monkeypatch.setattr(
        publish, "published_digests", Mock(return_value={name: "c" * 64})
    )
    with pytest.raises(ValueError, match="different distribution"):
        publish.select(source, tmp_path / "upload", REPOSITORY, TAG, COMMIT, "pypi")
    assert not (tmp_path / "upload").exists()


def test_404_is_empty_but_other_index_failures_stop(scripts, monkeypatch):
    _, publish = scripts
    url = "https://test.pypi.org/pypi/resprint/1.3.0/json"
    fetch = Mock(side_effect=urllib.error.HTTPError(url, 404, "not found", {}, None))
    monkeypatch.setattr(publish.urllib.request, "urlopen", fetch)
    assert publish.published_digests("testpypi", VERSION) == {}
    fetch.assert_called_once_with(url, timeout=30)
    fetch.side_effect = urllib.error.HTTPError(url, 503, "unavailable", {}, None)
    with pytest.raises(urllib.error.HTTPError):
        publish.published_digests("testpypi", VERSION)


def test_stage_manifest_is_reproducible_for_the_same_qualified_files(staged, scripts):
    artifacts, _ = scripts
    source, _ = staged
    path = source / artifacts.MANIFEST
    original = path.read_bytes()
    path.unlink()
    artifacts.record(source, REPOSITORY, TAG, COMMIT, WORKFLOW_REF, WORKFLOW_SHA)
    assert path.read_bytes() == original


def test_index_rejects_duplicate_filename_entries_even_if_hashes_match(
    scripts, monkeypatch
):
    _, publish = scripts
    entry = {
        "filename": "resprint-1.3.0.tar.gz",
        "digests": {"sha256": "c" * 64},
    }
    fake_index = io.BytesIO(json.dumps({"urls": [entry, entry]}).encode())
    monkeypatch.setattr(
        publish.urllib.request, "urlopen", Mock(return_value=fake_index)
    )
    with pytest.raises(ValueError, match="duplicate filenames"):
        publish.published_digests("pypi", VERSION)
