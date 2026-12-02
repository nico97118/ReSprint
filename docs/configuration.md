# Configuration and troubleshooting

[Back to README](../README.md)

## Configuration files

ReSprint reads one TOML profile. The web server, CLI exports and Gunicorn
use the same order:

1. `resprint --config /path/to/settings.toml` for CLI invocations.
2. The `RESPRINT_CONFIG` environment variable.
3. The user configuration directory returned by platformdirs.
4. The current directory, with a compatibility warning at startup.

When looking in a directory, ReSprint prefers `settings.toml` and accepts
`setting.toml` when the former is absent. A selected file that cannot be read
or parsed is an error. ReSprint does not merge profiles or fall back from an
invalid file. An explicit path may use either name or another TOML filename.

The user directory typically resolves to `~/.config/resprint` on Linux and
FreeBSD (or follows `XDG_CONFIG_HOME`), `~/Library/Application Support/resprint`
on macOS and `%LOCALAPPDATA%\resprint` on Windows. The missing-profile
diagnostic prints the actual path. ReSprint leaves the profile and user
exports in place when the tool is updated or uninstalled.

Start with [settings.toml.example](../settings.toml.example) or this minimal
local profile:

```toml
[jira]
base_url = "https://jira.example.com"
project_key = "PROJECT"
api_token = "your-jira-token"
```

For administered deployments, omit `api_token` and set `JIRA_API_TOKEN` in
the service environment. Set `PHORGE_API_TOKEN` if using Phorge. Existing
dotenv profiles remain supported. Restart the service after any change.

## Credentials and service access

ReSprint resolves each token independently. The process environment has
priority, then the matching key in the `.env` next to the selected TOML, then
`jira.api_token` or `phorge.api_token` inside the TOML. An explicitly empty
variable masks lower-priority values. A bare name in dotenv without an
assignment is ignored. Dotenv supports quoting, `export KEY=value`, inline
comments and expansion with environment variables taking precedence during
interpolation. ReSprint does not export dotenv values to the process.
Docker's `--env-file` has different syntax. [Docker deployment](deployment.md)

TOML and dotenv store tokens in plaintext. Keep any secret-bearing file
private, for example mode `0600` in a `0700` directory on POSIX or an
equivalent user-only ACL on Windows. platformdirs chooses the location.
Use a token with only the required permissions and rotate or revoke it if
exposed. A separately managed environment can keep credentials out of the
profile. Docker bind mounts must remain readable by the service account.

Jira and Tempo use a Bearer token against `jira.base_url`. Use HTTPS for live
services. HTTP remains accepted for fixtures and existing, explicitly
configured instances. Configure the canonical HTTPS URL for Phorge.
ReSprint refuses Phorge API redirects to avoid forwarding the token in
the Conduit request body.

The configured account needs access to the issues and worklogs being analyzed,
Jira Software boards/sprints for sprint selection, and Tempo teams, members and
worklog search for participant selection. Visibility follows the service's
permissions; ReSprint does not grant additional access.

Tempo calls use `/rest/tempo-teams/2` and `/rest/tempo-timesheets/4` on the Jira
instance, with the Jira token and certificate configuration. There is no
separate Tempo Cloud URL or token setting.

A Phorge token is required only for the optional [Phorge integration](phorge.md).
The integration stays disabled with a warning when a required value is absent.

## Jira settings

| Key under `[jira]` | Default | Purpose |
| --- | --- | --- |
| `base_url` | Required | Jira instance URL, for example `https://jira.example.com`. |
| `project_key` | Unset | Project used to list boards in the web UI; optional for CLI reports. |
| `rest_api_version` | `"2"` | Issue REST API version: `"2"` or `"3"`. Use `"2"` for Data Center. |
| `api_token` | Unset | Optional Bearer token, with the priority listed above. |
| `ca_bundle` | Requests CA bundle | Optional certificate file for Jira and Tempo HTTPS requests. |

Sprint metadata comes from `/rest/agile/1.0/sprint/{id}`. Sprint issues are
loaded through issue search. Switching the issue REST API version does not
change the Tempo API or authentication method.

## Custom certificate authorities

TLS verification remains enabled. Requests normally uses its certifi bundle.
In a managed environment, Requests can also use `REQUESTS_CA_BUNDLE` or
`CURL_CA_BUNDLE` when defined. Provide a readable PEM file in
`jira.ca_bundle` (shared by Jira and Tempo) or `phorge.ca_bundle`. An absolute
path is used as given. Relative paths are based on the directory of the
selected TOML file. The legacy current-directory lookup retains its base
because it selects a file in that same directory. When moving a profile,
move its relative certificate files with it or use an absolute path.
Configure environment-level CA overrides consistently with per-service files.

## Report settings

| Key under `[resprint]` | Default | Purpose |
| --- | --- | --- |
| `hours_per_day` | `7` | Working hours per displayed day; positive fractional values such as `7.5` are supported. |
| `done_status_categories` | `["done"]` | Jira status category keys treated as completed. |
| `min_seconds` | `1` | Minimum total period time for an unfinished issue to appear; CLI `--min-hours` overrides this threshold. |
| `language` | `"fr"` | Display language: `"fr"` or `"en"`. |
| `log_level` | `"warning"` | `debug`, `info`, `warning`, `error` or `critical`. |
| `out_of_sprint_analysis` | `false` | Load detailed activity and complete Jira worklogs for out-of-scope issues. The section itself is available without this enrichment. |
| `request_concurrency` | `4` | Maximum concurrent per-issue Jira requests; must be at least one. |
| `jira_issue_request_timeout` | `10` | Positive timeout in seconds for each per-issue comments, changelog or complete-worklog request. |
| `ignored_changelog_fields` | `["worklogid", "timeestimate", "timespent"]` | Fields omitted from displayed activity. |
| `excluded_issue_keys` | Empty | Issue keys excluded from both scope and out-of-sprint sections. |
| `parent_field` | Unset | Optional Jira custom field containing a parent or epic relationship. |

HTML and Markdown show compact durations in working days (`j` in French,
`d` in English), hours and minutes. With `hours_per_day = 7.5`, 27,000
seconds is one working day (`1j` in French or `1d` in English).
Calculations and sorting remain in seconds. JSON keeps explicit seconds/hours
fields. Review age uses calendar days.

Comments and activity are filtered to the analyzed dates, including both bounds.
Detailed out-of-sprint totals require `out_of_sprint_analysis = true`; without
it, their available totals are based on the selected period worklogs.

## Logging

Logs go to stderr, leaving CLI report output on stdout. Set `log_level = "info"`
to follow report generation or `"debug"` for detailed diagnostics.

| Level | Meaning |
| --- | --- |
| `error` | The requested operation failed. |
| `warning` | A request was rejected or usable results have incomplete data. |
| `info` | Normal progress, completion and service lifecycle. |
| `debug` | Pagination, configuration, caches and rendering diagnostics. |

HTTP error diagnostics omit raw response bodies, headers, credentials and raw
exception messages. Waitress does not log query strings as access logs. For
Gunicorn and reverse proxies, prefer access-log formats that omit the query
string. Issue identifiers and other operational details can still be private.

## Local browser access

`resprint` runs Waitress on `127.0.0.1:5000`. Use `--port` to change the
port. `--host` accepts only loopback addresses (`localhost` selects IPv4).
The local server validates the Host and browser origin, strips untrusted
forwarding headers and rejects cross-origin requests identified by Fetch
Metadata, Origin or Referer. It leaves CORS disabled and prohibits framing.
The report routes are read-only and use `Cache-Control: no-store`. ReSprint
does not send API tokens to the browser. Local clients can access the listener,
and clients that omit browser headers are trusted when their Host is valid.
For shared hosting, use the authenticated reverse proxy described in the
[Docker deployment guide](deployment.md).

Waitress can serve concurrent requests. Each request gets its own Jira and
Tempo sessions and each report still uses the configured per-issue concurrency
limit. Ctrl+C and SIGTERM allow up to five seconds to finish active requests.
If upstream I/O still blocks a report, the local process exits and drops the
unfinished response.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Missing configuration or token | Check the profile path printed at startup, the selected TOML and the token source priority. |
| HTTP 401 or 403 | Token validity, Bearer authentication support, and the account's Jira/Tempo permissions. |
| Tempo endpoints return 404 | The instance exposes the Jira-hosted Tempo APIs listed above; the separate Tempo Cloud API is not implemented. |
| No boards listed | `jira.project_key`, Jira Software access and board visibility. |
| Missing issues | JQL/sprint scope, exclusions, selected participants, status category and period-time threshold. |
| Partial activity or totals | Warning logs, per-issue timeouts and upstream permissions. |
| Certificate verification error | A readable CA bundle configured through `jira.ca_bundle` or `phorge.ca_bundle`; container paths must exist inside the container. |
| Port 5000 occupied | Use `resprint --port 5001` or `resprint --demo --port 5001`. |
| HTML file lacks styling or interactions | CLI HTML references `/assets/...`; use the web UI or serve those assets at the expected path. |
