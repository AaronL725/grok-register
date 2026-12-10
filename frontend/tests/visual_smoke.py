"""Capture real built WebUI screenshots and verify appearance without real jobs."""

import base64
import os
from pathlib import Path
import time

from webui_smoke import wait

OUTPUT = Path(os.environ.get("WEBUI_SCREENSHOTS", "/tmp/webui-screenshots"))


def capture(tab, name, preview=False):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    tab.run_js("document.activeElement?.blur(); window.scrollTo(0, 0)")
    time.sleep(0.15)
    data = tab.run_cdp("Page.captureScreenshot", format="jpeg", quality=86)["data"]
    (OUTPUT / (name + ".jpg")).write_bytes(base64.b64decode(data))
    size = tab.run_cdp("Page.getLayoutMetrics")["cssContentSize"]
    if size["height"] > tab.run_js("return innerHeight"):
        full = tab.run_cdp("Page.captureScreenshot", format="jpeg", quality=86, captureBeyondViewport=True,
                           clip={"x": 0, "y": 0, "width": size["width"], "height": size["height"], "scale": 1})["data"]
        (OUTPUT / (name + "-full.jpg")).write_bytes(base64.b64decode(full))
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
            {"name": "prefers-reduced-motion", "value": "no-preference"},
        ])
        wait(tab, f"return getComputedStyle(document.documentElement).colorScheme === '{scheme}'",
             "Appearance did not switch")
        for width, height in ((1280, 900), (390, 844)):
            tab.run_cdp("Emulation.setDeviceMetricsOverride", width=width, height=height,
                        deviceScaleFactor=1, mobile=False)
            wait(tab, f"return innerWidth === {width}", "Viewport did not switch")
            for index, page in enumerate(pages):
                if width <= 700:
                    tab.run_js("document.querySelector('.mobile-nav-toggle').click()")
                    wait(tab, "return document.querySelector('.mobile-nav-toggle').getAttribute('aria-expanded') === 'true'", "Navigation did not open")
                point = tab.run_js(f"""
                    const r = document.querySelectorAll('.side-nav button')[{index}].getBoundingClientRect();
                    return {{x: r.x + r.width / 2, y: r.y + r.height / 2}};
                """)
                tab.run_cdp("Input.dispatchMouseEvent", type="mousePressed", button="left", clickCount=1, **point)
                tab.run_cdp("Input.dispatchMouseEvent", type="mouseReleased", button="left", clickCount=1, **point)
                wait(tab, f"return document.querySelectorAll('.side-nav button')[{index}].getAttribute('aria-current') === 'page'",
                     f"Navigation failed: {page}")
                assert tab.run_js("return document.documentElement.scrollWidth <= innerWidth + 1"), (scheme, width, page)
                wait(tab, """
                    const brand = document.querySelector('.brand-symbol');
                    const r = brand.getBoundingClientRect();
                    return brand instanceof HTMLImageElement && brand.complete && brand.naturalWidth > 0 &&
                        Math.abs(r.width - r.height) < 1 && brand.children.length === 0;
                """, "Brand symbol malformed")
                if width <= 700:
                    assert tab.run_js("return document.querySelector('.sidebar').getBoundingClientRect().height <= 80"), "Mobile header too tall"
                if page in ("accounts", "history"):
                    assert tab.run_js("return Array.from(document.querySelectorAll('.data-table thead th')).every(el => getComputedStyle(el).position === 'sticky')"), "Scrollable table headers missing"
                if page in ("accounts", "console"):
                    assert tab.run_js("""
                        const field = document.querySelector('.page-content > div:not([hidden]) .search-box');
                        const input = field.querySelector('input');
                        const icon = field.querySelector('svg').getBoundingClientRect();
                        const rect = input.getBoundingClientRect();
                        return !!input.getAttribute('aria-label') && icon.width > 0 && icon.right <= rect.left;
                    """), "Search icon/name missing or overlapping"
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
        tab.run_cdp("Emulation.setEmulatedMedia", features=[
            {"name": "prefers-color-scheme", "value": scheme},
            {"name": "prefers-reduced-motion", "value": "reduce"},
        ])
        wait(tab, "return matchMedia('(prefers-reduced-motion: reduce)').matches && getComputedStyle(document.querySelector('.global-actions .button')).transitionDuration.split(',').every(v => parseFloat(v) === 0)", "Reduced motion not applied")
        tab.run_js("document.querySelector('.mobile-nav-toggle').focus()")
        tab.run_cdp("Input.dispatchKeyEvent", type="keyDown", key="Tab", code="Tab", windowsVirtualKeyCode=9)
        tab.run_cdp("Input.dispatchKeyEvent", type="keyUp", key="Tab", code="Tab", windowsVirtualKeyCode=9)
        wait(tab, "return document.activeElement?.matches(':focus-visible') && getComputedStyle(document.activeElement).outlineStyle !== 'none'", "Keyboard focus not visible")
    tab.run_js("document.activeElement?.blur()")
    tab.run_cdp("Emulation.setEmulatedMedia", features=[])
    print("Visual snapshots and adaptive appearance checks passed (28 page captures)", flush=True)
