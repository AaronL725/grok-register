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
                const links = [...document.querySelectorAll('.sponsor-banner')];
                if (links.length !== 2 || links.some(a => !a.querySelector('img')?.naturalWidth)) return null;
                const section = links[0].closest('.sponsor-section');
                return {
                    viewport: window.innerWidth,
                    positioned: section.previousElementSibling.matches('.metric-grid'),
                    banners: links.map(link => {
                        const image = link.querySelector('img');
                        const { left, right, top, width, height } = image.getBoundingClientRect();
                        return {
                            href: link.href, target: link.target, left, right, top, width, height,
                            naturalWidth: image.naturalWidth, naturalHeight: image.naturalHeight,
                            hitHeight: link.getBoundingClientRect().height
                        };
                    })
                };
            """)
            if result and result["viewport"] == width:
                break
            if time.monotonic() >= deadline:
                raise AssertionError(f"Sponsor image did not load at viewport {width}: {result}")
            time.sleep(0.1)
        ads, vmcard = result["banners"]
        assert result["positioned"], result
        assert ads["href"] == "https://www.adspower.net/share/ZD0o6F", result
        assert vmcard["href"] == "https://vmcardio.com/zh/register?code=OPLFY8E5WC", result
        assert ads["right"] < vmcard["left"] and abs(ads["top"] - vmcard["top"]) < 1, result
        assert abs(ads["width"] - vmcard["width"]) < 1, result
        for banner in result["banners"]:
            assert banner["target"] == "_blank" and banner["hitHeight"] >= 44, result
            assert (banner["naturalWidth"], banner["naturalHeight"]) == (2048, 240), result
            assert 0 < banner["width"] <= 521, result
            assert abs(banner["height"] - banner["width"] * 240 / 2048) < 1, result
            assert banner["left"] >= 0 and banner["right"] <= width + 1, result
        print(f"Sponsor layout passed at {width}px", flush=True)
    check_webui(tab)
    check_visuals(tab)
    check_auth_ui(tab)
finally:
    browser.quit()
