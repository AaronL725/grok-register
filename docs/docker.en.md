# Docker deployment

[Project home](../README.en.md) · [简体中文](docker.md)

See the [Compose file](../compose.yaml) and [first-start script](../docker/entrypoint.sh). Rebuilding the image preserves existing volume settings.

The Docker image provides the **React WebUI, FastAPI, and headless Chromium**. It does not provide the desktop Tk GUI.

## Requirements

- Docker Engine
- Docker Compose v2
- An AMD64 / x86_64 host. The image is currently validated for AMD64 only; native ARM64 support is not claimed.
- At least 1 GB of shared memory for Chromium (already configured in Compose).

## Start

Run from the repository root:

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 app
```

Open:

```text
http://127.0.0.1:8092
```

On first start, the entrypoint copies `config.docker.example.json` into the persistent configuration volume. You can then edit and save settings from the WebUI.

## Controlled remote access

The WebUI has no login by default. When exposing it through a reverse proxy, enable authentication and retain HTTPS:

```bash
export GROK_REGISTER_AUTH_USERNAME=admin
export GROK_REGISTER_AUTH_PASSWORD='replace-with-a-strong-password'
export GROK_REGISTER_SESSION_SECRET="$(openssl rand -hex 32)"
export GROK_REGISTER_ALLOWED_HOSTS=127.0.0.1,localhost,webui.example.com
docker compose up -d
```

Do not change `127.0.0.1:8092` to a public listener. The reverse proxy should preserve `Host`, set `X-Forwarded-Proto: https`, and add access control and rate limiting. See [WebUI authentication](webui-auth.en.md) for the complete setup.

Compose defaults to trusting forwarded headers from `127.0.0.1` only. An administrator can explicitly configure `GROK_REGISTER_FORWARDED_ALLOW_IPS` for other trusted local proxy sources; do not use `*`. Non-local Hosts require authentication.

## Use a published GHCR image

To pull a published image instead of building it locally:

```bash
export GROK_REGISTER_IMAGE=ghcr.io/aaronl725/grok-register:latest
docker compose pull
docker compose up -d --no-build
```

Replace `latest` with a specific version such as `1.2.3` or `1.2.3-rc.1` to pin a release. Stable releases receive `v1.2.3`, `1.2.3`, `1.2`, `1`, `latest`, and `sha-<commit>` tags. Prereleases retain their version and SHA tags but do not update `latest`.

### Maintainer release workflow

Skip this step for deployment. Pushing a version tag triggers a release.

```bash
git tag -a v1.2.3 -m "v1.2.3"
git push origin v1.2.3
```

GitHub Actions runs the full test suite, builds and publishes the AMD64 image, then creates a GitHub Release with generated release notes. After the first publish, check the container package visibility in GitHub Packages. Set it to Public if anonymous pulls are desired.

## Persistent data

Compose creates two named volumes:

| Volume | Contents |
| --- | --- |
| `grok-register-config` | `config.json` |
| `grok-register-data` | SQLite database, account TXT/pending files, mailbox credentials, Outlook mailbox pool, risk quarantine, proxy state, tokens, CPA credentials, and browser screenshots |

Recreating the container or running `docker compose down` does not remove these volumes.

**Do not run `docker compose down -v` unless you intend to delete all persistent data.**

### Check the configuration volume

Verify readability without printing credentials to the terminal.

```bash
docker compose exec app test -r /app/config/config.json
```

The following commands overwrite the container configuration. Back up the original file and check container paths first.

```bash
docker compose cp ./config.json app:/app/config/config.json
docker compose exec -u root app chown grok:grok /app/config/config.json
docker compose restart app
```

### Backup and restore

Finish active tasks and stop all services using these volumes first. SQLite uses WAL mode; archiving a live data directory cannot guarantee a consistent backup. These commands archive the persistent volumes using one-off containers while the service is stopped:

```bash
docker compose stop app
docker compose run --rm --no-deps -T --entrypoint tar app -czf - -C /app/config . > grok-register-config.tar.gz
docker compose run --rm --no-deps -T --entrypoint tar app -czf - -C /app/data . > grok-register-data.tar.gz
docker compose start app
```

Check that both archive commands succeed before relying on the backup. For restoration, stop every database user, restore the complete matching data volume (never mix SQLite main and WAL files from different backups), then restart the service. Back up custom paths outside the volumes separately.

## Runtime notes

- Chromium runs headless in the container; `cpa_headless` also defaults to `true`.
- The container runs as a non-root user. Docker explicitly enables Chromium's `--no-sandbox` mode for container compatibility.
- The WebUI port is bound to host `127.0.0.1`; it is not exposed to the LAN or public internet by default.
- The image includes Chromium and the Python dependencies required by the WebUI. Optional `sing-box` is not bundled. VLESS, VMess, Trojan, Hysteria2, TUIC, and Shadowsocks nodes require an AMD64 sing-box binary to be mounted separately and selected with `proxy_singbox_path`.
- Copy proxy source files into the persistent data volume, then set the absolute path in the WebUI:
  ```bash
  docker compose cp ./proxies.txt app:/app/data/proxies.txt
  ```
- Advanced proxy protocols require a separately mounted Linux AMD64 sing-box binary. Make it executable on the host, then add this Compose override:
  ```yaml
  services:
    app:
      volumes:
        - ./sing-box:/usr/local/bin/sing-box:ro
  ```
  Set `proxy_singbox_path` to `/usr/local/bin/sing-box` in the WebUI.
- The Docker deployment is intended for WebUI use and does not provide the desktop Tk GUI.

## Common commands

```bash
# Status
docker compose ps

# Logs
docker compose logs -f app

# Restart
docker compose restart app

# Stop the container while preserving volumes
docker compose down

# Rebuild
docker compose build --no-cache
docker compose up -d
```

The container health check calls the local `/health` endpoint. It does not launch Chromium, run registration, or perform external account actions.
