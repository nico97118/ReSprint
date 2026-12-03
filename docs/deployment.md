# Docker deployment

[Back to README](../README.md)

Published stable releases are available from [GitHub Container Registry][ghcr]
once the release image has been published. The same version tag supports
Linux amd64 and arm64. Set `VERSION` to the release version without the leading
`v`, then pull the image and start it with your existing configuration.

[ghcr]: https://github.com/nico97118/ReSprint/pkgs/container/resprint

```bash
VERSION=1.3.0
IMAGE="ghcr.io/nico97118/resprint:$VERSION"
docker pull "$IMAGE"
docker run -d --name resprint \
  --publish 127.0.0.1:5000:5000 \
  --env-file .env \
  --env RESPRINT_CONFIG=/app/settings.toml \
  --mount "type=bind,source=$PWD/settings.toml,target=/app/settings.toml,readonly" \
  "$IMAGE"
```

To build from source, run `docker build -t resprint:local .` from the
repository root and set `IMAGE=resprint:local` for the same run command.

Open `http://127.0.0.1:5000/`. Use `docker logs resprint` for startup and
access logs, and `curl --fail http://127.0.0.1:5000/healthz` to check the web
process independently of Jira, Tempo or Phorge. Docker also runs this health
check automatically. To recreate the container after rebuilding or changing
configuration, remove it first with `docker rm -f resprint`.

The image installs the locked `server` extra and the application as a regular
package in a two-stage Python 3.13 build. The runtime includes Gunicorn, the CLI,
templates and bundled frontend assets; it runs as UID/GID 10001. Source secrets,
local configuration and development dependencies are excluded from the image.
No npm installation is needed to build or run it.

Docker environment files use plain `KEY=value` lines: omit shell quotes and
variable interpolation. Pass `JIRA_API_TOKEN` and, when enabled,
`PHORGE_API_TOKEN` this way or through your platform's secret mechanism. Mounted
configuration and certificate files must be readable by UID 10001. For a custom
CA, add a read-only mount and set `jira.ca_bundle` or `phorge.ca_bundle` to its
path **inside** the container. Set `RESPRINT_CONFIG` to explicitly select the
mounted profile. Existing deployments using `/app/settings.toml` or the legacy
`/app/setting.toml` can still rely on the current-directory fallback. A
read-only TOML mount can hold tokens if needed. The service needs outbound
access to the configured services and no persistent volume.

Gunicorn defaults to two synchronous workers and a 300-second worker timeout
because report generation makes multiple Jira/Tempo/Phorge requests. Tune worker
count and timeout for representative workloads; each report also uses the
configured request concurrency. Override the complete Gunicorn argument set
through `GUNICORN_CMD_ARGS`, for example:

```bash
docker run -d --name resprint \
  --publish 127.0.0.1:5000:5000 \
  --env-file .env \
  --env RESPRINT_CONFIG=/app/settings.toml \
  --env 'GUNICORN_CMD_ARGS=--bind=0.0.0.0:5000 --workers=2 --timeout=600 --no-control-socket --access-logfile=- --error-logfile=-' \
  --mount "type=bind,source=$PWD/settings.toml,target=/app/settings.toml,readonly" \
  "$IMAGE"
```

Keep port 5000 inside the container for the built-in health check. For shared
hosting, place the service behind your authenticated HTTPS reverse proxy and
align its timeout with long report requests. Keep the application port
isolated from other access, restrict access to the proxy, and use log formats
that omit query strings. Viewers use the configured Jira account's permissions.
The local Waitress protections do not replace these hosting controls.

To run the image checks locally, use `bash scripts/docker-smoke.sh resprint:local`.
CI builds the image and runs the same checks for the non-root runtime, assets,
full web report and its embedded JSON export against local Jira/Tempo and Phorge
fixtures. No real service is contacted.
