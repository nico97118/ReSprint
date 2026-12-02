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

## Migration and channel transitions

The root manifest starts at Release Please's `0.0.0` bootstrap sentinel.
The bootstrap cutoff is the `dev` commit `68416c8` that started 1.3 development.
Release Please considers commits after that cutoff and starts writing the new
[CHANGELOG](../CHANGELOG.md). The existing GitHub Releases carry the older notes,
including `1.2.0b2` from the 1.2 maintenance line.

Before enabling Release Please, squash the migration PR, or a follow-up PR,
with a `Release-As: 1.3.0-beta.1` footer in the resulting commit message.
An alpha start can instead use `Release-As: 1.3.0-alpha.1`. The footer is an
explicit first-version decision. Release Please's Python strategy otherwise
chooses its own initial version. Inspect the resulting commit message before
activation.

On `dev`, the initial configuration selects the native `prerelease` strategy.
An eligible fix on beta.1 produces beta.2. The strategy keeps the existing
channel when incrementing that prerelease. It can also change the numeric
version for features or breaking changes. Review each proposed version.

To move channels, squash a PR with a standalone `Release-As:` footer after a
blank line in its description. Use the full version, for example
`Release-As: 1.3.0-rc.1` or `Release-As: 1.3.0`. Use a visible change such as
a `docs:` PR updating release documentation when the promotion is the only
pending work. Release Please needs a nonempty changelog entry to open a PR.
Review the generated release PR before merging. The footer remains in Git
history and is consumed at the next release boundary, so reviewing that
boundary matters before adding a second override.

For stable development, change `versioning` to `default` through a reviewed
PR. For the next prerelease cycle, switch back to `prerelease` and set
`prerelease-type` to the desired starting channel including its counter,
such as `alpha.1` or `beta.1`. A `Release-As:` footer can start a specific
new series. Leave `prerelease: true` so GitHub marks version strings with an
alpha, beta or RC suffix as prereleases. Stable 1.x and later releases
remain stable on GitHub.

## GitHub setup and activation

1. Enable squash merging and set the default squash message to **Pull request
   title and description**. Disable merge commits and rebase merging if squash
   is the repository-wide policy. Keep the conventional title and any
   breaking or release footer when editing the final squash message.
2. On `dev` and each migrated `release/*` branch, require review, up-to-date
   branches and the title and CI checks. The check names are
   **Conventional PR title**, **Lint and frontend assets**, the three
   **Python … tests and coverage** jobs, **Playwright GUI**, and
   **Docker build and smoke test**. Apply the checks to maintenance branches
   after the workflows are present on those branches. Protect the release
   workflow files and scripts through the same review process.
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
4. Create the `github-release` environment with required reviewers and
   restrict deployment branches to `dev` and the migrated `release/*`
   branches. Give the workflow identity permission to create new release tags
   if tag rules require it. Keep protection against changing or deleting
   existing release tags. The workflow fails if rules deny creation.
5. After merging the bootstrap footer, set the repository Actions variable
   `RELEASE_PLEASE_ENABLED=true`. Pushes on eligible branches or a manual
   **Release Please** dispatch on the chosen branch then create or update
   that branch's release PR. The prep workflow only makes PRs.
   Keep the variable unset until the migration is reviewed.

GitHub checked on 2026-12-02 showed `dev` as default, all three merge modes
enabled, the squash default set to commit-or-PR title and commit messages,
and bot PR creation disabled. The inspected protection responses for `dev`
and `release/1.2` contained no required status checks. The latest published
GitHub release was the historical prerelease `1.2.0b2`.

## From a release PR to a GitHub Release

1. Review the version, changelog, manifest and lockfile, then squash the
   release PR after its required checks succeed. Keep the generated PR title
   and body so Release Please can recognize it. Record the squash commit SHA.
2. Wait for ordinary **CI** on the push to the target branch. Dispatch
   **Stage a GitHub Release** on that branch with the exact squash SHA. The
   workflow verifies the branch's successful push CI for that SHA and asks
   Release Please to identify the merged release PR, tag and notes. It requires
   exactly one pending candidate with that SHA and version.
3. The workflow builds a wheel and sdist with `uv build --no-sources`, generates
   SHA-256 checksums, and qualifies those same files on Linux and macOS ARM64.
   The same workflow has advisory smoke jobs for macOS Intel and Windows x64.
   See the [qualification matrix](../TESTING.md#qualify-built-python-distributions).
   Qualification inspects the archives and installs each independently
   outside the checkout. It exercises `resprint --demo`, the sample report
   and a packaged frontend asset.
4. Approve the `github-release` environment after the checks pass. The final job
   creates a tag pointing at the qualified SHA, then a GitHub draft using the
   native Release Please candidate and notes. It verifies an existing tag
   before reusing it. Inspect the draft, assets and prerelease flag, then
   publish the draft in GitHub. Complete the draft before starting another
   release on that branch.

PR CI qualifies GitHub's PR merge ref, while push CI qualifies the commit
actually tagged after squash. Staging reuses the successful push run and adds
distribution-specific checks. It builds once and shares the files across the
four Python jobs. Keeping tagging and asset upload in the same dispatch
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
The legacy lines `release/1.0`, `release/1.1` and `release/1.2` require
their own reviewed migration before using these workflows. Keep their PEP 440
tags and existing GitHub Releases.

## Recovery

- **PR CI waiting or stale.** Approve the bot-triggered runs, or update the PR
  branch and recheck all required statuses. Fix the release version, lockfile,
  or policy on the correct branch before merging.
- **Staging refuses the SHA.** Check the selected branch, exact squash SHA,
  successful push CI, pending label and manifest. Rerun failed CI on that
  commit if appropriate. An existing tag on a different commit needs manual
  investigation before any further release work.
- **Tag or draft created and upload interrupted.** Rerun the failed draft
  job with the original workflow artifacts. It checks the existing tag,
  compares existing asset bytes, uploads missing files and reapplies labels.
  If bytes differ, inspect the original artifacts and the draft before
  replacing any assets. After artifact expiration, a fresh dispatch can
  rebuild from the same commit, but an existing asset still has to match.
- **Draft complete and publish interrupted.** Inspect the GitHub release
  state. Publish the existing draft if it is still awaiting review. A draft
  rerun refuses to modify a published release.

## PyPI Trusted Publishing

The PyPI workflow is prepared and disabled by default. The project JSON
endpoint for `resprint` returned HTTP 404 on 2026-12-02. That establishes
that no public project was visible at the time. PyPI confirms name eligibility
and ownership when the maintainer configures the pending publisher.

1. Create a GitHub environment named `pypi`, require a reviewer, and restrict
   deployment to `dev`. Enable self-review prevention where a second reviewer
   is available.
2. In PyPI, configure a pending Trusted Publisher for project `resprint`,
   owner `nico97118`, repository `ReSprint`, workflow
   `publish-pypi.yml` and environment `pypi`. If a project already exists,
   obtain PyPI project access and add the publisher there.
3. Set `PYPI_PUBLISH_ENABLED=true` only when ready. From `dev`, dispatch
   **Publish to PyPI** with a published stable GitHub tag and approve the
   `pypi` environment. The workflow takes the wheel and sdist from the
   reviewed GitHub Release and verifies their checksums. Only the publish
   job gets `id-token: write`. It uses short-lived PyPI credentials and
   publishes only missing files.
4. For a partial upload, dispatch again. Already published files must match
   the GitHub SHA-256 digests. Both matching files produce a no-op, and a
   digest conflict stops publication for investigation. Once the first
   publication succeeds, `uv tool install resprint` and
   `uvx resprint --demo` can use PyPI.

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
The generated 1.3.0 beta project passed `uv sync --locked`. Its
wheel and sdist installed successfully on Python 3.11, 3.12, 3.13 and 3.14,
including the HTTP demo smoke test for each install. Local publication
fixtures covered a failed upload resumed against the existing tag and draft,
plus zero, one and two missing files on PyPI and a digest conflict.
Local regression checks also passed (475 Python tests at 97.93% coverage,
33 Playwright tests, Docker smoke, Ruff, frontend minification and actionlint).

End-to-end GitHub approval and protection behavior, staging against GitHub's
real API, and the PyPI OIDC exchange require activation by the maintainer.
Historical tags and releases were checked by read-only GitHub queries.

[Release Please manifest docs](https://github.com/googleapis/release-please/blob/main/docs/manifest-releaser.md) · [Release Please action](https://github.com/googleapis/release-please-action) · [GitHub workflow token behavior](https://docs.github.com/en/actions/concepts/security/github_token) · [uv build guide](https://docs.astral.sh/uv/guides/package/) · [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
