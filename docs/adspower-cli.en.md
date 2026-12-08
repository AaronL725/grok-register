# AdsPower CLI standalone diagnostics preview

This preview only checks local prerequisites. It does not launch the CLI, call vendor APIs, operate browser profiles, or change existing Chromium, registration, reauthentication or CPA workflows. It is disabled by default and adds no dependencies to the default Docker image.

Save settings in the AdsPower CLI section of the WebUI and manually refresh the diagnostics. The server checks whether the official executable is on PATH and whether the `ADS_API_KEY` environment variable is nonempty. Neither the secret nor the executable path is returned. Never store the secret in JSON or commit it to GitHub. Presence of both prerequisites does not establish a runtime connection.

- `adspower_enabled`: false by default; enables diagnostics only.
- `adspower_profile_limit`: defaults to 1; positive integer metadata for a planned management scope. Does not create, delete, allocate or launch profiles.
- `adspower_account_quota`: defaults to null (unverified). Enter the actual positive integer only after manual confirmation; the planned limit must not exceed it. This is not a concurrency setting or a used-profile count.

The administrator maintains the official runtime independently; see the [official documentation](https://github.com/AdsPower/adspower-browser/blob/main/packages/adspower-browser/README.MD). Do not expose the runtime management interface to the internet.

## Outstanding acceptance criteria

Real account permissions, Linux AMD64 runtime and versions, isolated container connectivity, authorized webpage operations, actual profile directory and vendor rate limits have not been verified. This preview is not a complete integration and does not claim a connected runtime or browser-operation support. Normal CI requires no secret.

## CI acceptance scope

The separate AdsPower diagnostics contract workflow includes offline diagnostics and an isolated Linux AMD64 / Node.js 22 npm package installation check. The latter resolves the official npm latest tag, installs that exact version with lifecycle scripts disabled, and verifies package metadata and the CLI entry file. It does not execute the CLI, start a service, read real credentials, or copy the package into the project image. The regular Tests workflow covers API, configuration, React contracts, and the disabled-by-default Docker path. Passing these checks verifies only package installation and offline diagnostic contracts, not browser kernels, runtime initialization, isolated container compatibility or actual connectivity. Enabling diagnostics does not automatically install or update vendor software.
