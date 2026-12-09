"""Run one simulated registration exclusively against the local signup sandbox.

Reuses the shared BrowserSession contract for native Chromium or one manually
selected, existing AdsPower profile. No third-party website is visited and no
real email is sent.
"""
from urllib.parse import parse_qs, urlsplit

from DrissionPage.errors import BaseError, ElementNotFoundError

from owned_browser_session import local_browser_session, managed_browser_session
from owned_signup_sandbox import signup_sandbox


class SandboxFlowError(RuntimeError):
    def __init__(self, status, stage=""):
        self.status = status
        self.stage = stage
        super().__init__(status)


def _required_element(page, selector):
    try:
        element = page.ele(selector, timeout=10)
    except ElementNotFoundError as exc:
        raise SandboxFlowError("sandbox_page_contract_failed") from exc
    if not element:
        raise SandboxFlowError("sandbox_page_contract_failed")
    return element


def _submit(element, backend):
    # SunBrowser 157 does not acknowledge DrissionPage's raw CDP mouse events.
    # This owned fixture verifies form state and HTTP flow, not pointer input.
    element.click(by_js=backend == "adspower")


def _require_post(sandbox, path):
    if not sandbox.state.wait_for_post(path):
        raise SandboxFlowError("sandbox_submit_unconfirmed")


def _native_sandbox_options():
    """Apply deployment settings without loading project proxy or extension."""
    from DrissionPage import ChromiumOptions
    from browser_runtime import _configure_browser_environment

    options = ChromiumOptions(read_file=False).auto_port().headless()
    return _configure_browser_environment(options)


def run_owned_signup(backend, *, profile_id="", config=None, options=None):
    """Execute a single ephemeral signup; return a non-sensitive result only."""
    if backend not in ("chromium", "adspower"):
        raise ValueError("invalid_browser_backend")
    if backend == "chromium":
        if profile_id:
            raise ValueError("profile_id_only_for_adspower")
        if options is None:
            options = _native_sandbox_options()
        browser_context = local_browser_session(options)
    else:
        if not profile_id or config is None:
            raise ValueError("selected_existing_profile_required")
        browser_context = managed_browser_session(profile_id, config)

    # Both browser modes receive the same, runtime-generated loopback-only URL.
    stage = "sandbox_start"
    sandbox = None
    try:
        with signup_sandbox() as sandbox:
            stage = "browser_open"
            with browser_context as session:
                page = session.page
                stage = "signup_navigation"
                if page.get(sandbox.signup_url) is False:
                    raise SandboxFlowError("sandbox_navigation_failed")
                stage = "signup_form"
                _required_element(page, "css:input[name=email]").input("probe@example.test")
                stage = "signup_submit"
                _submit(_required_element(page, "css:#submit-registration"), backend)
                _require_post(sandbox, "/signup")

                stage = "verification_form"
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
                stage = "verification_submit"
                code_field.input(code)
                _submit(_required_element(page, "css:#confirm-registration"), backend)
                _require_post(sandbox, "/verify")
                stage = "completion_check"
                _required_element(page, "css:#signup-complete")
                if not sandbox.state.completed(identifier):
                    raise SandboxFlowError("sandbox_completion_unverified")
                stage = "browser_close"
            stage = "sandbox_close"
    except SandboxFlowError as exc:
        exc.stage = exc.stage or stage
        if sandbox is not None:
            exc.post_counts = sandbox.state.post_counts()
        raise
    except TimeoutError as exc:
        failure = SandboxFlowError("sandbox_timeout", stage)
        failure.post_counts = sandbox.state.post_counts() if sandbox is not None else None
        raise failure from exc
    except BaseError as exc:
        raise SandboxFlowError("sandbox_browser_failed", stage) from exc

    return {"ok": True, "backend": backend, "target": "loopback_signup_sandbox",
            "simulated": True}
