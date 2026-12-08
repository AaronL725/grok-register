# AdsPower CLI standalone diagnostics preview

This preview checks local prerequisites and provides a user-confirmed CLI package installer. It does not launch the CLI, call vendor runtime APIs, operate browser profiles, or change existing Chromium, registration, reauthentication or CPA workflows. It is disabled by default and adds no dependencies to the default Docker image.

Save settings in the AdsPower CLI section of the WebUI and manually refresh the diagnostics. The server checks whether the official executable is on PATH or in the dedicated installation directory and whether the `ADS_API_KEY` environment variable is nonempty. Neither the secret nor the executable path is returned. Never store the secret in JSON or commit it to GitHub. Presence of both prerequisites does not establish a runtime connection.

- `adspower_enabled`: false by default; enables diagnostics only.
- `adspower_profile_limit`: defaults to 1; positive integer metadata for a planned management scope. Does not create, delete, allocate or launch profiles.
- `adspower_account_quota`: defaults to null (unverified). Enter the actual positive integer only after manual confirmation; the planned limit must not exceed it. This is not a concurrency setting or a used-profile count.

The administrator maintains the official runtime independently; see the [official documentation](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/README.MD). Do not expose the runtime management interface to the internet.

## Outstanding acceptance criteria

Real account permissions, Linux AMD64 runtime and versions, isolated container connectivity, authorized webpage operations, actual profile directory and vendor rate limits have not been verified. This preview is not a complete integration and does not claim a connected runtime or browser-operation support. Normal CI requires no secret.

## CI acceptance scope

The separate AdsPower diagnostics contract workflow includes offline diagnostics and an isolated Linux AMD64 / Node.js 22 npm package installation check. The latter resolves the official npm latest tag, installs that exact version with lifecycle scripts disabled, and verifies package metadata and the CLI entry file. It does not execute the CLI, start a service, read real credentials, or copy the package into the project image. The regular Tests workflow covers API, configuration, React contracts, and the disabled-by-default Docker path. Passing these checks verifies only package installation and offline diagnostic contracts, not browser kernels, runtime initialization, isolated container compatibility or actual connectivity. After enabling and saving the option in a locally accessed WebUI, the latest stable npm version is displayed; installation proceeds only after explicit confirmation. Node.js/npm must already exist on the server and the installer currently supports Linux AMD64 only. The default Docker runtime does not include Node.js, so it cannot install there. Each installed version is stored under ~/.local/share/grok-register/adspower-cli and the active symlink is changed atomically after verification. No privileges are elevated, the browser is not launched, and the installer is not exposed through remote/proxied WebUI. Profile management, runtime authorization and browser scheduling are not implemented.

## Standalone runtime and selected profiles (experimental)

An administrator starts the official CLI independently (for example, `ads start`) in the same network namespace as the application, for use only with owned or authorized websites. Configure `ADS_API_KEY` and optionally `ADS_LOCAL_API_PORT` (default 50325). This project connects to loopback only, with no proxy and no credential disclosure. When disabled, no vendor requests occur.

The WebUI can refresh actual runtime status and existing profiles. Save `adspower_profile_ids` as a comma-separated list of actual vendor IDs within the configured management limit. An explicitly confirmed per-profile smoke test opens an owned data: HTML test page only when the profile was not already open. Tests on the same profile are mutually exclusive and close the profile they opened. Browser kernels and account privileges must already be available; an actual test may consume vendor quota. No profile creation/deletion, fingerprint regeneration, proxy rotation, registration-worker assignments or third-party signups are implemented. Scheduler state is in process memory only, not a distributed scheduler.

The vendor response may contain sensitive browser configuration. The project exposes only profile ID, name and group name. A successful mocked CI check does not validate real account permissions, browser kernels or live runtime operation.

## Explicit CLI start and stop

The local WebUI can start or stop an installed CLI only after user confirmation. A private 0700 runtime HOME separates vendor PID files from other installations. The API key is not passed via command-line arguments or exposed to the WebUI. The vendor runtime may write credential files, check for updates or download kernels under its own implementation. Operate it as a separate service account or isolated container. The backend checks status again after start and stop rather than trusting the CLI exit code. In-memory scheduling requires a single Python backend worker and is not a distributed scheduler.

## Optional isolated container research setup

An optional `compose.adspower.yaml` overlay defines an official `adspower/adspower-cli:latest` sidecar, only when explicitly invoking `-f compose.yaml -f compose.adspower.yaml --profile adspower`. It shares the app's network namespace so both can access `127.0.0.1:50325`, without publishing the management port or mounting the Docker socket. The default Docker image and Compose invocation are unchanged. Set `ADS_API_KEY` outside the repository and run the command below to validate configuration only:

```bash
ADS_API_KEY='YOUR_KEY' docker compose -f compose.yaml -f compose.adspower.yaml --profile adspower config --quiet
```

Starting the vendor container requires a separate explicit `up` and actual authorized credentials. Neither runtime compatibility nor kernels have been validated with a real account. Docker administrators may inspect container environment variables, so use only trusted hosts. Local-only WebUI install/start actions are not intended to manage the sidecar across container boundaries; read-only status/catalog requests can use the shared loopback network.

## Acceptance inside an isolated container without the WebUI

Run `python -m scripts.adspower_study status` to check the already-running Local API, or `python -m scripts.adspower_study list` to inspect sanitized existing profiles. Once `adspower_profile_ids` is saved, `python -m scripts.adspower_study smoke PROFILE_ID --confirm` explicitly tests one self-authored data: page. The optional container overlay can run `docker compose -f compose.yaml -f compose.adspower.yaml --profile adspower exec app python -m scripts.adspower_study list`. Real API calls can count toward vendor limits; ordinary CI does not execute them.

A separate manual-only `adspower-live-acceptance.yml` is provided for real runtime startup and a read-only account catalog check. It requires `ADS_API_KEY` in the repository's `adspower-acceptance` GitHub Environment and manual authorization. Only the first-page count is emitted, and profile details are not uploaded. GitHub requires `workflow_dispatch` to exist on the default branch before manual triggering. Never inject the real secret into PR CI. This PR does not claim that the live acceptance has been performed.
