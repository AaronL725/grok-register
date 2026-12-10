"""Cross-engine UI and responsive checks against realistic, mutable local fixtures."""
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:4173"
OUTPUT = Path(__file__).resolve().parents[1] / "webui-cross-browser"
OUTPUT.mkdir(exist_ok=True)


def config_fixture():
    fields = (Path(__file__).resolve().parents[1] / "src/app/configFields.ts").read_text()
    numbers = re.findall(r"number\('([^']+)',\s*'[^']*',\s*'[^']*',\s*(\d+),\s*[^,)]+", fields)
    config = {key: int(minimum) for key, minimum in numbers}
    config.update((key, False) for key in re.findall(r"toggle\('([^']+)'", fields))
    return config


def account_fixture(i):
    return {
        "id": i,
        "email": ("long-fixture-" + "x" * 70 if i == 1 else f"demo.{i}") + "@example.test",
        "registration_status": "registered" if i % 4 else "pending_recovery",
        "authorization_status": "authorized" if i % 3 else "unknown",
        "cpa_status": "unknown", "grok2api_local_status": "unknown",
        "grok2api_remote_status": "unknown",
        "email_provider": "outlook" if i % 2 else "cloudmail", "source": "legacy_txt",
        "registration_run_id": 1, "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z", "last_authenticated_at": None,
        "profile": {}, "attempts": [], "artifacts": [],
    }


ACCOUNTS = [account_fixture(i) for i in range(1, 51)]
CONFIG = config_fixture()
STATUS = {key: 0 for key in ("target", "success", "fail", "pending", "uncertain", "warnings")}
STATUS.update(running=False, cancelled=False)
RUN = {
    "id": 1, "status": "completed", "requested_count": 5, "processed_count": 5,
    "success_count": 4, "failed_count": 1, "uncertain_count": 0,
    "registered_unsaved_count": 0, "postprocess_warning_count": 0, "cancelled": 0,
    "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T01:00:00Z",
    "error_message": "", "success_rate": 80, "attempt_count": 5,
}
LOGS = [{"seq": i, "line": f"fixture event {i} " + ("detail " * 15 if i == 2 else "")} for i in range(1, 4)]
FIXTURES = {
    "/api/auth/status": {"ok": True, "enabled": False, "authenticated": True},
    "/api/status": STATUS,
    "/api/stats": {"total": 50, "by_registration_status": {"registered": 38},
                   "by_authorization_status": {"authorized": 33}, "database_id": "fixture"},
    "/api/reauth/status": {"running": False, "job": None},
    "/api/jobs/history": {"items": [RUN], "total": 1, "database_id": "fixture"},
    "/api/reauth/history": {"items": [], "total": 0, "database_id": "fixture"},
    "/api/jobs/history/1/attempts": {"items": [], "total": 0},
    "/api/proxy-pool/status": {"nodes": [{
        "id": "fixture-node", "name": "Fixture proxy", "protocol": "socks5",
        "backend": "native", "probe_status": "healthy", "health": "healthy",
        "exit_ip": "198.51.100.10", "inflight": 0, "failure_count": 0,
    }], "sources": {}, "mode": "proxy"},
    "/api/mailboxes/outlook": {"path": "fixture.txt", "version": "fixture", "data": "",
                               "count": 0, "invalid": 0, "duplicates": []},
}


def intercept(route):
    request = route.request
    parsed = urlparse(request.url)
    path = parsed.path
    if not request.url.startswith(BASE + "/"):
        route.abort()
    elif path == "/api/config":
        if request.method == "PUT":
            CONFIG.update(request.post_data_json)
        route.fulfill(json={"ok": True, "config": CONFIG})
    elif path == "/api/logs":
        query = parse_qs(parsed.query)
        after = int(query.get("after", ["0"])[0])
        route.fulfill(json={"ok": True, "instance": "fixture", "latest": len(LOGS),
                            "entries": [entry for entry in LOGS if entry["seq"] > after]})
    elif path == "/api/accounts":
        query = parse_qs(parsed.query)
        offset = int(query.get("offset", ["0"])[0])
        limit = int(query.get("limit", ["50"])[0])
        search = query.get("search", [""])[0]
        rows = [account for account in ACCOUNTS if search.lower() in account["email"].lower()]
        route.fulfill(json={"items": rows[offset:offset + limit], "total": len(rows), "database_id": "fixture"})
    elif path == "/api/accounts/1":
        route.fulfill(json={"account": ACCOUNTS[0]})
    elif path.startswith("/api/"):
        if request.method != "GET":
            route.fulfill(status=405, json={"detail": "Unmocked write operation"})
        else:
            route.fulfill(json=FIXTURES.get(path, {}))
    else:
        route.continue_()


def check_browser(browser_type):
    with browser_type.launch() as browser:
        for width in (1280, 390, 320):
            for scheme in ("light", "dark"):
                CONFIG.clear()
                CONFIG.update(config_fixture())
                context = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme)
                context.route("**/*", intercept)
                page = context.new_page()
                page.goto(BASE)
                nav = page.locator(".side-nav button")
                expect(nav).to_have_count(7)
                expect(page.locator(".brand-symbol")).to_be_visible()
                page.wait_for_function("document.querySelector('.brand-symbol').complete && document.querySelector('.brand-symbol').naturalWidth > 0")
                expect(page.locator(".theme-picker")).to_have_value("system")
                expect(page.locator("html")).to_have_attribute("data-theme", scheme)
                for language in (0, 1):
                    page.locator(".language-switch button").nth(language).click()
                    for i in range(7):
                        if width <= 700:
                            page.locator(".mobile-nav-toggle").click()
                        nav.nth(i).click()
                        if width <= 700:
                            expect(page.locator(".mobile-nav-toggle")).to_have_attribute("aria-expanded", "false")
                            assert page.locator(".sidebar").bounding_box()["height"] <= 80
                        expect(nav.nth(i)).to_have_attribute("aria-current", "page")
                        if i:
                            expect(page).to_have_url(BASE + "/#" + ("overview", "settings", "proxy", "mailbox", "console", "accounts", "history")[i])
                        expect(page.locator(".page-heading h1")).to_be_visible()
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (browser_type.name, width, scheme, language, i)
                        if i in (4, 5):
                            expect(page.locator(".search-box svg:visible")).to_be_visible()
                            assert page.locator(".search-box input:visible").get_attribute("aria-label")
                        if i == 1:
                            expect(page.locator(".config-save-bar .validation-summary")).to_have_count(0)
                        if i == 5:
                            expect(page.locator(".account-table tbody tr")).to_have_count(15 if width <= 700 else 50)
                            if width <= 700:
                                expect(page.locator(".account-mobile-card")).to_have_count(15)
                        if i == 6:
                            expect(page.locator(".history-table tbody tr")).to_have_count(1)
                        if i == 2:
                            expect(page.locator(".proxy-data-table tbody tr")).to_have_count(1)
                        if i == 4:
                            expect(page.locator(".terminal-line")).to_have_count(len(LOGS))
                        if width in (1280, 390, 320):
                            page.evaluate("document.fonts.ready")
                            page.screenshot(path=str(OUTPUT / f"{browser_type.name}-{scheme}-{width}-{language}-{i}.png"), animations="disabled")
                page.go_back()
                expect(nav.nth(5)).to_have_attribute("aria-current", "page")
                page.go_forward()
                expect(nav.nth(6)).to_have_attribute("aria-current", "page")
                page.reload()
                expect(nav.nth(6)).to_have_attribute("aria-current", "page")
                page.locator(".theme-picker").select_option("light" if scheme == "dark" else "dark")
                expect(page.locator("html")).to_have_attribute("data-theme", "light" if scheme == "dark" else "dark")
                if scheme == "light" and width in (1280, 390):
                    def open_page(index):
                        if width <= 700:
                            page.locator(".mobile-nav-toggle").click()
                        nav.nth(index).click()

                    open_page(5)
                    page.locator(".advanced-filter-toggle").click()
                    expect(page.locator("#account-advanced-filters")).to_be_visible()
                    page.screenshot(path=str(OUTPUT / f"{browser_type.name}-state-filters-{width}.png"), animations="disabled")
                    page.locator(".account-mobile-card button" if width <= 700 else ".account-table tbody button").first.click()
                    expect(page.locator("dialog[open]")).to_be_visible()
                    page.screenshot(path=str(OUTPUT / f"{browser_type.name}-state-account-detail-{width}.png"), animations="disabled")
                    page.keyboard.press("Escape")
                    expect(page.locator("dialog[open]")).to_have_count(0)
                    open_page(6)
                    page.locator(".history-table tbody button").first.click()
                    expect(page.locator(".history-detail")).to_be_visible()
                    page.screenshot(path=str(OUTPUT / f"{browser_type.name}-state-history-detail-{width}.png"), animations="disabled")

                    if width == 1280:
                        open_page(1)
                        field = page.locator(".config-section input[type=number]").first
                        expect(field).to_be_visible()
                        field.fill("999999")
                        expect(page.locator(".config-control-wrap .validation-error").first).to_be_visible()
                        page.screenshot(path=str(OUTPUT / f"{browser_type.name}-state-config-invalid-{width}.png"), animations="disabled")
                        field.fill("2")
                        page.locator(".config-save-bar .button-primary").click()
                        expect(field).to_have_value("2")
                        assert CONFIG["register_count"] == 2
                context.close()
        print(browser_type.name + ": 7 pages, editable config, responsive appearance and fixture data passed", flush=True)


if __name__ == "__main__":
    for _ in range(100):
        try:
            with urlopen(BASE, timeout=1):
                break
        except OSError:
            time.sleep(.1)
    else:
        raise RuntimeError("Local Vite preview did not start")
    with sync_playwright() as playwright:
        check_browser(playwright.firefox)
        check_browser(playwright.webkit)
