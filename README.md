# ReSprint

Prepare Jira sprint reviews with a clear view of completed work, unfinished
issues with time logged, and work outside the sprint.

ReSprint combines Jira issues with Tempo worklogs for the participants you select.
Use the local web interface to explore a report, or generate Markdown and JSON
from the command line. An optional Phorge integration adds the current state of
linked Differential reviews.

- Analyze a Jira sprint or a custom period defined by a JQL query.
- Compare estimates, remaining work, total time and time spent during the period.
- Inspect comments, activity and time spent by participant.
- Search, filter and sort reports in French or English.
- Export the displayed report as Markdown or JSON without rerunning it.

[Try the demo](#try-the-demo) · [Installation](#installation) ·
[Usage](#usage) · [Documentation](#documentation) ·
[Contributing](#help-and-contributing)

## Try the demo

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) to try
ReSprint with fictional data and no credentials. From a repository checkout:

```bash
git clone https://github.com/nico97118/ReSprint.git
cd ReSprint
uv run --locked --no-dev resprint --demo
```

If you downloaded a wheel from a [GitHub Release](https://github.com/nico97118/ReSprint/releases) that
includes Python artifacts, run:

```bash
uvx --from ./resprint-VERSION-py3-none-any.whl resprint --demo
```

Use the exact wheel filename you downloaded.

Open [localhost:5000](http://127.0.0.1:5000/), select the demo sprint, choose the
Tempo team and generate a report. The demo runs local Jira, Tempo and Phorge
fixtures with fictional data. It requires no account or configuration and ignores
production tokens, `.env` and `settings.toml`. Press Ctrl+C to stop it.

If port 5000 is occupied, add `--port 5001`.
See [demo fixtures](docs/demo.md) for the dataset and supported demo queries.

## Requirements and compatibility

For your own data, ReSprint requires:

- Jira Software with access to the relevant issues, boards, sprints and worklogs.
- Tempo installed on the Jira instance, exposing the Data Center endpoints
  `/rest/tempo-teams/2` and `/rest/tempo-timesheets/4`.
- A Jira token accepted as a Bearer token, with access to the required Jira and
  Tempo data. The same token is used for both services.

The Tempo integration targets Jira-hosted Data Center APIs. ReSprint does not
implement the separate Tempo Cloud API. Choosing Jira REST API v3 does not enable
Tempo Cloud support. Check your instance's API availability and permissions
before connecting it.

Node.js and npm are needed only for frontend development and tests. Frontend
assets are bundled with the application.

## Installation

Install a release wheel with `uv tool install ./resprint-VERSION-py3-none-any.whl`,
create a [configuration profile](docs/configuration.md), then run `resprint`
to start the local web interface.
For a server deployment, use the [Docker guide](docs/deployment.md).
The [installation guide](docs/installation.md) covers platform qualification,
updates, removal and the commands to use once PyPI publication is available.

## Usage

### Web interface

```bash
resprint
```

Open [localhost:5000](http://127.0.0.1:5000/). Select a board and sprint, or enter a
date range and JQL query. Then choose a Tempo team and the members whose time
should contribute to the report. `jira.project_key` is needed to list boards. Use
`--config PATH` to select a profile or `--port 5001` to use a different local port.

The report provides charts, expandable issue details, search and filters. The
**Export** button downloads the displayed data as JSON or Markdown.

### Command line

Generate a sprint review as Markdown:

```bash
resprint --sprint-id 456 --tempo-worker alice --output review.md
```

Replace `456` with your Jira sprint ID and `alice` with a Tempo worker key from
your instance. Repeat `--tempo-worker` for multiple participants, or use
`--tempo-team-id 42` for a whole team. A participant or team selection is required
for every report.

Analyze a custom period:

```bash
resprint \
  --sprint-start 2026-05-01 \
  --sprint-end 2026-05-15 \
  --sprint-name "May iteration" \
  --jql 'project = ABC AND fixVersion = "2026.05"' \
  --tempo-worker alice --tempo-worker bob \
  --format json --output review.json
```

With `--sprint-id`, an additional `--jql` narrows the sprint scope. Without a
sprint ID, JQL and both dates are required. Use `--min-hours 2` to include
unfinished issues with at least two hours logged during the period.

Markdown is the default format. Omit `--output` to write to stdout, or use
`--format json` for structured data. `--format html` is also available, but its
output references `/assets/...` and requires the application's assets to be
served at that path; it is not a self-contained HTML file.

Run `resprint --help` for all options.

## Understanding the report

The main issue sections are:

- **Completed:** issues in the configured done status categories.
- **Unfinished with time:** other issues with period time at or above the
  configured threshold (one second by default, overridden by `--min-hours`).
- **Not started:** issues in Jira's `new` status category below that threshold.
- **Out of sprint:** issues with time logged by the selected participants during
  the period, outside the sprint or JQL scope.

An issue in progress below the threshold does not appear in the first three
sections. The report highlights issues for discussion using these selection rules.

Jira supplies issue details and total worklogs; Tempo supplies period time for
the selected participants. Displayed durations use working days, hours and minutes,
with seven hours per working day by default. JSON retains explicit seconds/hours fields, and
`--min-hours` is always expressed in hours.

Reports reflect data available when generated. In particular, the optional
Phorge recap shows current review states even for a past sprint. Optional data
loads can fail while leaving a usable report; consult the logs for warnings.

## Documentation

- [Installation, platforms and updates](docs/installation.md)
- [Configuration and troubleshooting](docs/configuration.md)
- [Phorge review recap and readiness rules](docs/phorge.md)
- [Docker deployment and CLI exports](docs/deployment.md)
- [Demo dataset and local API fixtures](docs/demo.md)
- [Development and frontend assets](CONTRIBUTING.md)
- [Testing infrastructure and commands](TESTING.md)
- [Release and distribution process](docs/releases.md)

## Help and contributing

For questions and bug reports, use the
[issue tracker](https://github.com/nico97118/ReSprint/issues). Include the command
or workflow, expected and actual behavior, and relevant service versions. Remove
tokens and private Jira or review data from logs and examples.

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for development
setup and checks, and [AUTHORS.md](AUTHORS.md) for project authorship.

## License

ReSprint is distributed under the [Apache License 2.0](LICENSE).
See [NOTICE](NOTICE) for attribution notices.
