# Releasing the 1.2 maintenance line

Release Please is configured independently on `release/1.2`. Open backport
PRs against this branch with Conventional Commit titles. Squash merges use
the PR title and description. After the first stable release, the branch
advances by one patch per release. The generated PR updates the changelog,
manifest, `pyproject.toml`, and the root project entry in `uv.lock`.

## Promote the last beta to 1.2.0

The existing GitHub release `1.2.0b2` is the starting point. The manifest
records its equivalent SemVer `1.2.0-beta.2`. The bootstrap cutoff is the
commit behind the historical tag, so changes already included in that beta
stay outside the new changelog. Keep the existing tag and release.

Squash the infrastructure migration PR with this footer in the final
commit message, after a blank line:

```text
Release-As: 1.2.0
```

With `RELEASE_PLEASE_ENABLED=true`, the push to `release/1.2` generates the
release PR for `1.2.0`. Verify its title and checks, including locked uv sync,
before merging. If the footer was lost during the squash, merge a follow-up
`docs:` PR with the footer in the final commit message. After completing
this first stable release, future release PRs use normal patch-only
versioning and need no footer.

## Stage and publish

After merging the generated release PR, wait for a successful push CI run
on its squash SHA. Run **Stage a GitHub Release** on `release/1.2` with that
exact SHA. The workflow qualifies the wheel and sdist and requires approval
in the `github-release` environment before creating the tag and draft.
Review and publish the draft in GitHub when ready. The first release is
`v1.2.0`; subsequent releases are `v1.2.1`, `v1.2.2`, and so on.

Apply the same PR and CI protection to `release/1.2` as on `dev` once the
new workflows have run on the maintenance branch. PyPI publishing is
controlled centrally on `dev`.

See the [main release guide](https://github.com/nico97118/ReSprint/blob/dev/docs/releases.md)
for the Conventional Commit policy, GitHub setup, approval and recovery.
