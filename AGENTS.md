# Working on ReSprint

ReSprint builds sprint review reports from Jira and Tempo, with optional Phorge
review data. The `resprint` CLI and Flask web app share the report pipeline.
Start with [CONTRIBUTING.md](CONTRIBUTING.md) for setup and repository conventions.

## Where changes belong

- Put service API calls and response parsing in `src/resprint/helpers/`. Use
  `report.py` for report orchestration and `models.py`, `analysis.py` and
  `reviews.py` for shared data and rules. Keep Flask and HTML out of this layer.
- Make shared behavior changes in the report pipeline so the CLI and web app
  agree. Check affected JSON and Markdown exports in `exporters/` and HTML
  rendering in `frontend/`. Update both English and French strings in
  `frontend/i18n/` when changing translated UI text.
- Preserve configuration compatibility. The implicit lookup prefers
  `settings.toml` and falls back to `setting.toml` only if the preferred file
  is absent. Update the [configuration guide](docs/configuration.md) and
  relevant example files when settings change.
- Use the existing logging helpers in `logging.py` and `http.py`.
  Warn when a report can continue with incomplete data and log failed
  operations as errors. Keep credentials, raw request exceptions and private
  service data out of logs, fixtures and commits.

## Local development and validation

- Keep compatibility with Python 3.11+. Use `uv sync --dev --locked` for Python
  dependencies and `npm ci` for frontend tooling. CI uses Node.js 22.
- Run a focused pytest selection for the changed behavior and add regression
  coverage for observable changes. Use `uv run --locked ruff format --check`
  and `uv run --locked ruff check` for Python changes. Use
  `uv run --locked pytest --cov` for the full suite and the CI coverage gate.
- Use fakes, the shared local service fixtures or `uv run --locked resprint --demo`
  for validation. See [TESTING.md](TESTING.md) for the loopback integration
  suite, `npm run test:e2e` for browser flows and the Docker smoke test for
  packaging or container changes.
- Edit the frontend CSS and JavaScript sources under
  `src/resprint/frontend/static/`, then run `npm run minify` and
  `npm run minify:check`. Include the generated files under `static/min/` with
  the source changes. Use `npm run assets` when refreshing vendored assets too.

## Commits, pull requests and releases

- Use Conventional Commits for commit subjects and PR titles, for example
  `fix(cli): handle missing settings`. The PR title check accepts `feat`,
  `fix`, `perf`, `refactor`, `docs`, `test`, `ci`, `build`, `chore` and
  `revert`, with an optional scope. Choose the type based on the change.
  Mark breaking changes with `!` or a `BREAKING CHANGE:` footer.
- Target `dev` for normal development and the relevant `release/X.Y` branch
  for backports. For squash merges, keep the Conventional Commit PR title
  and description in the resulting commit, including any release or
  breaking-change footer. For rebase merges, put conventional subjects and
  footers in the individual commits.
- Follow the target branch's [release guide](docs/releases.md) and
  `release-please-config.json` for versioning. The `release/1.2` maintenance
  line uses stable patch releases after the initial promotion to `1.2.0`.
  Use a `Release-As:` footer only for an intentional version override
  documented in the release guide.
- Release Please creates or updates the release PR. Let it generate the
  changelog and release version updates, and review the manifest,
  `pyproject.toml` and root project entry in `uv.lock` together. After
  merging the release PR, successful full push CI queues staging on the exact
  final squash or rebase SHA. Run **Stage a GitHub Release** with that SHA for manual recovery
  when authorized.
  The workflow qualifies the wheel and sdist before creating a tag and draft.
  A maintainer publishes the GitHub release. When enabled, publishing a stable
  release queues PyPI promotion of those same qualified files.
