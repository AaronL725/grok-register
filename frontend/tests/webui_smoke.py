"""Offline browser checks using synthetic data and the built local UI."""

import time


def wait(tab, script, description):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if tab.run_js(script):
            return
        time.sleep(0.1)
    raise AssertionError(description)


def check_webui(tab):
    # Only mock local read APIs. Never contact a provider or start a job.
    tab.run_js("""
        const original = window.fetch.bind(window);
        const state = window.uiFixture = {instance: 'first', log: 'old log', offline: false,
            database: 'first-db', runStatus: 'running', mailboxError: true, accountError: false};
        const account = {id: 1, email: 'example@example.test', email_provider: '',
            registration_status: 'registered', authorization_status: 'unknown', cpa_status: 'unknown',
            grok2api_local_status: 'unknown', grok2api_remote_status: 'unknown', source: 'legacy_txt',
            registration_run_id: 1, created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z',
            last_authenticated_at: null, profile: {}, attempts: [], artifacts: []};
        const respond = (value, status = 200) => Promise.resolve(new Response(JSON.stringify(value),
            {status, headers: {'Content-Type': 'application/json'}}));
        window.fetch = (input, init) => {
            const url = new URL(input, location.href);
            if (init?.method && init.method !== 'GET') return original(input, init);
            switch (url.pathname) {
                case '/api/status':
                    if (state.offline) return Promise.reject(new Error('fixture disconnected'));
                    return original(input, init);
                case '/api/logs':
                    if (state.offline) return Promise.reject(new Error('fixture disconnected'));
                    return respond({ok: true, instance: state.instance, latest: 1,
                        entries: url.searchParams.get('instance') !== state.instance ||
                            Number(url.searchParams.get('after')) < 1 ? [{seq: 1, line: state.log}] : []});
                case '/api/accounts':
                    if (state.accountError) return respond({detail: 'fixture list unavailable'}, 503);
                    return respond({items: [account], total: 1, database_id: state.database});
                case '/api/stats':
                    return respond({total: 1, by_registration_status: {registered: 1},
                        by_authorization_status: {unknown: 1}, database_id: state.database});
                case '/api/accounts/1':
                    return respond({account});
                case '/api/reauth/status':
                    return respond({running: false, job: null});
                case '/api/jobs/history':
                    return respond({database_id: state.database, total: 1, items: [{
                        id: 1, status: state.runStatus, requested_count: 1, processed_count: 0,
                        success_count: 0, failed_count: 0, uncertain_count: 0, registered_unsaved_count: 0,
                        postprocess_warning_count: 0, cancelled: 0, started_at: account.created_at,
                        finished_at: null, error_message: '', success_rate: 0, attempt_count: 0}]});
                case '/api/jobs/history/1/attempts':
                    return respond({items: [], total: 0});
                case '/api/reauth/history':
                    return respond({items: [], total: 0, database_id: state.database});
                case '/api/proxy-pool/status':
                    return respond({nodes: [], sources: {}, mode: 'direct'});
                case '/api/mailboxes/outlook':
                    return respond({path: 'fixture.txt', data: '', count: 0, invalid: 0, duplicates: [], version: 'fixture-v1',
                        ...(state.mailboxError ? {load_error: 'fixture unreadable file'} : {})});
                default: return original(input, init);
            }
        };
        document.querySelector('.language-switch button:last-child').click();
    """)

    def navigate(index):
        tab.run_js(f"document.querySelectorAll('.side-nav button')[{index}].click()")
        wait(tab, f"return document.querySelectorAll('.side-nav button')[{index}].classList.contains('active')",
             f"Navigation {index} failed")

    # Real DOM, all seven routes, English labels and narrow/wide viewports.
    for index in range(7):
        navigate(index)
        for width in (1440, 1024, 768, 390, 320):
            tab.run_cdp("Emulation.setDeviceMetricsOverride", width=width, height=900,
                        deviceScaleFactor=1, mobile=False)
            wait(tab, f"return window.innerWidth === {width}", "Viewport update failed")
            result = tab.run_js("""
                return {width: innerWidth, document: document.documentElement.scrollWidth,
                    page: document.querySelector('.page-heading h1').textContent};
            """)
            assert result["document"] <= width + 1, result
        print(f"WebUI page {index + 1} layout passed", flush=True)

    navigate(3)
    wait(tab, "return document.querySelector('.page-content')?.textContent.includes('fixture unreadable file')",
         "Mailbox load error not displayed")
    tab.run_js("Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Edit replacement file')).click()")
    wait(tab, "return document.querySelector('.mailbox-editor textarea:not(:disabled)') !== null",
         "Mailbox replacement editor cannot be opened")

    navigate(4)
    wait(tab, "return document.querySelector('.terminal')?.textContent.includes('old log')", "Missing first log stream")
    tab.run_js("window.uiFixture.offline = true")
    wait(tab, "return Array.from(document.querySelectorAll('.notice-bar')).some(n => n.textContent.includes('Connection interrupted'))",
         "Disconnected state not shown")
    tab.run_js("Object.assign(window.uiFixture, {offline: false, instance: 'second', log: 'new log'})")
    wait(tab, "const t = document.querySelector('.terminal')?.textContent || ''; return t.includes('new log') && !t.includes('old log')",
         "Log stream did not reset on service restart")

    navigate(5)
    wait(tab, "return document.querySelector('.account-table tbody tr') !== null && document.querySelector('.account-summary') !== null",
         "Account list or statistics missing")
    tab.run_js("window.uiFixture.accountError = true")
    tab.run_js("document.querySelector('.account-filters button[type=submit]').click()")
    wait(tab, "return document.querySelector('.page-content')?.textContent.includes('fixture list unavailable')",
         "Failed account query did not show error")
    assert tab.run_js("return !document.querySelector('.account-table tbody tr')")
    tab.run_js("window.uiFixture.accountError = false; document.querySelector('.account-filters button[type=submit]').click()")
    wait(tab, "return !!document.querySelector('.account-table tbody button')", "Account list did not recover")
    tab.run_js("document.querySelector('.account-table tbody button').click()")
    wait(tab, "return document.querySelector('dialog[open]') !== null", "Account details did not open")
    tab.run_cdp("Input.dispatchKeyEvent", type="keyDown", key="Escape", code="Escape", windowsVirtualKeyCode=27)
    tab.run_cdp("Input.dispatchKeyEvent", type="keyUp", key="Escape", code="Escape", windowsVirtualKeyCode=27)
    wait(tab, "return document.querySelector('dialog[open]') === null", "Escape did not close details")

    navigate(6)
    wait(tab, "return document.querySelector('.history-table tbody button') !== null", "Missing history list")
    tab.run_js("document.querySelector('.history-table tbody button').click()")
    wait(tab, "return document.querySelector('.page-content')?.textContent.includes('Registration run #1')",
         "History details did not open")
    tab.run_js("window.uiFixture.runStatus = 'completed'; document.querySelector('.history-table').closest('.page-stack').querySelector('.surface-heading button').click()")
    wait(tab, "return Array.from(document.querySelectorAll('.surface-heading p')).some(p => p.textContent.includes('completed'))",
         "History refresh left the detail stale")
    tab.run_js("window.uiFixture.database = 'second-db'; document.querySelector('.history-table').closest('.page-stack').querySelector('.surface-heading button').click()")
    wait(tab, "return !document.querySelector('.page-content').textContent.includes('Registration run #1')",
         "Cross-database history detail remained open")
    tab.run_js("window.uiFixture.mailboxError = false")
    navigate(3)
    tab.run_js("window.confirm = () => true; document.querySelector('.mailbox-actions button').click()")
    wait(tab, "return !document.querySelector('.mailbox-editor .dirty-count') && !!document.querySelector('.mailbox-editor textarea:not(:disabled)')", "Clean mailbox fixture was not loaded")
    print("WebUI offline interactions passed", flush=True)
