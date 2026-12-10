"""Check the built dashboard's sponsor in Chromium without external navigation."""

import time

from DrissionPage import Chromium, ChromiumOptions
from webui_smoke import check_webui
from auth_smoke import check_auth_ui
from visual_smoke import check_visuals


options = ChromiumOptions()
options.auto_port()
options.set_browser_path("/usr/bin/chromium")
options.headless(True)
options.set_argument("--no-sandbox")
options.set_argument("--disable-dev-shm-usage")

browser = Chromium(options)
try:
    tab = browser.latest_tab
    tab.get("http://127.0.0.1:8092/")
    for width in (1440, 1024, 768, 390, 320):
        tab.run_cdp("Emulation.setDeviceMetricsOverride", width=width, height=900,
                    deviceScaleFactor=1, mobile=False)
        deadline = time.monotonic() + 10
        while True:
            result = tab.run_js("""
                const link = document.querySelector('.sponsor-banner');
                const image = link?.querySelector('img');
                if (!image?.complete || !image.naturalWidth) return null;
                const rect = link.getBoundingClientRect();
                const section = link.closest('.sponsor-section');
                const available = section.clientWidth - parseFloat(getComputedStyle(section).paddingLeft) - parseFloat(getComputedStyle(section).paddingRight);
                return {
                    viewport: window.innerWidth,
                    href: link.href, target: link.target,
                    width: rect.width, height: rect.height,
                    naturalWidth: image.naturalWidth, naturalHeight: image.naturalHeight,
                    availableWidth: available,
                    left: rect.left, right: rect.right,
                    positioned: section.previousElementSibling.matches('.activity-surface')
                };
            """)
            if result and result["viewport"] == width:
                break
            if time.monotonic() >= deadline:
                raise AssertionError(f"Sponsor image did not load at viewport {width}: {result}")
            time.sleep(0.1)
        assert result["href"] == "https://www.adspower.net/share/ZD0o6F", result
        assert result["target"] == "_blank" and result["positioned"], result
        assert (result["naturalWidth"], result["naturalHeight"]) == (2048, 240), result
        assert result["width"] > 0 and abs(result["width"] - min(result["availableWidth"], 720)) < 1, result
        assert abs(result["height"] - result["width"] * 240 / 2048) < 1, result
        assert result["left"] >= 0 and result["right"] <= width + 1, result
        print(f"Sponsor layout passed at {width}px", flush=True)
    check_webui(tab)
    check_visuals(tab)
    check_auth_ui(tab)
finally:
    browser.quit()
