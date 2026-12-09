"""Small browser lifecycle adapter for explicitly authorized test sessions.

The existing registration engine remains unchanged. A session presents the same
DrissionPage Chromium / page pair for native and AdsPower backends, but shutdown
ownership differs: native Chromium is quit directly while AdsPower is closed by
the verified official CLI, never by deleting an existing browser profile.
"""
from contextlib import contextmanager
from dataclasses import dataclass


@dataclass(frozen=True)
class BrowserSession:
    browser: object
    page: object
    backend: str


@contextmanager
def local_browser_session(options):
    """Own a new local Chromium process and its temporary profile."""
    from DrissionPage import Chromium

    browser = Chromium(options)
    try:
        page = browser.new_tab()
        try:
            yield BrowserSession(browser, page, "chromium")
        finally:
            page.close()
    finally:
        browser.quit(del_data=True)


@contextmanager
def managed_browser_session(profile_id, config):
    """Own one fresh tab in a selected, existing AdsPower browser environment.

    The parent profile is *not* a disposable Chromium user-data directory:
    temporary_managed_browser performs explicit process ownership checks,
    journals the opened profile and verifies its closure through the CLI.
    """
    from adspower_runtime_process import temporary_managed_browser

    with temporary_managed_browser(profile_id, config) as browser:
        page = browser.new_tab()
        try:
            yield BrowserSession(browser, page, "adspower")
        finally:
            page.close()
