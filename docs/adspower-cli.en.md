# Optional standalone AdsPower CLI integration (experimental)

[Project home](../README.en.md) · [简体中文](adspower-cli.md)

> [!WARNING]
> This integration is off by default. Recorded tests found that the standalone CLI HTTP API accepted unauthenticated requests. Keep it private. WebUI login only protects this project’s own UI and API.

The guide describes supported features first. Historical findings at the end apply to the versions and environments tested.

This opt-in feature provides diagnostics, a user-confirmed CLI installer and runtime controls, an existing-profile catalog, manual owned-page acceptance, and optional batch-registration profile leasing. It is disabled by default and adds no dependencies to the default Docker image.

Save settings in the AdsPower CLI section of the WebUI and manually refresh the diagnostics. The server checks whether the official executable is on PATH or in the dedicated installation directory and whether the `ADS_API_KEY` environment variable is nonempty. Neither the secret nor the executable path is returned. Never store the secret in JSON or commit it to GitHub. Presence of both prerequisites does not establish a runtime connection.

- `adspower_enabled`: false by default; enables optional diagnostics and manual management endpoints.
- `adspower_profile_limit`: defaults to 1; maximum number of manually selected existing profiles, not an account entitlement.
- `adspower_account_quota`: defaults to null (unverified). If manually confirmed, the management limit must not exceed it.
- `adspower_profile_ids`: empty by default; comma-separated existing IDs. Owned-page tests require a saved selection.
- `adspower_managed_cli_registration`: false by default; explicitly allows batch registration to lease and rotate the selected profiles.

The administrator maintains the official runtime independently; see the [official documentation](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/README.MD). Do not expose the runtime management interface to the internet.

## Actual live acceptance state (2026-12-09)

**Real account and browser operations passed** in [manual workflow #48128897492](https://github.com/AaronL725/grok-register/actions/runs/48128897492). On GitHub-hosted Ubuntu 24.04, official CLI 2.1.7 listed existing profiles, launched the selected Chrome 157 profile, verified a self-owned `data:` page through CDP, and closed the profile. This project's durable start/list/close lifecycle passed. The separately authorized non-root Debian `live-container` job installed the official CLI/kernel and **passed** actual CDP, profile lifecycle and cleanup, not mocks.

**Unresolved vendor security prerequisite:** The same run's raw HTTP Local API accepted read-only requests with absent, invalid and configured Bearer credentials, so the strict negative controls correctly reported `authentication_not_enforced` and the overall workflow is red. Same-user process ownership attestation does **not** supply upstream per-request HTTP authorization. No verified standalone CLI option to enable enforcement is documented; use only a trusted, single-tenant Linux host and do not publish the Local API or CDP listener.

**Not live-verified:** a complete third-party registration through a real AdsPower profile. Ordinary PR CI never accesses paid-account credentials.

## Batch registration and fingerprint-profile scheduling

The batch integration is off until these settings are saved and `ADS_API_KEY` is available to the project-managed official CLI process:

```json
{
  "adspower_enabled": true,
  "adspower_managed_cli_registration": true,
  "adspower_profile_ids": "EXISTING_ID_1,EXISTING_ID_2",
  "adspower_profile_limit": 2,
  "adspower_active_limit": 2,
  "proxy_mode": "direct"
}
```

The profile identifiers above are placeholders. Structural validation does not verify that profiles exist.

Runtime behavior:

- Each account attempt leases one selected profile. Selection is round-robin and the same profile is never used by two workers at once.
- `adspower_active_limit` bounds concurrent registration profiles. Extra workers wait for a lease instead of taking over or closing an externally opened profile.
- The verified official CLI closes only profiles claimed by the project. Site state for `accounts.x.ai`, `auth.x.ai` and `grok.com` is cleared before and after use. Saved profiles and fingerprint settings are never deleted or modified.
- Failed or unverified cleanup aborts the batch and retains the durable ownership claim; unknown state is never reported as a clean close.
- With only registration mode enabled, the WebUI may list and close profiles launched by this project, but it cannot manually start a new profile.
- When there are fewer profiles than accounts, profiles are reused in pool order. No fingerprint is regenerated; this integration schedules existing environments only.
- Batch startup verifies Linux `/proc` ownership, the isolated CLI, runtime credentials and a nonempty profile selection. macOS and Windows desktop runtimes do not satisfy this ownership model.
- `proxy_mode` must be `direct`. The browser network belongs to the AdsPower environment; the project does not read or copy vendor proxy credentials. Mailbox, SSO-risk and CPA HTTP calls also remain direct. If the profile itself uses a proxy, the application-side direct egress is a separate network boundary that must be evaluated explicitly.

## CI acceptance scope

The separate AdsPower diagnostics contract workflow includes offline diagnostics and an isolated Linux AMD64 / Node.js 22 npm package installation check. The latter resolves the official npm latest tag, installs that exact version with lifecycle scripts disabled, and verifies package metadata and the CLI entry file. The isolated installer E2E job also runs the real `status` command without credentials, but does not start a live service, read real credentials, or copy the package into the project image. The regular Tests workflow covers API, configuration, React contracts, and the disabled-by-default Docker path. Passing these checks verifies package installation, the CLI's offline `status` command and local diagnostic contracts, not browser kernels, runtime initialization, isolated container compatibility or actual connectivity. After enabling and saving the option in a locally accessed WebUI, the latest stable npm version is displayed; installation proceeds only after explicit confirmation. Node.js/npm must already exist on the server and the installer currently supports Linux AMD64 only. The default Docker runtime does not include Node.js, so it cannot install there. Each installed version is stored under ~/.local/share/grok-register/adspower-cli and the active symlink is changed atomically after verification. The installer itself does not elevate privileges, launch the browser or schedule a profile; registration scheduling runs only after the explicit switch above is saved and a batch starts. It is not exposed through remote/proxied WebUI. Read-only catalog, owned-page CDP and durable managed sessions have passed the real authorized run #48128897492; upstream raw HTTP request authentication remains unenforced.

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

A separate manual-only `adspower-live-acceptance.yml` is provided for real runtime startup and a read-only account catalog check. It requires `ADS_API_KEY` in the repository's `adspower-acceptance` GitHub Environment and manual authorization. Only fixed diagnostic categories are printed; profile details and raw vendor responses are not uploaded. GitHub requires `workflow_dispatch` to exist on the default branch before manual triggering. Never inject the real secret into PR CI. Passing offline CI does not constitute live account acceptance.

## Safe GitHub Actions live acceptance (manual only)

The public repository provides [AdsPower live runtime acceptance](https://github.com/AaronL725/grok-register/actions/workflows/adspower-live-acceptance.yml), but authenticated acceptance does not run in ordinary PR CI. A repository administrator must explicitly start it:

1. Go to **Settings → Environments** and create/open `adspower-acceptance`. Add the **Environment secret** `ADS_API_KEY`. Do not put the actual key in YAML, code, PRs, issues, workflow inputs or command arguments. The connected GitHub integration cannot set secrets for you.
2. Open **Actions → AdsPower live runtime acceptance (manual only) → Run workflow**, choose `main` and select `authorized`. Credentialed runs are limited to `main` and do not run for pull requests.
3. The workflow uses GitHub-hosted Ubuntu 24.04 and Node.js 22, installs the exact npm CLI version `2.1.7`, isolates `HOME`, verifies startup and checks the read-only loopback profile catalog with **absent Authorization, random invalid API key, and the configured key**. Both negative controls must be explicitly rejected and the positive request must return a well-formed success response. No profile details or raw vendor logs are printed or uploaded.
4. On exit it calls the official `ads stop` and removes the temporary home. A pass verifies local authentication enforcement on that Linux runner; it does **not** prove cloud entitlement, browser-kernel installation, DevTools connectivity, owned-page execution or any third-party workflow.

**Credential note:** The vendor CLI may temporarily write the key to its own state files, and the GitHub-hosted runner and vendor are separate trust domains. Rotate/revoke the testing key and delete the unused environment secret afterward. Committing a key to a public repository is not safe even if the commit is subsequently deleted; never do so.


## Optional isolated CLI read-only catalog (explicit opt-in)

The GitHub Actions [credential-control run](https://github.com/AaronL725/grok-register/actions/runs/48108198890) verified that the standalone Local API accepts absent, invalid and configured Authorization headers after successful startup. The independent [no-secret bootstrap experiment](https://github.com/AaronL725/grok-register/actions/runs/48109113970) showed that a structurally similar all-zero test key instead causes CLI startup to exit 1 without a confirmed running service. These are **different security layers**; the latter is not proof of a specific vendor cloud-auth error.

A separate, **disabled-by-default**, opt-in setting `adspower_managed_cli_readonly` enables profile catalog reads through the official `ads get-browser-list` command rather than directly trusting an unprotected HTTP endpoint. This requires the *same operating-system user*, a non-symlinked private 0700 runtime directory, a positively identified managed vendor child, an active runtime status, and matching configured and stored bootstrap credentials. All results are limited to ID, name and group; original CLI responses, cookies, proxy configuration and credentials are never returned to the WebUI. Any mismatch fails closed. The existing Local API per-request authentication mode remains the default and is not relaxed.

**Important limits:** This is a locally trusted-process model, **not** equivalent to the desktop App's per-request API Key enforcement. Use only on a dedicated, trusted, single-user Linux host with no untrusted local programs and no published Local API ports. It is not supported across an unverified Docker sidecar or on an unknown remote runtime. Browser start and owned-page smoke testing deliberately remain behind the original strict authentication checks. The setting does not integrate with third-party signups or profile rotation, and live tests of this adapter on your host are still pending.

Setup: enable `adspower_enabled`, install and start the CLI with the existing explicit local admin controls, then enable `adspower_managed_cli_readonly` in the WebUI and save. Click "Check runtime and existing profiles". If ownership or bootstrap state cannot be proven, the API refuses the request rather than falling back to raw unauthenticated HTTP. Do not confuse the label `managed_cli_local_process` with cloud authorization.

The manual Actions acceptance workflow additionally checks `ads get-browser-list` using the official CLI and validates only that its structured response is present before performing the existing strict HTTP negative/positive controls. The raw CLI catalog remains private on the ephemeral runner and is destroyed during cleanup. The CLI catalog check is a *separate* signal and cannot make failed HTTP security verification pass.


## Optional manual browser session management (separate from registration)

Starting 2026-12-09, the local WebUI can **manually launch, list, and close preselected existing** AdsPower browser profiles beyond one-shot owned-page smoke tests. Enable `adspower_enabled` and `adspower_managed_cli_sessions`; save the eligible profile IDs under `adspower_profile_ids` and the concurrency cap under `adspower_active_limit` (default 1, no greater than `adspower_profile_limit`). Start the isolated official CLI, refresh sessions, and explicitly open or close each selected profile.

The controller uses the official `get-browser-active`, `open-browser`, and `close-browser` commands. It checks process/OS-user ownership, private runtime home and matching bootstrap credential, and accepts only local CDP addresses. The private 0600 registry `~/.local/share/grok-register/adspower-runtime/managed-profiles.json` records which profiles **this application itself opened**. It never adopts or closes an externally launched profile or returns credentials, CDP WebSocket addresses, or browser content to the WebUI. Atomic writes and an OS file lock serialize session changes across local WebUI workers. A changed CLI PID can be accepted only after every previously recorded profile is confirmed inactive. Close these managed browser sessions before stopping the CLI. Profile launch is a real operation that may consume plan resources.

**Security:** the upstream standalone CLI Local API did not enforce per-request Bearer authentication in [Actions #48116392058](https://github.com/AaronL725/grok-register/actions/runs/48116392058): no-Key and invalid-Key requests succeeded. This feature does **not** disable the existing fail-closed HTTP authentication checks. It only allows operations through the verified, private, same-user local CLI process and restricts write actions to same-origin localhost WebUI. Never expose raw Local API or CDP ports to untrusted networks or processes. This feature does not assign profiles to registration workers, rotate identities, or automate third-party websites. Chrome 157/CDP owned-page operation has been proven live; this new persistent session-control path still requires live validation on its target host.


### Reusable locally scoped Python browser adapter

`adspower_runtime_process.temporary_managed_browser(profile_id, config)` is a Python context manager that opens exactly one saved profile in the verified private CLI, yields a real `DrissionPage.Chromium` instance for explicitly authorized caller-owned page operations, then closes the profile and verifies it becomes `Inactive` when the context exits. It holds the local CLI lifecycle lock while in use. The WebUI still exposes only the self-authored-page smoke and never allows arbitrary remote navigation. The scoped adapter refuses to take over a profile already open in a persistent manual session.


### Real live acceptance of project-managed profile sessions

The manual `AdsPower live runtime acceptance (manual only)` workflow now includes an independent **run_project_sessions** opt-in. It exercises the project's actual `start_managed_profile`, `list_managed_sessions`, and `stop_managed_profile` against the ONE explicitly authorized existing profile from the private GitHub Environment Secret. It checks same-user vendor process ownership, a private durable ownership record, real Active/Inactive transitions, and confirmed cleanup. It is separate from `run_owned_browser_smoke` and does not reveal credentials, private profile IDs, browser content, or CDP endpoints. Its script maps the workflow's existing global official npm install into the production code's trusted path checks, but does not test the app's own installer.

Do not claim the persistent WebUI profile lifecycle is field-proven until that opt-in live test passes. Even then the vendor's separate raw HTTP Local API authentication failure remains unresolved and must never be silently treated as passed.

The scoped `temporary_managed_browser` adapter now uses the same cross-process session lease and durable ownership record as the manually managed profiles. If the vendor times out during launch and cleanup cannot be verified, the claim remains to support explicit recovery. The scoped adapter holds the session lock for its entire lifetime: use it for short owned-page tasks, not long-running parallel work.


### Safe access to the localhost-only VPS WebUI

AdsPower profile actions are privileged and the WebUI write endpoints intentionally require a localhost caller and matching origin. Do not expose them through an unauthenticated public reverse proxy. To control the CLI on your own VPS, open an SSH local tunnel from your trusted workstation:

```bash
ssh -N -L 8092:127.0.0.1:8092 your-vps
```

Open `http://127.0.0.1:8092` locally while the VPS runs `python -m web.server` using its default `127.0.0.1:8092` binding. The tunnel allows remote administration without exposing the raw AdsPower Local API, CDP port, or WebUI publicly. Use a trusted SSH account and device; server firewall/SSH configuration remains administrator-managed.


## Optional same-user Docker deployment (Linux AMD64)

The legacy `compose.adspower.yaml` sidecar runs as a different process/user/filesystem from the app, so it cannot satisfy the project's same-user Node child/process attestation. The standalone vendor HTTP Local API has also accepted invalid/missing Bearer tokens in live tests. **Do not treat the legacy sidecar as a verified secure browser-management path.**

`compose.adspower-managed.yaml` builds the optional `adspower-runtime` Dockerfile target. This adds only Node.js 22 and npm to the existing application image; it does **not** bundle/install/distribute the official AdsPower CLI or its Chrome kernels during image build. The app and CLI run as the same non-root `grok` UID 10001, with a private named volume for the actual CLI install and runtime data. Plain `docker build .` still selects the original lightweight application image.

On a trusted Linux AMD64 VPS with Docker host networking support, export your `ADS_API_KEY` and run:

```bash
docker compose -f compose.yaml -f compose.adspower-managed.yaml up --detach --build
```

Optionally set `ADSPOWER_CLI_API_PORT` (default 50325; numeric 1024–65535) if this host already uses the default port. Open an SSH tunnel to the server's `127.0.0.1:8092` WebUI, explicitly enable the AdsPower feature, confirm installation of the official CLI, start the verified local runtime, install the matching Chrome kernel, and open a preselected owned profile. Do not place API keys in JSON or Git.

**Security boundary:** this optional Linux-only Compose uses `network_mode: host`, removes inherited published ports, and forces Uvicorn to listen at `127.0.0.1:8092` so privileged WebUI requests retain true localhost origin/client semantics. Host networking shares the entire VPS networking namespace. The unprotected upstream CLI Local API also becomes reachable to other local host processes, so **only use this on a trusted single-tenant machine**. Do not combine the legacy and same-user AdsPower Compose overlays. The Debian container's actual vendor Chrome kernel/CDP live behavior remains unverified; CI only checks image build, user permissions, Node/npm and localhost routing.


### Real browser acceptance for the same-user Docker image

The manual `AdsPower live runtime acceptance (manual only)` workflow now also offers `run_container_smoke` (default off). Only when the administrator explicitly sets `authorized=true`, checks this input, and provides a profile-matching `kernel_version` (e.g. 157), it builds the optional `adspower-runtime` image on a temporary GitHub Ubuntu runner and launches a non-root Linux container with private `ADS_API_KEY` and `ADS_ACCEPTANCE_PROFILE_ID` Environment Secrets.

Inside the ephemeral container, it uses the app's own installer to install pinned official CLI 2.1.7 at runtime, boots the owned CLI, downloads and confirms the official Chrome kernel, attaches via real DrissionPage/CDP to a self-authored `data:` page, verifies persistent manual profile start/list/close, and stops the CLI. It does not navigate third-party registration sites, print credentials/profile IDs/CDP addresses, or redistribute kernel binaries in a public image.

**Read the separate `live-container` job result**: ordinary Docker build and Node/npm CI passing does not prove the vendor browser kernel can execute in the Debian image. The vendor's separate HTTP Local API per-request authentication failure is still unresolved regardless of this job's result. This live job requires a fresh manual workflow dispatch by the account holder.


### 2026-12-09 live acceptance entrypoint repair

[Manual run #48126780327](https://github.com/AaronL725/grok-register/actions/runs/48126780327) reconfirmed the real official CLI catalog and selected-profile CDP owned-page smoke on Ubuntu. The newly introduced project session and container jobs stopped *before testing their actual browser paths* with `ModuleNotFoundError: adspower_runtime_process` and `ModuleNotFoundError: adspower_installer`, respectively. Invoking `python scripts/name.py` does not necessarily include the repository root in `sys.path`. The workflow now runs `python -m scripts.name`, preflights both imports without Secrets, and regular CI exercises these real module entrypoints in clean subprocesses.

**One selected profile, sequential jobs:** `live-container` now waits until `live-readonly` finishes, to avoid simultaneously opening the same existing profile from different hosted runners. The container job continues if native strict HTTP-negative controls fail after finishing; canceling the workflow prevents container launch.

This does not change vendor raw HTTP Local API security. Official documentation describes mandatory API-key validation **when security verification is enabled** in the AdsPower client. Public standalone CLI documentation explicitly supports `ads start -k <KEY>` as the bootstrap credential, but no confirmed standalone CLI option that enables per-request authentication was found. Missing/incorrect HTTP Keys being accepted is therefore a verified security state for the tested setup, not proof of the vendor's internal root cause. Official AdsPower guidance is needed to establish how to enable enforcement in standalone CLI.


## Shared browser session contract (owned-page tests)

`owned_browser_session.py` exposes two deliberately distinct, short-lived browser lifecycles:

- `local_browser_session(options)`: creates a new DrissionPage Chromium and a blank tab, then closes the tab and calls `browser.quit(del_data=True)` for its disposable local profile.
- `managed_browser_session(profile_id, config)`: uses the already verified `temporary_managed_browser` controller to obtain an existing AdsPower Chromium, creates a **fresh tab**, and closes that tab before the official CLI verifies/closes the selected profile. It **never** calls `browser.quit(del_data=True)` on a saved AdsPower environment.

Both expose the same read-only `session.browser`, `session.page`, and `session.backend` attributes for self-owned page testing. The actual owned-page CDP smoke now uses the shared AdsPower session contract; unit tests cover normal exit, caller exceptions and tab-creation failure.

**Scope:** this owned-page adapter remains separate from third-party registration. Registration uses `adspower_registration.py` and the `registration_managed_browser` ownership path, with separate permissions and acceptance scenarios. Both share CLI close and durable claim checks. The vendor's raw HTTP API authentication issue remains separately tracked.


## Owned signup sandbox end-to-end acceptance (added 2026-12-09)

`owned_signup_sandbox.py` and `owned_signup_e2e.py` use the shared `BrowserSession` contract introduced in PR #152. A temporary self-owned HTTP server exercises page loading, simulated email entry, form submission, in-memory verification and completion in the **same page flow** for native Chromium or one explicitly selected AdsPower profile. The server binds only to `127.0.0.1` on a random port, requires a fresh per-run token and accepts only `@example.test` addresses. **No real accounts, email delivery or third-party signup site is involved.**

- Native Chromium manual run: `python -m scripts.owned_signup_e2e --backend chromium --confirm`.
- Manually selected existing AdsPower profile: save `adspower_enabled=true`, `adspower_managed_cli_owned_page=true` and the selected `adspower_profile_ids`, start the project's verified managed CLI under the same trusted Linux user, then run `python -m scripts.owned_signup_e2e --backend adspower --profile-id SAVED_ID --confirm`.
- In the local WebUI, refresh the saved profile catalog and click **Test owned signup sandbox (simulated)**. The endpoint requires a loopback same-origin POST, explicit confirmation and a saved existing profile that is not already open.
- Credential-free CI: `python -m pytest -q tests/test_owned_signup_sandbox.py tests/test_owned_browser_session.py tests/test_adspower_web.py`. Coverage includes actual loopback HTTP requests, rejected inputs and missing tokens, shared browser-page behavior, cleanup on failure and local-only endpoint authorization. CI does not launch a real AdsPower browser automatically.
- Existing AdsPower profile data must be retained; official managed CLI control handles profile shutdown and validation. Never dispose of an existing managed profile as a native temporary Chromium directory.
- AdsPower SunBrowser 157 does not acknowledge DrissionPage 4.1.1.4's raw `Input.dispatchMouseEvent`, so this owned fixture uses DOM submit on the AdsPower backend and waits for the local server to receive the actual `/signup` and `/verify` POSTs. Native Chromium still uses physical clicks. This input adapter applies only to the owned fixture; third-party registration and profile scheduling are unchanged.

This isolated sandbox is separate from third-party registration, which uses the `adspower_managed_cli_registration` integration above. Neither path generates or changes fingerprints, and neither changes raw vendor HTTP authentication. The previously passing self-owned `data:` CDP smoke does not establish live third-party registration acceptance. Keep all Local API and CDP ports private.

## Automatic owned sandbox live acceptance

`AdsPower owned sandbox acceptance (automatic)` runs when changes to the owned browser sandbox, its CLI runtime, Docker image or dependency files reach `main`. It reuses `ADS_API_KEY` and the single dedicated test `ADS_ACCEPTANCE_PROFILE_ID` from the existing `adspower-acceptance` Environment. Chrome kernel 157 is the default; the Environment variable `ADS_ACCEPTANCE_KERNEL_VERSION` can override it. Existing Environment approval rules still apply. Automatic and manual acceptance share a concurrency group. The automatic job tests only the owned loopback sandbox and the selected profile's lifecycle; it does not run third-party registration tasks. The original manual workflow and separate vendor HTTP authentication check remain unchanged. Missing credentials, incompatible kernels or failed tests do not count as passes.

<details>
<summary>Historical test reports · December 2026</summary>

## Live-test report findings (2026-12-08)

The Linux VM reproduced npm TLS-chain errors behind an intercepting proxy. The installer and standalone CLI now forward only allowlisted certificate/proxy settings (notably `NODE_EXTRA_CA_CERTS` and `NODE_USE_ENV_PROXY`), never `NODE_OPTIONS`, app secrets or npm tokens. npm version lookup requires an explicit click. Failures map to fixed, sanitized error categories rather than returning arbitrary vendor output.

`ERROR - ERR` and `ERROR - INVALID` demonstrate a vendor startup rejection but do **not** establish that the API key is revoked: the upstream message admits either an invalid login state or an incorrect key. The vendor states its standalone CLI does not share the desktop client's local caches or kernels. A green Local API indicator on a Mac does not establish that a separate Linux CLI is authenticated, although official API-key headless mode can work on multiple devices. Verify the test machine's authorized account, key, permissions, egress IP, clock and trusted CA before seeking vendor support about the specific rejection.

**Key at rest:** the official CLI may itself write the API key in plaintext to vendor-managed `.adspowerCli` store/PID files. Our runtime uses an isolated 0700 HOME but cannot promise the vendor avoids persistent secrets. Use a trusted service user/container. Do **not** modify individual vendor store fields: doing so may break lifecycle operations. Stop the runtime using the vendor command and only then remove the isolated runtime directory when it is no longer needed.

The official Local API limit is **1 request/second**; its global one-second throttle is intentional. The `/status` endpoint checks reachability only, returning `authenticated: null`, `profile_permission: not_checked`, not an authentication failure. Successfully listing profiles verifies more than transport reachability. Management capacity fields are metadata rather than evidence of account entitlement. Upstream npm dependency warnings should be addressed by the vendor and audited in trusted deployments; pin an actually tested image digest instead of relying on the optional Sidecar's moving `latest` tag.

## Cleanup after a failed start (2026-12-08)

The vendor CLI can leave a detached Node child following a rejected cloud authentication, even when no Local API is listening. After failed startup, the project asks the official `ads stop` command to clean up **only when the child PID in the isolated HOME's vendor state file is verifiably running from this project's managed package directory**. The explicit stop action also permits this cleanup. To avoid signaling an unrelated process after PID reuse, automatic cleanup is only attempted when the Linux `/proc` command line proves the child belongs to this managed runtime. Corrupt vendor state, changed internal formats or an unverifiable process leave cleanup to an administrator; do not repeatedly start the CLI after `runtime_cleanup_failed` / `runtime_cleanup_unverified`. An unreachable WebUI runtime now reports `authenticated: null`, not that the API key has been rejected.

## Third live retest and authentication boundaries (2026-12-08)

The PR #136 live-test report verified failed-start cleanup, unknown authentication state when the runtime is unreachable, and favicon routing. It recorded 590 tests passed, 10 skipped and zero failures. Vendor runtime startup remains rejected; successful cleanup is not successful authentication.

- A desktop Local API response of `code: 0` with security verification disabled demonstrates an existing logged-in session and a reachable interface, not validation of the supplied key. See the [official API overview](https://localapi-doc-en.adspower.com/docs/Rdw7Iu). Treat keys pasted into conversations, reports or shared files as potentially exposed; rotate them using the official account controls rather than reusing old values.
- The official [CLI documentation](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/README.MD) supports `ADS_API_KEY` and does not require a prior `ads login` command. The report observed a credential-store message mentioning `ads login` in npm 2.1.7, but no corresponding help entry. The public GitHub main package manifest still identifies 2.1.6. This does not establish that standalone CLI startup requires a desktop session or D-Bus/keyring. Ask the vendor to clarify release provenance and which feature owns that message; do not modify vendor authentication code or copy session files.
- The test VM could not connect directly and used a TLS-intercepting proxy. HTTP 200 proves receipt of an HTTP response, not equivalence to the intended authentication path. Manual calls to undocumented endpoints are not equivalent to official CLI requests. A super-admin role alone does not prove entitlement to every product or runtime.
- Live acceptance remains outstanding. Supply AdsPower support with sanitized CLI, OS and Node versions, failure time, error category and network context, and ask about standalone runtime entitlement, release provenance and credential-store requirements. Do not send the key, disable TLS verification or modify internal vendor authentication state. No alternative login or authentication bypass is implemented by this project.

## macOS standalone runtime report and security verification (2026-12-08)

The latest report observed that standalone CLI 2.1.7 on macOS arm64 could start, but the read-only profile catalog returned code 0 for correct, incorrect and absent Authorization headers. The real desktop App, with security verification enabled, accepted the correct key and rejected a mismatched key. These are different authentication paths: reachability, an exit code or a successful read-only response does not establish cloud authentication. Direct calls to internal endpoints are not equivalent to actual runtime requests; the proposed regional mismatch remains unverified. Earlier version comparisons also clarified that the login message belongs to a separate client authorization mode, not a prerequisite for ordinary standalone CLI usage.

Before returning catalog metadata or running the manually selected owned-page test, the project now requires explicit rejection of both missing and incorrect credentials by the same read-only loopback endpoint and a valid response with the configured credential. If either negative control succeeds or the rejection cannot be verified, the project refuses to proceed. Negative responses are never returned to the UI or logged. Probes obey the existing one-request-per-second limit. This checks local endpoint enforcement only; it does not prove cloud authentication or account entitlement, and cannot replace vendor-side access control. Do not expose management endpoints to the internet or use undocumented startup options, internal endpoints or client credentials to circumvent verification.

The report reused an existing App browser kernel; independent kernel installation remains incomplete and is not full Linux acceptance. This change does not expand platform support, automated profile management, third-party signups or internal vendor authentication.

## GitHub-hosted live result and standalone CLI security verification (2026-12-09)

[Run #48105775301](https://github.com/AaronL725/grok-register/actions/runs/48105775301) successfully installed and started the official `adspower-browser@2.1.7` on GitHub-hosted Ubuntu 24.04 / Node.js 22. However, the read-only profile catalog accepted a request **without** an Authorization header. The verifier failed closed with `authentication_not_enforced` at the first negative control; subsequent incorrect-key and valid-key controls were not run, and browser-kernel readiness was not tested. This is neither proof of cloud authentication nor proof of an invalid credential or complete integration acceptance.

The [official Local API overview](https://localapi-doc-en.adspower.com/docs/Rdw7Iu) identifies security verification as a separate switch, and the [2025-09-26 vendor release notes](https://help.adspower.net/docs/chan-pin-geng-xin-ri-zhi-2025-09-26) describe how existing accounts previously defaulted to it being disabled. The [official standalone CLI entrypoint](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/src/index.ts) and published commands do not document an option for enabling it in a standalone runtime, which does not share the desktop client's local runtime files. **Do not assume toggling the desktop setting configures the standalone CLI, and do not remove application-side security checks to make tests pass.** [Issue #138](https://github.com/AaronL725/grok-register/issues/138) records the verified evidence and vendor questions. Repeat the opt-in read-only live acceptance only after the vendor confirms a supported secure standalone configuration.

## Real browser and CDP owned-page acceptance (2026-12-09)

The latest manual [Actions #48111018418](https://github.com/AaronL725/grok-register/actions/runs/48111018418) confirmed that official CLI 2.1.7 starts on Ubuntu and runs `ads get-browser-list`. Its HTTP Local API still accepted a random incorrect Key, so the strict request-authentication check failed. Previous workflows never actually launched a browser kernel or attached to CDP, and must not be described as real browser acceptance.

A **disabled-by-default, manually selected, single-profile** browser smoke test is now available:

1. On a trusted, dedicated Linux host enable and save `adspower_enabled`, `adspower_managed_cli_readonly`, `adspower_managed_cli_owned_page`, and a single existing test profile ID under `adspower_profile_ids`. Directory access and actual browser smoke are separate opt-ins.
2. If required, save a Chrome major kernel version matching that profile under `adspower_kernel_version` (for example 157). Start the managed CLI and click **Confirm Chrome kernel install**. This calls the official `ads download-kernel` with a bounded timeout and requires the final `completed` state; 100% downloaded does not mean fully installed. No profile or fingerprint is created or changed.
3. Refresh existing profiles and click **Test owned page** on the saved ID. The application verifies same-user private Linux runtime ownership and matching bootstrap credentials, checks that the selected profile is not already open, runs official `ads open-browser` for **one** profile, validates the loopback-only CDP WebSocket, opens a self-authored `data:` page through DrissionPage, verifies its content, then invokes `ads close-browser`. Browser startup can affect the profile's local session state, so use a dedicated test profile.
4. The same explicit operations are available under the service account through `python -m scripts.adspower_study kernel-install 157 --confirm` and `python -m scripts.adspower_study smoke <saved-profile-id> --confirm`.

For **manual GitHub Actions** testing, add `ADS_ACCEPTANCE_PROFILE_ID` privately under Settings → Environments → `adspower-acceptance` → Environment secrets, alongside `ADS_API_KEY`. Run the workflow on `main` with `authorized` and `run_owned_browser_smoke` checked; optionally set `download_kernel` and an exact matching `kernel_version`. The workflow opens only that existing selected profile, uses Playwright to verify a self-authored `data:` page over loopback CDP, and closes the profile; it never uploads catalog details, CDP addresses, keys or page contents. The GitHub-hosted runner is ephemeral and the kernel may need downloading again each run.

**Interpretation:** `Owned browser/CDP smoke: PASS` is evidence of a real browser/CDP session for this one test profile on that runner, **not** evidence of third-party site automation or vendor per-request HTTP Key enforcement. The separate strict HTTP verification may still fail and mark the overall job red. An offline CI pass does not establish that kernel and CDP live tests have passed. No connection to third-party registrations, anti-abuse evasion or profile rotation is added.

</details>
