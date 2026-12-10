import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const read = path => readFile(new URL(path, import.meta.url), 'utf8')
const readApp = async () => (await Promise.all(['App.tsx', 'SettingsPage.tsx', 'workspaceCopy.ts', 'WorkspaceViews.tsx', 'WorkspacePanels.tsx'].map(path => read('../src/app/' + path)))).join('\n')

test('React entrypoint loads the app and shared stylesheet', async () => {
  const entry = await read('../src/main.tsx')
  assert.match(entry, /createRoot/)
  assert.match(entry, /\.\/app\/App/)
  assert.match(entry, /\.\/styles\.css/)
})

test('the workspace keeps all primary operator workflows', async () => {
  const app = await readApp()
  for (const page of ['overview', 'settings', 'proxy', 'mailbox', 'console']) {
    assert.ok(app.includes("'" + page + "'"), 'missing page: ' + page)
  }
  for (const endpoint of [
    '/api/config', '/api/status', '/api/logs', '/api/start', '/api/stop',
    '/api/health-check', '/api/proxy-pool/status', '/api/proxy-pool/reload',
    '/api/proxy-pool/test', '/api/proxy-pool/preflight',
    '/api/mailboxes/outlook', '/api/mailboxes/outlook/test',
  ]) {
    assert.ok(app.includes(endpoint), 'missing API integration: ' + endpoint)
  }
})

test('workspace keeps bilingual navigation, repository link and mailbox test controls', async () => {
  const app = await readApp()
  assert.ok(app.includes("localStorage.getItem('grok_register_lang')"))
  assert.ok(app.includes("localStorage.setItem('grok_register_lang', language)"))
  assert.ok(app.includes("onClick={() => setLanguage('zh')}"))
  assert.ok(app.includes("onClick={() => setLanguage('en')}"))
  assert.ok(app.includes('href="https://github.com/AaronL725/grok-register" target="_blank"'))
  assert.ok(app.includes("void runHealthCheck(false)"))
  assert.ok(app.includes("void runHealthCheck(true)"))
  assert.ok(app.includes("testPool: '测试邮箱池'"))
  assert.ok(app.includes("testPool: 'Test pool'"))
  assert.match(app, /onClick=\{onTest\}[^\n]*t\(language, 'testPool'\)/)
  assert.ok(app.includes("onTest={() => void mailboxAction('test')}"))
})

test('numeric configuration inputs preserve empty values and validate ranges', async () => {
  const app = await readApp()
  assert.match(app, /raw === '' \? '' : Number\(raw\)/)
  assert.match(app, /function invalidNumericFields/)
  assert.match(app, /invalidNumbers\.length > 0/)
})

test('AdsPower diagnostics stay opt-in and use a nullable capacity', async () => {
  const app = await readApp()
  assert.ok(app.includes('/api/adspower/diagnostics'))
  assert.ok(app.includes("field.nullable && raw === '' ? null"))
  assert.ok(app.includes('disabled={!enabled || disabled || checking}'))
  assert.ok(app.includes('disabled={disabled || dirty.size > 0}'))
  const fields = await read('../src/app/configFields.ts')
  assert.ok(fields.includes("number('adspower_account_quota'"))
  assert.ok(!fields.includes("secret('ADS_API_KEY'"))
})

test('AdsPower npm preview is explicit and CLI state loads without the registry', async () => {
  const app = await readApp()
  const panel = app.slice(app.indexOf('function AdsPowerDiagnostics'), app.indexOf('function ProxyPage'))
  assert.ok(panel.includes("onClick={() => void checkLatest()}"))
  assert.ok(panel.includes("void api<{status: string}>('/api/adspower/cli-status')"))
  assert.ok(!panel.includes("void api<AdsPowerInstallPreview>('/api/adspower/install-preview')"))
  assert.ok(panel.includes("cli_auth_or_login_rejected"))
})

test('AdsPower runtime, registration opt-in, and owned-page controls stay explicit', async () => {
  const app = await readApp()
  const fields = await read('../src/app/configFields.ts')
  for (const path of ['/api/adspower/runtime-status', '/api/adspower/profiles', '/api/adspower/smoke']) {
    assert.ok(app.includes(path))
  }
  assert.ok(app.includes('profile_id: profileId, confirm: true'))
  assert.ok(app.includes('/api/adspower/cli-lifecycle'))
  assert.ok(app.includes('/api/adspower/cli-status'))
  assert.ok(fields.includes("toggle('adspower_managed_cli_registration'"))
})

test('owned-page diagnostic buttons honor saved selection and stale refreshes are ignored', async () => {
  const app = await readApp()
  const panel = app.slice(app.indexOf('function AdsPowerDiagnostics'), app.indexOf('function ProxyPage'))
  assert.ok(panel.includes('setSelectedProfiles(listing.selected)'))
  assert.ok(panel.includes('!selectedProfiles.includes(profile.profile_id)'))
  assert.ok(panel.includes('!selectedProfiles.includes(profileId)'))
  const refresh = panel.slice(panel.indexOf('const refreshRuntime ='), panel.indexOf('const lifecycle ='))
  assert.ok(refresh.includes('++runtimeRequestVersion.current'))
  assert.ok((refresh.match(/requestVersion !== runtimeRequestVersion.current/g) || []).length >= 4)
  assert.ok(refresh.includes('requestVersion === runtimeRequestVersion.current'))
})

test('settings cannot be edited while a configuration save is in flight', async () => {
  const app = await readApp()
  assert.ok(app.includes('disabled={isBusy || saving || configLoading || !configLoaded || mailboxBusy}'))
})

test('settings remain locked until config loads and can retry a failed load', async () => {
  const app = await readApp()
  assert.ok(app.includes('const [configLoaded, setConfigLoaded] = useState(false)'))
  assert.ok(app.includes('setConfigLoaded(true)'))
  assert.ok(app.includes('requestVersion !== configRequestVersion.current'))
  assert.ok(app.includes('!loaded && <button'))
  assert.ok(app.includes('onReload={() => { void refreshConfig()'))
})

test('mailbox drafts survive navigation until the user explicitly reloads', async () => {
  const app = await readApp()
  assert.ok(app.includes("if (!active || page !== 'mailbox' || !configLoaded || mailbox || mailboxDirty || mailboxError || saving || mailboxBusy) return"))
  assert.ok(app.includes("onReload={() => void mailboxAction('reload')}"))
})

test('mailbox inputs and actions stay disabled until pool data is loaded', async () => {
  const app = await readApp()
  assert.ok(app.includes('disabled={busy || !pool}'))
  assert.ok(app.includes('disabled={busy || !pool || !pool.data.trim()}'))
})

test('mailbox reload remains available when the initial pool request fails', async () => {
  const app = await readApp()
  const action = app.slice(app.indexOf('const mailboxAction = async'), app.indexOf('const clearLogs = async'))
  assert.match(action, /if \(action !== 'reload' && !mailbox\) return/)
  assert.ok(action.includes("if (action === 'reload')"))
})

test('proxy preflight displays each target result and reports failures', async () => {
  const app = await readApp()
  assert.ok(app.includes('preflight.targets.map'))
  assert.ok(app.includes("result.result.ok ? 'preflightPassed' : 'preflightFailed'"))
})

test('proxy preflight and mailbox edits remain observable', async () => {
  const app = await readApp()
  assert.match(app, /preflight\.targets\.map/)
  assert.match(app, /snapshot\?\.error/)
  assert.match(app, /mailboxDirty/)
  assert.match(app, /test\.unhealthy/)
})

test('editing mailbox or proxy settings invalidates stale diagnostics', async () => {
  const app = await readApp()
  assert.ok(app.includes("if (key === 'proxy' || key.startsWith('proxy_')) setProxyPreflight(null)"))
  assert.ok(app.includes('setMailboxTest(null); setMailboxDirty(true)'))
})

test('task status labels distinguish cancelled runs from idle state', async () => {
  const app = await readApp()
  assert.ok(app.includes("return status.cancelled ? t(language, 'stopped') : t(language, 'idle')"))
  assert.ok(app.includes('taskStatusLabel(status, language)'))
})

test('rerunning dependency checks clears stale results while loading', async () => {
  const app = await readApp()
  assert.ok(app.includes('const runHealthCheck = async (connectivity: boolean) => {\n    if (dirty.size && !(await saveConfig())) return\n    setHealth(null)'))
})

test('console clear cannot replay an in-flight batch and copy uses filtered entries', async () => {
  const app = await readApp()
  assert.ok(app.includes('const clearingLogs = useRef(false)'))
  assert.ok(app.includes('requestVersion !== logRequestVersion.current'))
  assert.ok(app.includes('onCopy(filtered)'))
  assert.ok(app.includes("api<LogsResponse>('/api/logs?after=0')"))
})

test('dashboard reflects current health and complete proxy source diagnostics', async () => {
  const app = await readApp()
  assert.ok(app.includes("activityDesc"))
  assert.ok(app.includes('source?.protocol_counts'))
  assert.ok(app.includes('setHealth(null)'))
})

test('overview sponsor uses the bundled image, referral link and natural aspect ratio', async () => {
  const app = await readApp()
  const overview = await read('../src/app/WorkspaceViews.tsx')
  assert.match(overview, /className="metric-grid"[\s\S]*className="sponsor-section"[\s\S]*className="sponsor-banner"/)
  assert.ok(overview.includes('href="https://www.adspower.net/share/ZD0o6F"'))
  assert.ok(overview.includes('target="_blank" rel="sponsored noopener noreferrer"'))
  assert.ok(overview.includes("new URL('../assets/adspower-banner.jpg', import.meta.url).href"))
  assert.ok(overview.includes('width={2048} height={240}'))
  const css = await read('../src/styles.css')
  assert.match(css, /\.sponsor-banner img\s*\{[^}]*width:\s*100%;\s*height:\s*auto;/)
  const image = await readFile(new URL('../src/assets/adspower-banner.jpg', import.meta.url))
  assert.deepEqual([...image.subarray(0, 3)], [255, 216, 255])
})

test('layout includes responsive mobile breakpoints', async () => {
  const css = await read('../src/styles.css')
  assert.match(css, /max-width: 980px/)
  assert.match(css, /max-width: 700px/)
  assert.match(css, /max-width: 420px/)
})

test('account workspace covers filtering, detail, export, delete and reauthentication', async () => {
  const app = await readApp()
  const accounts = await read('../src/app/accounts/AccountsPage.tsx')
  for (const page of ['accounts', 'history']) assert.ok(app.includes("'" + page + "'"))
  for (const endpoint of [
    '/api/accounts?', '/api/accounts/', '/api/accounts/export',
    '/api/reauth/status', '/api/reauth/start', '/api/reauth/stop',
  ]) assert.ok(accounts.includes(endpoint), 'missing account workflow: ' + endpoint)
  assert.ok(accounts.includes("method: 'DELETE'"))
  assert.ok(accounts.includes('window.confirm'))
  assert.ok(accounts.includes('new Blob([text]'))
})

test('account requests carry the database identity of the displayed list', async () => {
  const accounts = await read('../src/app/accounts/AccountsPage.tsx')
  assert.ok(accounts.includes('currentDatabaseId.current !== result.database_id'))
  assert.ok(accounts.includes('setDatabaseId(result.database_id)'))
  assert.ok(accounts.includes("'?database_id=' + encodeURIComponent(databaseId)"))
  for (const endpoint of [
    "'/api/accounts/' + id", "'/api/accounts'", "'/api/accounts/export'", "'/api/reauth/start'",
  ]) assert.ok(accounts.includes('accountPath(' + endpoint + ')'), 'unscoped account request: ' + endpoint)
  const reset = accounts.slice(accounts.indexOf('if (currentDatabaseId.current !== result.database_id)'), accounts.indexOf('setItems(result.items)'))
  assert.ok(reset.includes('setSelected(new Set())'))
  assert.ok(reset.includes('++detailRequestVersion.current'))
  assert.ok(reset.includes('setDetail(null)'))
})

test('history workspace exposes registration attempts, reauthentication jobs and screenshot previews', async () => {
  const history = await read('../src/app/history/HistoryPage.tsx')
  for (const endpoint of [
    '/api/jobs/history?', '/api/jobs/history/', '/api/reauth/history',
    '/api/reauth/jobs/', '/screenshot',
  ]) assert.ok(history.includes(endpoint), 'missing history integration: ' + endpoint)
  assert.ok(history.includes('attempt.traceback'))
  assert.ok(history.includes('attempt.screenshot_path'))
})

test('account and history screens keep secrets out of the visible account detail', async () => {
  const accounts = await read('../src/app/accounts/AccountsPage.tsx')
  const detail = accounts.slice(accounts.indexOf('function AccountDetailPanel'), accounts.indexOf('export function AccountsPage'))
  assert.ok(detail.includes('account.email'))
  assert.ok(!detail.includes('account.password'))
  assert.ok(!detail.includes('account.sso'))
})

test('history attempt diagnostics are paginated and stale detail requests are ignored', async () => {
  const history = await read('../src/app/history/HistoryPage.tsx')
  assert.ok(history.includes("limit=' + PAGE_SIZE + '&offset=' + nextOffset"))
  assert.ok(history.includes('attemptRequestVersion.current'))
  assert.ok(history.includes('jobRequestVersion.current'))
})

test('bulk account selection stays within backend reauthentication batch size', async () => {
  const accounts = await read('../src/app/accounts/AccountsPage.tsx')
  assert.ok(accounts.includes('selected.size >= 200'))
  assert.ok(accounts.includes('selected.size > 200'))
})

test('closing reauthentication details invalidates an in-flight detail request', async () => {
  const history = await read('../src/app/history/HistoryPage.tsx')
  assert.match(history, /setSelectedJob\(null\)[\s\S]{0,100}jobRequestVersion\.current \+= 1/)
})

test('reauthentication history remains renderable after an account is deleted', async () => {
  const api = await read('../src/lib/api.ts')
  const accounts = await read('../src/app/accounts/AccountsPage.tsx')
  const history = await read('../src/app/history/HistoryPage.tsx')
  assert.ok(api.includes('account_id: number | null'))
  assert.ok(accounts.includes('key={item.account_id ?? item.email}'))
  assert.ok(history.includes('key={item.account_id ?? item.email}'))
})

test('log stream resets on instance change and disconnected state is visible', async () => {
  const app = await readApp()
  assert.ok(app.includes('data.instance !== logInstance.current'))
  assert.ok(app.includes('setStatusConnected(false)'))
  assert.ok(app.includes('setLogsConnected(false)'))
})

test('history reads carry the displayed database context and refresh details', async () => {
  const history = await read('../src/app/history/HistoryPage.tsx')
  assert.ok(history.includes('acceptDatabase(result.database_id)'))
  assert.ok(history.includes("'/screenshot?database_id='"))
  assert.ok(history.includes('await loadAttempts(updated.id, attemptOffset)'))
  assert.ok(history.includes('await openJob(updated)'))
})

test('account view supports local date boundaries, database summary and native modal', async () => {
  const accounts = await read('../src/app/accounts/AccountsPage.tsx')
  assert.ok(accounts.includes("'/api/stats?database_id='"))
  assert.ok(accounts.includes('draftFilters.registration_run_id'))
  assert.ok(accounts.includes('local.toISOString()'))
  assert.ok(accounts.includes('element.showModal()'))
  assert.ok(accounts.includes('onCancel='))
  assert.ok(accounts.includes('disabled={loading || !items.length}'))
})

test('WebUI supports optional session login and logout', async () => {
  const app = await readApp()
  const login = await read('../src/app/LoginPage.tsx')
  const api = await read('../src/lib/api.ts')

  for (const endpoint of ['/api/auth/status', '/api/auth/login', '/api/auth/logout']) {
    assert.ok(api.includes(endpoint), 'missing auth endpoint: ' + endpoint)
  }
  assert.ok(app.includes('LoginPage'))
  assert.ok(app.includes('if (!auth.authenticated && !preserveWorkspace)'))
  assert.ok(app.includes('<Workspace key={workspaceKey} active={auth.authenticated}'))
  assert.ok(app.includes('retry = window.setTimeout(check, 2000)'))
  assert.ok(api.includes('generation === sessionGeneration'))
  assert.ok(api.includes("response.headers.get('WWW-Authenticate') === 'Session'"))
  assert.ok(app.includes("t(language, 'logout')"))
  assert.ok(login.includes('autoComplete="username"'))
  assert.ok(login.includes('autoComplete="current-password"'))
  assert.ok(login.includes('aria-live="polite"'))
})

test('visual system preserves accessible fallbacks and adaptive appearance', async () => {
  const css = await read('../src/styles.css')
  const ui = await read('../src/app/ui.tsx')
  assert.match(ui, /prefers-color-scheme: dark/)
  assert.match(css, /data-theme="dark"/)
  assert.match(css, /prefers-reduced-motion: reduce/)
  assert.match(css, /:focus-visible/)
  assert.match(css, /@supports not \(backdrop-filter: blur\(1px\)\)/)
  assert.match(css, /\.sponsor-banner\s*\{[^}]*max-width: 520px/)
})

test('brand and search use shared vector components', async () => {
  const ui = await read('../src/app/ui.tsx')
  assert.ok(ui.includes('src="/favicon.svg"'))
  assert.ok(ui.includes('aria-label={label}'))
  assert.ok(ui.includes('<circle'))
  const api = await read('../src/lib/api.ts')
  assert.ok(api.includes('AbortSignal.timeout(15000)'))
})

test('session expiry preserves in-memory drafts without persisting credentials', async () => {
  const app = await read('../src/app/App.tsx')
  assert.ok(app.includes('preserveWorkspace'))
  assert.ok(app.includes('<div hidden={!auth.authenticated}>'))
  assert.ok(app.includes('++logRequestVersion.current'))
  assert.ok(app.includes('++sessionRequestVersion.current'))
  assert.ok(!app.includes('sessionStorage.setItem'))
})

test('review repairs keep local draft warnings and responsive records', async () => {
  const app = await read('../src/app/App.tsx')
  const accounts = await read('../src/app/accounts/AccountsPage.tsx')
  const settings = await read('../src/app/SettingsPage.tsx')
  assert.ok(app.includes("window.addEventListener('beforeunload'"))
  assert.ok(app.includes('savedConfig.current'))
  assert.ok(app.includes('visitedPages.has('))
  assert.ok(accounts.includes('account-mobile-card'))
  assert.ok(accounts.includes('invalidDateRange'))
  assert.ok(accounts.includes('input.current.indeterminate'))
  assert.ok(settings.includes('const invalidNumbers = loaded ? invalidNumericFields(config) : []'))
  assert.ok(settings.includes('config-control-wrap'))
})

test('retained pages pause hidden category tracking and refresh the summary on activation', async () => {
  const app = await read('../src/app/App.tsx')
  const settings = await read('../src/app/SettingsPage.tsx')
  const views = await read('../src/app/WorkspaceViews.tsx')
  const accounts = await read('../src/app/accounts/AccountsPage.tsx')
  assert.ok(app.includes("checkDisabled={isBusy || healthBusy || saving}"))
  assert.ok(views.includes('disabled={checkDisabled} onClick={onCheck}'))
  assert.ok(app.includes("SettingsPage active={page === 'settings'}"))
  assert.ok(settings.includes('if (!active || query) return'))
  assert.ok(accounts.includes("if (active) statsDatabase.current = ''"))
})
