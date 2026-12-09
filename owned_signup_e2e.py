"""Run one simulated registration exclusively against the local signup sandbox.

Reuses the shared BrowserSession contract for native Chromium or one manually
selected, existing AdsPower profile. No third-party website is visited and no
real email is sent.
"""
from urllib.parse import parse_qs, urlsplit

from owned_browser_session import local_browser_session, managed_browser_session
from owned_signup_sandbox import signup_sandbox


class SandboxFlowError(RuntimeError):
    pass


def _required_element(page, selector):
    element = page.ele(selector, timeout=10)
    if element is None:
        raise SandboxFlowError("sandbox_page_contract_failed")
    return element


def run_owned_signup(backend, *, profile_id="", config=None, options=None):
    """Execute a single ephemeral signup; return a non-sensitive result only."""
    if backend not in ("chromium", "adspower"):
        raise ValueError("invalid_browser_backend")
    if backend == "chromium":
        if profile_id:
            raise ValueError("profile_id_only_for_adspower")
        if options is None:
            from DrissionPage import ChromiumOptions
            options = ChromiumOptions().auto_port().headless()
        browser_context = local_browser_session(options)
    else:
        if not profile_id or config is None:
            raise ValueError("selected_existing_profile_required")
        browser_context = managed_browser_session(profile_id, config)

    # Both browser modes receive the same, runtime-generated loopback-only URL.
    with signup_sandbox() as sandbox:
        with browser_context as session:
            page = session.page
            page.get(sandbox.signup_url)
            _required_element(page, "css:input[name=email]").input("probe@example.test")
            _required_element(page, "css:#submit-registration").click()

            code_field = _required_element(page, "css:input[name=code]")
            parsed = urlsplit(page.url)
            if parsed.hostname != "127.0.0.1" or parsed.path != "/verify":
                raise SandboxFlowError("sandbox_unexpected_navigation")
            identifiers = parse_qs(parsed.query).get("id", [])
            if len(identifiers) != 1:
                raise SandboxFlowError("sandbox_missing_request_id")
            identifier = identifiers[0]
            try:
                code = sandbox.state.verification_code(identifier)
            except KeyError as exc:
                raise SandboxFlowError("sandbox_unknown_request") from exc
            code_field.input(code)
            _required_element(page, "css:#confirm-registration").click()
            _required_element(page, "css:#signup-complete")
            if not sandbox.state.completed(identifier):
                raise SandboxFlowError("sandbox_completion_unverified")

    return {"ok": True, "backend": backend, "target": "loopback_signup_sandbox",
            "simulated": True}
