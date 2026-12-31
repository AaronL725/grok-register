# Troubleshooting

[Project home](../README.en.md) · [简体中文](troubleshooting.md)

## The console does not open

1. Confirm the process is running. In Docker, inspect `docker compose ps` and `docker compose logs --tail=50 app`.
2. Open the [local health endpoint](http://127.0.0.1:8092/health). A response of `{"ok":true}` only confirms the API is responding.
3. If the home page returns 503 with build instructions, [rebuild the frontend](../frontend/README.md). For an authentication configuration error, check [login settings](webui-auth.en.md).
4. Once the UI opens, run a [static check](health-check.en.md). Include your OS, version, interface and redacted error when reporting issues. Keep databases, configuration, cookies and full logs private.

## HTTP 409 after switching databases

Reload the account list and confirm the database and selection before proceeding. Never replay an old deletion request automatically. For an editor conflict, save your draft separately and reload the current mailbox file. See [Storage](storage.md).

## Why does the CLI still open a browser?

The CLI only skips the Tk GUI. Registration-page interactions, verification-code submission, and SSO cookie retrieval still depend on a real Chromium / Chrome browser.

## What should I do if the GUI does not start?

Make sure your Python environment includes Tkinter. Linux distributions may require installing `python3-tk` separately. You can also use the CLI or WebUI instead.

## Why are advanced-protocol nodes shown as unavailable?

VLESS / VMess / Trojan / Hysteria2 / TUIC / Shadowsocks require a local sing-box installation. By default, the project searches the system `PATH`; you can also set `proxy_singbox_path` in the WebUI / `config.json`. HTTP/HTTPS/SOCKS are unaffected.

## Why are some V2Ray subscription nodes skipped?

The WebUI shows subscription protocol counts and parsing errors. Unmappable transports or invalid URIs cause only the affected node to be skipped; other valid nodes in the same subscription are unaffected. See [`docs/proxy-pool.en.md`](proxy-pool.en.md) for the complete mapping scope.

## Why can the GUI / WebUI open when the configuration file is incomplete?

Configuration saving and runtime validation are separate. The interface can open and let you edit configuration first; the required fields for currently enabled services are checked only when registration starts.

## What if grok2api or CPA fails after registration succeeds?

The account itself still counts as successfully registered. These errors are counted only as post-processing warnings.

## Will an NSFW enablement failure discard the account?

No. NSFW is optional; the account is still saved if that step fails.

## Why does the proxy pool display usernames and passwords?

The current WebUI is designed for personal/local deployment and displays complete proxy nodes and authentication information. Do not expose the WebUI to untrusted networks.

## Where can I find more detailed proxy-pool parameters?

See [`docs/proxy-pool.en.md`](proxy-pool.en.md).

## Why does an account go into pending?

A normal `accounts_*.txt.pending.jsonl` file records registered accounts whose main result could not be saved. Use `retry-pending` to recover them without re-registering. If the pending write also fails, an error is logged and downstream publishing stops; this command cannot recover a result that was never queued.

If the file is `<sso_risk_rejected_file>.pending.jsonl`, the account was explicitly identified by risk screening but could not be written to the main quarantine file. This is a separate risk pending queue and cannot be recovered with the normal `retry-pending`.
