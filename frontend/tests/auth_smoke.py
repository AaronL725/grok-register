"""Exercise the built authentication UI with synthetic responses, no live accounts."""

import time

from DrissionPage.errors import ContextLostError

from webui_smoke import wait
from visual_smoke import capture


def wait_after_navigation(tab, script, description):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            if tab.run_js(script):
                return
        except ContextLostError:
            # Refresh replaces the JavaScript execution context.
            pass
        time.sleep(0.05)
    raise AssertionError(description)


def check_auth_ui(tab):
    script = """
        const original = window.fetch.bind(window);
        const mode = sessionStorage.getItem('auth-fixture-mode');
        const state = window.authFixture = {checks: 0, signedIn: false, loginCount: 0,
            expired: false, holdStatus: false, releaseStatus: null};
        const respond = (value, status = 200, extra = {}) => Promise.resolve(new Response(
            JSON.stringify(value), {status, headers: {'Content-Type': 'application/json', ...extra}}));
        const required = () => respond({detail: 'Session required'}, 401, {'WWW-Authenticate': 'Session'});
        window.fetch = (input, init) => {
            const url = new URL(input, location.href);
            if (url.pathname === '/api/auth/status') {
                if (++state.checks === 1) return Promise.reject(new Error('fixture offline'));
                return respond({ok: true, enabled: mode === 'auth', authenticated: mode !== 'auth'});
            }
            if (url.pathname === '/api/auth/login') {
                const credentials = JSON.parse(init.body);
                if (credentials.password !== 'fixture-password') return respond({detail: 'Wrong password'}, 401);
                state.signedIn = true;
                state.expired = false;
                state.loginCount++;
                return respond({ok: true, enabled: true, authenticated: true, username: 'fixture'});
            }
            if (url.pathname === '/api/auth/logout') {
                state.signedIn = false;
                return respond({ok: true, enabled: true, authenticated: false});
            }
            if (mode === 'auth' && url.pathname.startsWith('/api/')) {
                if (!state.signedIn || state.expired) return required();
                if (url.pathname === '/api/status' && state.holdStatus) {
                    state.holdStatus = false;
                    return new Promise(resolve => { state.releaseStatus = () => required().then(resolve); });
                }
                if (url.pathname === '/api/logs') {
                    return respond({ok: true, instance: 'fixture-stream', latest: 1,
                        entries: Number(url.searchParams.get('after')) < 1 ?
                            [{seq: 1, line: 'fixture-session-' + state.loginCount}] : []});
                }
            }
            return original(input, init);
        };
    """
    tab.run_js("localStorage.setItem('grok_register_lang', 'en'); sessionStorage.setItem('auth-fixture-mode', 'local')")
    identifier = tab.run_cdp("Page.addScriptToEvaluateOnNewDocument", source=script)["identifier"]
    try:
        tab.refresh()
        wait_after_navigation(tab, "return !!document.querySelector('.login-loading .login-error')",
             "Initial connection failure did not display retry state")
        wait(tab, "return !!document.querySelector('.app-shell')",
             "Unauthenticated local mode failed to recover automatically")
        assert tab.run_js("return !document.querySelector('.logout-button')")
        tab.run_js("sessionStorage.setItem('auth-fixture-mode', 'auth')")
        tab.refresh()
        wait_after_navigation(tab, "return !!document.querySelector('.login-form')", "Login form did not appear")
        for width in (1440, 768, 390, 320):
            tab.run_cdp("Emulation.setDeviceMetricsOverride", width=width, height=900,
                        deviceScaleFactor=1, mobile=False)
            wait(tab, f"return innerWidth === {width}", "Viewport did not change")
            assert tab.run_js("return document.documentElement.scrollWidth <= innerWidth + 1"), width
            wait(tab, "const logo = document.querySelector('.brand-symbol'); return logo.complete && logo.naturalWidth > 0", "Login logo missing")
            if width in (1440, 390):
                capture(tab, f"login-{width}", preview=width == 390)

        def login(password):
            tab.run_js("""
                const inputs = document.querySelectorAll('.login-form input');
                const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                setter.call(inputs[0], 'fixture');
                inputs[0].dispatchEvent(new Event('input', {bubbles: true}));
                setter.call(inputs[1], arguments[0]);
                inputs[1].dispatchEvent(new Event('input', {bubbles: true}));
            """, password)
            wait(tab, "return !!document.querySelector('.login-submit:not(:disabled)')", "Login form did not accept input")
            tab.run_js("document.querySelector('.login-submit').click()")

        login("wrong")
        wait(tab, "return document.querySelector('.login-error')?.textContent.includes('Wrong password')",
             "Incorrect credentials did not display a login error")
        login("fixture-password")
        wait(tab, "return !!document.querySelector('.logout-button')", "Login did not open the workspace")
        assert tab.run_js("return document.documentElement.scrollWidth <= innerWidth + 1")

        def show_console(number):
            tab.run_js("document.querySelectorAll('.side-nav button')[4].click()")
            try:
                wait(tab, f"return document.querySelector('.terminal')?.textContent.includes('fixture-session-{number}')",
                     "Current session log was not loaded")
            except AssertionError:
                print("AUTH_TRACE", tab.run_js("""
                    return JSON.stringify({hash: location.hash, page: document.querySelector('.page-heading h1')?.textContent,
                        terminal: document.querySelector('.terminal')?.textContent?.slice(0, 500),
                        state: window.authFixture, notice: document.querySelector('.notice-bar')?.textContent});
                """), flush=True)
                raise

        show_console(1)
        tab.run_js("document.querySelectorAll('.side-nav button')[1].click()")
        wait(tab, "return !!document.querySelector('.config-section input[type=number]')", "Settings controls did not render")
        tab.run_js("""
            const input = document.querySelector('.config-section input[type=number]');
            const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
            set.call(input, '37');
            input.dispatchEvent(new Event('input', {bubbles: true}));
        """)
        wait(tab, "return document.querySelector('.config-save-bar .dirty-count')?.textContent?.trim()", "Settings draft was not marked as unsaved")
        show_console(1)
        tab.run_js("window.authFixture.holdStatus = true")
        wait(tab, "return !!window.authFixture.releaseStatus", "Did not capture pending status request")
        tab.run_js("window.authFixture.expired = true")
        wait(tab, "return !!document.querySelector('.login-form')", "Expired session did not return to login")
        login("fixture-password")
        wait(tab, "return !!document.querySelector('.logout-button')", "Second login failed")
        tab.run_js("window.authFixture.releaseStatus()")
        show_console(2)
        assert tab.run_js("return !document.querySelector('.terminal').textContent.includes('fixture-session-1')")
        tab.run_js("document.querySelectorAll('.side-nav button')[1].click()")
        wait(tab, "return document.querySelector('.config-section input[type=number]')?.value === '37'",
             "Unsaved settings draft was lost after session expiry")
        show_console(2)
        tab.run_js("window.confirm = () => true; document.querySelector('.logout-button').click()")
        wait(tab, "return !!document.querySelector('.login-form') && !document.querySelector('.app-shell')",
             "Logout did not unmount workspace")
        login("fixture-password")
        wait(tab, "return !!document.querySelector('.logout-button')", "Login after logout failed")
        show_console(3)
        assert tab.run_js("return !document.querySelector('.terminal').textContent.includes('fixture-session-2')")
        print("WebUI authentication lifecycle and responsive layout passed", flush=True)
    finally:
        tab.run_cdp("Page.removeScriptToEvaluateOnNewDocument", identifier=identifier)
