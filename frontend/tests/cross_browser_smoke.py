"""Cross-engine UI checks with local synthetic data and no live backend."""

import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:4173"
OUTPUT = Path(__file__).resolve().parents[1] / 'webui-cross-browser'
OUTPUT.mkdir(exist_ok=True)
ACCOUNT = {
    "id": 1, "email": "long-fixture-" + "x" * 70 + "@example.test",
    "registration_status": "registered", "authorization_status": "unknown",
    "cpa_status": "unknown", "grok2api_local_status": "unknown",
    "grok2api_remote_status": "unknown", "email_provider": "", "source": "legacy_txt",
    "registration_run_id": 1, "created_at": "2026-01-01T00:00:00Z",
    "updated_at": "2026-01-01T00:00:00Z", "profile": {}, "attempts": [], "artifacts": [],
}
STATUS = {key: 0 for key in ("target", "success", "fail", "pending", "uncertain", "warnings")}
STATUS.update(running=False, cancelled=False)
FIXTURES = {
    "/api/auth/status": {"ok": True, "enabled": False, "authenticated": True},
    "/api/config": {"ok": True, "config": {}},
    "/api/status": STATUS,
    "/api/logs": {"instance": "fixture", "latest": 1, "entries": [{"seq": 1, "line": "fixture " + "x" * 180}]},
    "/api/accounts": {"items": [dict(ACCOUNT, id=i) for i in range(1, 51)], "total": 50, "database_id": "fixture"},
    "/api/stats": {"total": 50, "by_registration_status": {"registered": 50}, "by_authorization_status": {}, "database_id": "fixture"},
    "/api/reauth/status": {"running": False, "job": None},
    "/api/jobs/history": {"items": [], "total": 0, "database_id": "fixture"},
    "/api/reauth/history": {"items": [], "total": 0, "database_id": "fixture"},
    "/api/proxy-pool/status": {"nodes": [], "sources": {}, "mode": "direct"},
    "/api/mailboxes/outlook": {"path": "fixture.txt", "version": "fixture", "data": "", "count": 0, "invalid": 0, "duplicates": []},
}


def intercept(route):
    request = route.request
    path = urlparse(request.url).path
    if not request.url.startswith(BASE + "/"):
        route.abort()
    elif path.startswith("/api/"):
        if request.method != "GET":
            route.fulfill(status=405, json={"detail": "Read-only fixture"})
        else:
            route.fulfill(json=FIXTURES.get(path, {}))
    else:
        route.continue_()


def check_browser(browser_type):
    with browser_type.launch() as browser:
        for width in (1280, 390, 320):
            for scheme in ("light", "dark"):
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
                        if i != 0:
                            expect(page).to_have_url(lambda url: url.endswith("#" + ("overview", "settings", "proxy", "mailbox", "console", "accounts", "history")[i]))
                        expect(page.locator(".page-heading h1")).to_be_visible()
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (browser_type.name, width, scheme, language, i)
                        if i in (4, 5):
                            expect(page.locator(".search-box svg")).to_be_visible()
                            assert page.locator(".search-box input").get_attribute("aria-label")
                        if i == 5:
                            expect(page.locator(".account-table tbody tr")).to_have_count(50)
                        if width in (1280, 390):
                            page.screenshot(path=str(OUTPUT / f"{browser_type.name}-{scheme}-{width}-{language}-{i}.png"), animations="disabled")
                page.go_back()
                expect(nav.nth(5)).to_have_attribute("aria-current", "page")
                page.go_forward()
                expect(nav.nth(6)).to_have_attribute("aria-current", "page")
                page.reload()
                expect(nav.nth(6)).to_have_attribute("aria-current", "page")
                page.locator(".theme-picker").select_option("light" if scheme == "dark" else "dark")
                expect(page.locator("html")).to_have_attribute("data-theme", "light" if scheme == "dark" else "dark")
                context.close()
        print(browser_type.name + ": bilingual responsive and appearance checks passed", flush=True)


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
