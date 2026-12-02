import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check-release-version.py"


@pytest.mark.parametrize("merge_method", ["squash", "rebase"])
def test_staging_uses_the_previous_version_at_the_manifest_change(
    tmp_path, merge_method
):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    manifest = tmp_path / ".release-please-manifest.json"
    git("init", "--initial-branch=dev")
    git("config", "user.name", "Release Test")
    git("config", "user.email", "release@example.test")
    manifest.write_text('{".": "1.2.0"}')
    git("add", ".")
    git("commit", "-m", "chore: publish previous release")
    git("switch", "-c", "release-topic")
    manifest.write_text('{".": "1.2.1"}')
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.2.1"\n')
    (tmp_path / "uv.lock").write_text(
        '[[package]]\nname = "resprint"\nversion = "1.2.1"\n'
    )
    (tmp_path / "release-please-config.json").write_text(
        '{"versioning": "always-bump-patch", "packages": {".": {}}}'
    )
    git("add", ".")
    git("commit", "-m", "chore: prepare next release")
    (tmp_path / "CHANGELOG.md").write_text("## 1.2.1\n")
    git("add", ".")
    git("commit", "-m", "docs: finish release notes")
    git("switch", "dev")
    git("commit", "--allow-empty", "-m", "ci: advance the base before integration")
    if merge_method == "squash":
        git("merge", "--squash", "release-topic")
        git("commit", "-m", "chore: release 1.2.1")
    else:
        git("rebase", "dev", "release-topic")
        git("switch", "dev")
        git("merge", "--ff-only", "release-topic")

    result = subprocess.run(
        [sys.executable, SCRIPT, "stage"],
        cwd=tmp_path,
        env={**os.environ, "BRANCH": "release/1.2"},
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "v1.2.1"
