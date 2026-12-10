"""Capture real built WebUI screenshots and verify appearance without real jobs."""

import base64
import os
from pathlib import Path
import time

from webui_smoke import wait

OUTPUT = Path(os.environ.get("WEBUI_SCREENSHOTS", "/tmp/webui-screenshots"))


def capture(tab, name, preview=False):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    tab.run_js("window.scrollTo(0, 0)")
    time.sleep(0.15)
    data = tab.run_cdp("Page.captureScreenshot", format="jpeg", quality=86)["data"]
    (OUTPUT / (name + ".jpg")).write_bytes(base64.b64decode(data))
    if preview:
        # Small previews are available in CI logs for independent visual review.
        width = tab.run_js("return innerWidth")
        height = tab.run_js("return innerHeight")
        thumb = tab.run_cdp("Page.captureScreenshot", format="jpeg", quality=48,
                            clip={"x": 0, "y": 0, "width": width, "height": height,
                                  "scale": min(1, 850 / width)})["data"]
        for offset in range(0, len(thumb), 2500):
            print("VISUAL_PREVIEW " + name + " " + thumb[offset:offset + 2500], flush=True)


def check_visuals(tab):
    pages = ("overview", "settings", "proxy", "mailbox", "console", "accounts", "history")
    for scheme in ("light", "dark"):
        tab.run_cdp("Emulation.setEmulatedMedia", features=[
            {"name": "prefers-color-scheme", "value": scheme},
            {"name": "prefers-reduced-motion", "value": "reduce"},
        ])
        wait(tab, f"return getComputedStyle(document.documentElement).colorScheme === '{scheme}'",
             "Appearance did not switch")
        for width, height in ((1280, 900), (390, 844)):
            tab.run_cdp("Emulation.setDeviceMetricsOverride", width=width, height=height,
                        deviceScaleFactor=1, mobile=False)
            wait(tab, f"return innerWidth === {width}", "Viewport did not switch")
            for index, page in enumerate(pages):
                tab.run_js(f"document.querySelectorAll('.side-nav button')[{index}].click()")
                wait(tab, f"return document.querySelectorAll('.side-nav button')[{index}].getAttribute('aria-current') === 'page'",
                     f"Navigation failed: {page}")
                assert tab.run_js("return document.documentElement.scrollWidth <= innerWidth + 1"), (scheme, width, page)
                if page == "accounts":
                    wait(tab, "return !!document.querySelector('.account-table tbody tr')", "Account fixture missing")
                if page == "history":
                    wait(tab, "return !!document.querySelector('.history-table tbody tr')", "History fixture missing")
                if page == "console":
                    wait(tab, "return !!document.querySelector('.terminal')", "Console not rendered")
                if page == "overview":
                    wait(tab, "return !!document.querySelector('.sponsor-banner img')?.naturalWidth", "Sponsor image not loaded")
                name = f"{scheme}-{width}-{page}"
                capture(tab, name, preview=name in (
                    "light-1280-overview", "light-1280-settings", "light-1280-accounts",
                    "dark-1280-overview", "light-390-overview", "dark-390-history",
                ))
        assert tab.run_js("""
            const btn = document.querySelector('.global-actions .button');
            btn.focus();
            return getComputedStyle(btn).transitionDuration.split(',').every(v => parseFloat(v) === 0)
                && getComputedStyle(btn).outlineStyle !== 'none';
        """), "Reduced motion or keyboard focus not applied"
    tab.run_cdp("Emulation.setEmulatedMedia", features=[])
    print("Visual snapshots and adaptive appearance checks passed (28 page captures)", flush=True)
