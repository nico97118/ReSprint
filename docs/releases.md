# Releasing ReSprint

[Contributing](../CONTRIBUTING.md) · [Testing](../TESTING.md) · [GitHub Releases](https://github.com/nico97118/ReSprint/releases)

## Version policy

| Release channel | Git and GitHub | Python distribution metadata |
| --- | --- | --- |
| Alpha | `v1.3.0-alpha.1` | `1.3.0a1` |
| Beta | `v1.3.0-beta.1` | `1.3.0b1` |
| Release candidate | `v1.3.0-rc.1` | `1.3.0rc1` |
| Stable | `v1.3.0` | `1.3.0` |

Release Please writes the SemVer spelling without the tag's `v` into
`pyproject.toml`, the manifest and the root project entry in `uv.lock`.
Hatchling and uv parse that spelling and normalize prereleases to PEP 440.
The native Release Please TOML updater identifies the lockfile entry by name,
using the parser's tagged string value, so dependency versions and file
formatting are preserved. Review the generated diff and require
`uv sync --locked` in CI. If the lockfile needs repair, run `uv lock` on
the release PR branch, verify the diff and run `uv sync --locked` again.
A subsequent update by Release Please may replace manual edits to its PR.

With stable versioning, `feat` increments the minor version. A breaking
change marked with `!` or a `BREAKING CHANGE:` footer increments the major
version. `fix`, `perf`, `docs` and `revert` are patch-level and can each
trigger a release by themselves. Ordinary `refactor`, `test`, `ci`,
`build` and `chore` commits are hidden and do not trigger a release alone.
A breaking change in one of those types still triggers a major release.

## Promote 1.3.0 to stable

The promotion PR targets `dev`, selects default stable versioning, and carries
`Release-As: 1.3.0` as a standalone footer in a commit that lands on `dev`. Release Please
generates the version and changelog PR from that commit. Verify that the
generated version is `1.3.0` and that the manifest, project metadata and lockfile
agree before merging it.

Complete any outstanding beta staging and resolve its GitHub draft before
generating the stable release PR. Release Please preparation pauses while the
current manifest version has a draft. After resolving the draft, use the
**Release Please** workflow on `dev` if the promotion commit is already merged.

## Channel transitions

Release Please writes the [changelog](../CHANGELOG.md) from the 1.3 development
cycle onward. Older notes are available in [GitHub Releases](https://github.com/nico97118/ReSprint/releases).

During a prerelease cycle, the native `prerelease` strategy keeps the existing
channel for a prerelease increment. An eligible fix on beta.1 produces beta.2.
Features and breaking changes can also advance the numeric version. Review each
proposed version.

To move channels, put a standalone `Release-As:` footer after a blank line
in the description for a squash merge, or in the body of an actual commit
for a rebase merge. GitHub preserves the individual commit messages when
rebasing, so a footer written only in the PR description will be lost. Use the full version, for example
`Release-As: 1.3.0-rc.1` or `Release-As: 1.3.0`. Use a visible change such as
a `docs:` PR updating release documentation when the promotion is the only
pending work. Release Please needs a nonempty changelog entry to open a PR.
Review the generated release PR before merging. The footer remains in Git
history and is consumed at the next release boundary, so reviewing that
boundary matters before adding a second override.

For stable development, use `versioning: default`. To start another prerelease
cycle, switch to `prerelease` and set
`prerelease-type` to the desired starting channel including its counter,
such as `alpha.1` or `beta.1`. A `Release-As:` footer can start a specific
new series. Leave `prerelease: true` so GitHub marks version strings with an
alpha, beta or RC suffix as prereleases. Stable 1.x and later releases
remain stable on GitHub.

## GitHub setup and activation

1. Enable **Squash and merge** and **Rebase and merge**. Set the default squash
   message to **Pull request title and description** and disable merge commits
   if you want to enforce linear history. For rebase merges, write Conventional
   Commit subjects and any release or breaking-change footers in the individual
   commits. For squash merges, preserve them in the final squash message.
2. On `dev` and each migrated `release/*` branch, require review, up-to-date
   branches and the title and CI checks. The current jobs to require are
   **Conventional PR title**, **Lint and frontend assets**, all three
   **Python … tests and coverage** jobs, **Playwright GUI**, and
   **Docker build and smoke test**. Apply the checks after the corresponding
   workflows are present on the branch. Protect release workflow files and
   scripts through the same review process.
3. Keep default Actions permissions read-only. Enable **Allow GitHub Actions
   to create and approve pull requests** so the workflow token can create the
   PR. The workflow never approves or merges it. GitHub may require an
   authorized person to approve workflow runs originating from a
   `GITHUB_TOKEN`-created or updated PR. Open the PR's Checks or Actions
   view, approve the queued runs, and verify all required checks on the latest
   PR update. If the repository needs those runs to start without approval,
   use a repository-scoped GitHub App installation token for the Release
   Please step and keep its write access limited to contents and pull
   requests/labels. This integration is optional and currently unconfigured.
4. Restrict the `github-release` environment to `dev` and migrated
   `release/*` branches. Remove its required-reviewer rule to let successful
   qualification create the draft automatically. Give the workflow identity permission to create new release tags
   if tag rules require it. Keep protection against changing or deleting
   existing release tags. The workflow fails if rules deny creation.
5. Enable preparation with the repository Actions variable
   `RELEASE_PLEASE_ENABLED=true`. Pushes on eligible branches or a manual
   **Release Please** dispatch on the chosen branch create or update
   that branch's release PR.

## From a release PR to a GitHub Release

1. Review the version, changelog, manifest and lockfile, then use **Squash and
   merge** or **Rebase and merge** after the required checks succeed. Preserve
   the generated PR title and body because Release Please reads the release
   metadata from the merged PR.
2. After a successful push CI run, **Queue release staging** checks for a
   pending Release Please PR merged at that exact SHA. It dispatches
   **Stage a GitHub Release** on the branch that passed CI. Ordinary pushes
   and PR CI runs do not stage a release. The staging workflow requires the
   **Full release CI** check on the successful push run for that exact SHA
   and one matching Release Please candidate. If the dispatch was missed,
   run **Stage a GitHub Release** manually with the full merge SHA. The
   candidate's push CI must already include the **Full release CI** check.
3. The workflow builds a wheel and sdist with `uv build --no-sources`, generates
   SHA-256 checksums, and qualifies those same files on Linux. For advisory
   checks on macOS ARM64, macOS Intel and Windows x64, run the separate manual
   CI rehearsal described in the
   [qualification matrix](../TESTING.md#qualify-built-python-distributions).
   Qualification inspects the archives and installs each independently
   outside the checkout. It exercises `resprint --demo`, the sample report
   and a packaged frontend asset.
4. After qualification, the staging workflow signs `release-manifest.json`
   with GitHub artifact attestations. The manifest binds the version, tag,
   candidate commit, workflow identity and both artifact digests.
5. After qualification, the final job creates a tag pointing at the
   qualified SHA, then a GitHub draft using the
   native Release Please candidate and notes. It attaches the two distributions,
   checksums and signed manifest. Inspect the draft before publishing it in
   GitHub. Complete the draft before starting another release on that branch.

PR CI qualifies GitHub's PR merge ref. A push that changes the release manifest
runs full CI on the SHA GitHub landed on the target branch. This is the squash
commit or the final rewritten commit of a rebase, even if an earlier commit in
the same push changed the manifest. Ordinary pushes run a smoke check. Staging
requires all full CI jobs to pass on the release SHA and then adds
distribution-specific checks. It builds once and shares the files across the
qualification matrix. Keeping tagging and asset upload in the same dispatch
avoids relying on follow-up tag or release events from `GITHUB_TOKEN`.
The GitHub CLI applies the write after qualification because the native
action can publish every pending merge it finds on a branch. Release Please
still supplies the PR, version, tag and release notes.

## Maintenance branches and backports

Create `release/x.y` from its published stable tag, then open a PR on the
new branch to set `versioning` to `always-bump-patch`. Remove
`prerelease-type`, `bootstrap-sha` and any `release-as` override from that
branch's config, keep the manifest from the stable tag, and keep draft mode.
Configure its protections and CI before merging backports.

Backport the individual changes onto a topic branch based on `release/x.y`.
Open a Conventional Commit PR against that maintenance branch, for example
`fix(cli): handle missing settings`. Resolve dependency conflicts using
that branch's constraints and run `uv lock` and `uv sync --locked` if needed.
Leave the source branch's release commit, manifest, changelog and
`Release-As:` footer out of the backport. The maintenance PR and changelog
are generated from its own history. Staging accepts only its own stable
series and exactly one patch increment. The title check also verifies the
series on generated release PRs.

Once `release/1.3` exists it owns 1.3.x. Start the next numeric series on
`dev`, for example with an explicit `Release-As: 1.4.0-beta.1` footer or a
minor bump under the prerelease strategy. Tag names are repository-wide.
The `release/1.2` branch has its own release configuration and starts stable
maintenance at `1.2.0`. Keep the older PEP 440 tags and GitHub Releases on the
legacy lines intact.

## Recovery

- **PR CI waiting or stale.** Approve the bot-triggered runs, or update the PR
  branch and recheck all required statuses. Fix the release version, lockfile,
  or policy on the correct branch before merging.
- **Staging refuses the SHA.** Check the selected branch, exact final squash or rebase SHA,
  successful push CI, pending label and manifest. Rerun failed CI on that
  commit if appropriate. An existing tag on a different commit needs manual
  investigation before any further release work.
- **Tag or draft created and upload interrupted.** Rerun the failed draft
  job with the original workflow artifacts. It checks the existing tag,
  compares existing asset bytes, uploads missing files and reapplies labels.
  If a file or manifest differs, stop and inspect the original qualified
  artifacts and the draft. A rebuild requires fresh qualification. A new
  workflow revision can produce a different manifest even with identical
  package bytes. Use the original run to complete a partial draft when
  available, or have the maintainer review the provenance before recovery.
- **Draft assets uploaded but release PR labels still pending.** Check the
  draft job's label update and its pull-request permissions. Keep the existing
  tag and assets. After verifying the draft and asset digests against the
  original run, a maintainer can apply `autorelease: tagged` and remove
  `autorelease: pending` on the merged release PR.
- **Draft complete and publish interrupted.** Inspect the GitHub release
  state. Publish the existing draft if it is still awaiting review. A draft
  rerun refuses to modify a published release.

## PyPI Trusted Publishing

Production promotion is disabled until a maintainer enables it. GitHub Releases
remain available to historical versions under their original procedures. PyPI
promotion requires the signed manifest from this staging flow. A maintenance
line needs the updated staging workflow before it can create promotable
artifacts. Keep existing tags and release assets intact.

1. Confirm the name `resprint` is eligible or obtain access to the existing
   PyPI project. PyPI makes the authoritative determination during project or
   pending-publisher setup.
2. On GitHub, protect `dev`, the release branches, release tags and the release
   workflow files. Keep the default Actions token read-only. Configure
   `pypi` to allow deployments from `dev` only. Remove its required-reviewer
   rule when adopting automatic promotion. Publishing the stable GitHub
   release is the approval to send its qualified artifacts to PyPI.
3. In PyPI, configure a Trusted Publisher for project `resprint`, owner
   `nico97118`, repository `ReSprint`, workflow `publish-pypi.yml` and
   environment `pypi`. Choose a pending publisher for an eligible new project.
   Trusted Publishing exchanges OIDC identity for a short-lived upload token.
4. Once ready, set `PYPI_PUBLISH_ENABLED=true`. The **Queue PyPI publication**
   workflow must be present at the release tag. When a maintainer publishes a
   stable GitHub release, the workflow dispatches **Publish to PyPI** on
   `dev` with that tag. It accepts tags staged from `dev` or their matching
   `release/X.Y` branch. Drafts and prereleases do not queue production uploads.
   The read-only job verifies the exact tag target, both package metadata
   versions and hashes, and the staging workflow attestation. The upload job
   publishes the selected files via OIDC and emits PyPI publish attestations.
5. If the event was missed or an upload was partial, dispatch **Publish to PyPI**
   from `dev` with the published tag and index `pypi`. Existing
   files must match the signed SHA-256 digests. Both matching files produce a
   no-op. A duplicate filename, extra distribution or digest conflict stops
   promotion for investigation.

To inspect the build attestation on a downloaded manifest, use:

```bash
gh attestation verify release-manifest.json --repo nico97118/ReSprint \
  --signer-workflow nico97118/ReSprint/.github/workflows/stage-release.yml \
  --deny-self-hosted-runners --format json
```

The publication job additionally restricts the certificate to the expected
staging branch and signer revision. The GitHub attestation binds the staging
workflow to the manifest. The PyPI attestation identifies the workflow that
uploaded each distribution.

### Optional TestPyPI rehearsal

A TestPyPI upload requires specific maintainer approval. Configure a separate
Trusted Publisher on TestPyPI with environment `testpypi`, create that
protected GitHub environment restricted to `dev`, and enable
`TEST_PYPI_PUBLISH_ENABLED` only for the rehearsal. Use the same dispatch with
`index=testpypi` and the same published stable tag. Production and TestPyPI
have separate gates and duplicate-file checks. The release event only queues
production promotion.

Download only the exact candidate from TestPyPI. Check its SHA-256 against the
signed GitHub Release manifest. Then install that local wheel using production
PyPI as the sole dependency index. An example in Bash for `v1.3.0` follows.

```bash
scratch=$(mktemp -d)
env -i PATH="$PATH" HOME="$HOME" PIP_CONFIG_FILE=/dev/null \
  python3 -m pip download --no-deps --only-binary=:all: \
  --index-url https://test.pypi.org/simple/ --dest "$scratch" 'resprint==1.3.0'
# Compare this digest with the wheel entry in the verified release manifest.
shasum -a 256 "$scratch/resprint-1.3.0-py3-none-any.whl"
uv venv "$scratch/venv"
env -i PATH="$PATH" HOME="$HOME" uv --no-config pip install \
  --default-index https://pypi.org/simple/ --python "$scratch/venv/bin/python" \
  "$scratch/resprint-1.3.0-py3-none-any.whl"
"$scratch/venv/bin/resprint" --demo
```

## Publish the container to GHCR

Publishing a stable GitHub Release with a canonical `vMAJOR.MINOR.PATCH` tag
runs **Publish container to GHCR** when the workflow is present at the tag.
Each native Linux runner builds from the release commit, checks the installed
version and runs the Docker smoke test. The publication job uploads those
tested images using `GITHUB_TOKEN` with `packages: write`. The architecture
images use staging tags derived from their image configuration digests. The
version tag, such as `ghcr.io/nico97118/resprint:1.3.0`, is published as an
index referencing the tested image manifests. The run summary records the
index digest. A retry leaves an identical version index in place and fails
if the existing version index references different content.

After the first successful upload, set the **resprint** container package
visibility to **Public** in GitHub Packages. Verify an anonymous
`docker pull ghcr.io/nico97118/resprint:VERSION` with the published version
before announcing its availability. If a package already exists, grant this
repository write access in the package's Actions settings.

If the event was missed, dispatch **Publish container to GHCR** from `dev` with
the published release tag. If an upload failed, rerun the failed job to reuse
the images from the same run while its artifacts are available. See the
[deployment guide](deployment.md) for user commands.

## Qualification

The read-only [distribution qualification workflow](../.github/workflows/qualify-distributions.yml)
is shared between release staging and the on-demand CI qualification. It tests
the candidate files and a separate synthetic `0.0.0` upgrade fixture. Only the
qualified candidate distributions are attached to a draft release.

The local Release Please simulation uses the engine embedded in action
v5.0.0. Run it from the checkout with:

```bash
fixture_dir=$(mktemp -d)
npm install --prefix "$fixture_dir" --ignore-scripts release-please@17.6.0
NODE_PATH="$fixture_dir/node_modules" node scripts/test-release-please.cjs
```

It exercises the initial cutoff, generated PR body and manifest, stable
patch/minor/major bumps, docs-only patch, beta/RC/stable promotions,
prerelease flags, alpha updates, patch-only maintenance and the targeted lockfile update.
The artifact tests cover canonical alpha/beta/RC/stable versions, tag and
metadata mismatches, a failed attestation, missing or partial uploads, an
already complete upload and index collisions. The native qualification uses
fictitious Jira, Tempo and Phorge instances. Run these checks before granting
approval to a release. The protected GitHub environments, GitHub signing and
PyPI OIDC exchange can only be verified during an authorized staging or upload.


[Release Please manifest docs](https://github.com/googleapis/release-please/blob/main/docs/manifest-releaser.md) · [Release Please action](https://github.com/googleapis/release-please-action) · [GitHub workflow token behavior](https://docs.github.com/en/actions/concepts/security/github_token) · [uv build guide](https://docs.astral.sh/uv/guides/package/) · [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
