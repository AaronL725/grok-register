import { useCallback, useEffect, useRef, useState } from 'react'
import {
  AUTH_REQUIRED_EVENT, advanceSessionGeneration, api, getAuthStatus, login as loginRequest, logout as logoutRequest, post, put,
  type AuthStatus, type Config, type ConfigValue, type HealthReport, type LogEntry,
  type MailboxPool, type MailboxTest, type ProxyPreflightResult,
  type ProxySnapshot, type TaskStatus,
} from '../lib/api'
import { type Language } from './configFields'
import { SettingsPage, invalidNumericFields } from './SettingsPage'
import { errorMessage } from './uiErrors'
import { AccountsPage } from './accounts/AccountsPage'
import { HistoryPage } from './history/HistoryPage'
import { LoginPage } from './LoginPage'
import { BrandSymbol, Icon, ThemePicker, useAppearance } from './ui'
import { MailboxPage, ProxyPage } from './WorkspacePanels'
import { pageMeta, t, type Page } from './workspaceCopy'
import { OverviewPage, ConsolePage, StatusBadge, taskStatusLabel } from './WorkspaceViews'

type Notice = { text: string; error?: boolean }
type ConfigResponse = { ok: boolean; config: Config }
type StatusResponse = TaskStatus & { ok: boolean }
type LogsResponse = { ok: boolean; instance: string; latest: number; entries: LogEntry[] }
type MailboxResponse = MailboxPool & { ok: boolean }
type ProxyResponse = ProxySnapshot & { ok: boolean }
type ProxyActionResponse = ProxySnapshot & { ok: boolean; result?: ProxyPreflightResult }

const initialStatus: TaskStatus = {
  running: false, target: 0, success: 0, fail: 0, pending: 0,
  uncertain: 0, warnings: 0, cancelled: false,
}

export function App() {
  const appearance = useAppearance()
  const [language, setLanguage] = useState<Language>(() => localStorage.getItem('grok_register_lang') === 'en' ? 'en' : 'zh')
  const [auth, setAuth] = useState<AuthStatus | null>(null)
  const [authBusy, setAuthBusy] = useState(false)
  const [preserveWorkspace, setPreserveWorkspace] = useState(false)
  const [workspaceKey, setWorkspaceKey] = useState(0)
  const [authError, setAuthError] = useState('')
  useEffect(() => {
    localStorage.setItem('grok_register_lang', language)
    document.documentElement.lang = language === 'zh' ? 'zh-CN' : 'en'
  }, [language])

  useEffect(() => {
    let active = true
    let retry: number | undefined
    const check = async () => {
      try {
        const data = await getAuthStatus()
        if (!active) return
        advanceSessionGeneration()
        if (data.authenticated) setPreserveWorkspace(true)
        setAuth(data)
        setAuthError('')
      } catch (error) {
        if (!active) return
        setAuthError(errorMessage(error))
        retry = window.setTimeout(check, 2000)
      }
    }
    void check()
    return () => { active = false; window.clearTimeout(retry) }
  }, [])

  useEffect(() => {
    const handleUnauthorized = () => {
      advanceSessionGeneration()
      setAuth(previous => previous ? { ...previous, authenticated: false } : previous)
      setAuthError(t(language, 'sessionExpired'))
    }
    window.addEventListener(AUTH_REQUIRED_EVENT, handleUnauthorized)
    return () => window.removeEventListener(AUTH_REQUIRED_EVENT, handleUnauthorized)
  }, [language])

  const signIn = async (username: string, password: string) => {
    setAuthBusy(true)
    setAuthError('')
    try {
      const data = await loginRequest(username, password)
      advanceSessionGeneration()
      if (auth?.username && data.username && data.username !== auth.username) setWorkspaceKey(key => key + 1)
      setPreserveWorkspace(true)
      setAuth(data)
    } catch (error) {
      setAuthError(errorMessage(error) || t(language, 'loginFailed'))
    } finally {
      setAuthBusy(false)
    }
  }

  const signOut = async () => {
    setAuthBusy(true)
    try {
      const data = await logoutRequest()
      advanceSessionGeneration()
      setPreserveWorkspace(false)
      setWorkspaceKey(key => key + 1)
      setAuth(data)
      setAuthError('')
    } finally {
      setAuthBusy(false)
    }
  }

  if (auth === null) {
    return <main className="login-shell">
      <section className="login-card login-loading" aria-live="polite">
        <BrandSymbol />
        <p>{authError ? (language === 'zh' ? '连接异常，正在重试…' : 'Connection unavailable. Retrying…') : t(language, 'authChecking')}</p>
        {authError && <p className="login-error">{authError}</p>}
      </section>
    </main>
  }

  if (!auth.authenticated && !preserveWorkspace) {
    return <LoginPage
      language={language}
      onLanguageChange={setLanguage}
      onSubmit={(username, password) => void signIn(username, password)}
      busy={authBusy}
      error={authError}
      appearance={appearance}
    />
  }

  return <>
    {!auth.authenticated && <LoginPage language={language} onLanguageChange={setLanguage}
      onSubmit={(username, password) => void signIn(username, password)} busy={authBusy} error={authError} appearance={appearance} />}
    <div hidden={!auth.authenticated}>
      <Workspace key={workspaceKey} active={auth.authenticated} appearance={appearance} auth={auth}
        language={language} setLanguage={setLanguage} onSignOut={signOut} authBusy={authBusy} />
    </div>
  </>
}

function Workspace({ active, appearance, auth, language, setLanguage, onSignOut, authBusy }: {
  active: boolean
  appearance: ReturnType<typeof useAppearance>
  auth: AuthStatus; language: Language; setLanguage: (language: Language) => void
  onSignOut: () => Promise<void>; authBusy: boolean
}) {
  const readPage = (): Page => {
    const key = window.location.hash.slice(1)
    return Object.prototype.hasOwnProperty.call(pageMeta, key) ? key as Page : 'overview'
  }
  const [page, setPage] = useState<Page>(readPage)
  const [visitedPages, setVisitedPages] = useState<Set<Page>>(() => new Set([readPage()]))
  const [navOpen, setNavOpen] = useState(false)
  const [settingsQuery, setSettingsQuery] = useState('')
  const [checksOpen, setChecksOpen] = useState(false)
  const heading = useRef<HTMLHeadingElement>(null)
  const previousPage = useRef(page)
  const navigate = (next: Page) => {
    if (readPage() !== next) window.location.hash = next
    setPage(next)
    setVisitedPages(previous => new Set(previous).add(next))
    setNavOpen(false)
    setChecksOpen(false)
  }
  useEffect(() => {
    const syncPage = () => {
      const next = readPage()
      setPage(next)
      setVisitedPages(previous => new Set(previous).add(next))
      setNavOpen(false)
    }
    window.addEventListener('hashchange', syncPage)
    return () => window.removeEventListener('hashchange', syncPage)
  }, [])
  const [config, setConfig] = useState<Config>({})
  const savedConfig = useRef<Config>({})
  const [configLoaded, setConfigLoaded] = useState(false)
  const [configLoading, setConfigLoading] = useState(false)
  const [dirty, setDirty] = useState<Set<string>>(new Set())
  const [status, setStatus] = useState<TaskStatus>(initialStatus)
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [health, setHealth] = useState<HealthReport | null>(null)
  const [proxy, setProxy] = useState<ProxySnapshot | null>(null)
  const [proxyPreflight, setProxyPreflight] = useState<ProxyPreflightResult | null>(null)
  const [proxyReadError, setProxyReadError] = useState('')
  const pollingProxy = useRef(false)
  const [mailbox, setMailbox] = useState<MailboxPool | null>(null)
  const [mailboxDirty, setMailboxDirty] = useState(false)
  const [savedMailboxPath, setSavedMailboxPath] = useState('')
  const [mailboxError, setMailboxError] = useState('')
  const [mailboxRecovery, setMailboxRecovery] = useState<MailboxPool | null>(null)
  const mailboxRequestVersion = useRef(0)
  const [mailboxTest, setMailboxTest] = useState<MailboxTest | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)
  const notify = useCallback((value: Notice) => setNotice(value), [])
  const [saving, setSaving] = useState(false)
  const [healthBusy, setHealthBusy] = useState(false)
  const [proxyBusy, setProxyBusy] = useState(false)
  const [mailboxBusy, setMailboxBusy] = useState(false)
  const [mailboxOperation, setMailboxOperation] = useState<'reload' | 'save' | 'test' | null>(null)
  const [statusConnected, setStatusConnected] = useState<boolean | null>(null)
  const [logsConnected, setLogsConnected] = useState<boolean | null>(null)
  const pollingStatus = useRef(false)
  const sessionRequestVersion = useRef(0)
  const logInstance = useRef('')
  const lastSeq = useRef(0)
  const serverLatest = useRef(0)
  const configRequestVersion = useRef(0)
  const pollingLogs = useRef(false)
  const clearingLogs = useRef(false)
  const logRequestVersion = useRef(0)

  const refreshStatus = useCallback(async () => {
    if (pollingStatus.current) return
    pollingStatus.current = true
    const requestVersion = sessionRequestVersion.current
    try {
      const data = await api<StatusResponse>('/api/status')
      if (requestVersion !== sessionRequestVersion.current) return
      setStatusConnected(true)
      setStatus({
        running: data.running, target: data.target, success: data.success, fail: data.fail,
        pending: data.pending, uncertain: data.uncertain, warnings: data.warnings,
        cancelled: data.cancelled, error: data.error, maintenance: data.maintenance,
        started_at: data.started_at, finished_at: data.finished_at, accounts_file: data.accounts_file,
      })
    } catch {
      if (requestVersion === sessionRequestVersion.current) setStatusConnected(false)
    } finally {
      pollingStatus.current = false
    }
  }, [])

  const refreshLogs = useCallback(async () => {
    if (pollingLogs.current || clearingLogs.current) return
    pollingLogs.current = true
    const requestVersion = logRequestVersion.current
    try {
      const data = await api<LogsResponse>('/api/logs?after=' + lastSeq.current + '&instance=' + encodeURIComponent(logInstance.current))
      if (requestVersion !== logRequestVersion.current) return
      setLogsConnected(true)
      if (data.instance !== logInstance.current || data.latest < lastSeq.current) {
        logInstance.current = data.instance
        lastSeq.current = 0
        setLogs([])
      }
      serverLatest.current = data.latest
      if (data.entries.length) {
        setLogs(previous => [...previous, ...data.entries].slice(-2000))
        lastSeq.current = Math.max(lastSeq.current, data.entries[data.entries.length - 1].seq)
      }
    } catch {
      if (requestVersion === logRequestVersion.current) setLogsConnected(false)
    } finally {
      pollingLogs.current = false
    }
  }, [])

  const refreshConfig = useCallback(async () => {
    const requestVersion = ++configRequestVersion.current
    setConfigLoading(true)
    try {
      const data = await api<ConfigResponse>('/api/config')
      if (requestVersion !== configRequestVersion.current) return
      savedConfig.current = data.config
      setConfig(data.config)
      setSavedMailboxPath(String(data.config.outlook_accounts_file ?? ''))
      setDirty(new Set())
      setConfigLoaded(true)
    } finally {
      if (requestVersion === configRequestVersion.current) setConfigLoading(false)
    }
  }, [])

  const refreshProxy = useCallback(async () => {
    if (pollingProxy.current) return
    pollingProxy.current = true
    try {
      const data = await api<ProxyResponse>('/api/proxy-pool/status')
      setProxy(data)
      setProxyReadError('')
    } catch (error) {
      setProxyReadError(errorMessage(error))
      throw error
    } finally {
      pollingProxy.current = false
    }
  }, [])

  const refreshMailbox = useCallback(async () => {
    const version = ++mailboxRequestVersion.current
    setMailboxError('')
    try {
      const data = await api<MailboxResponse>('/api/mailboxes/outlook')
      if (version !== mailboxRequestVersion.current) return
      setMailboxRecovery(null)
      if (data.load_error) {
        setMailbox(null)
        setMailboxDirty(false)
        setMailboxTest(null)
        setMailboxRecovery(data)
        setMailboxError(data.load_error)
        return
      }
      setMailbox(data)
      setMailboxDirty(false)
      setMailboxTest(null)
    } catch (error) {
      if (version !== mailboxRequestVersion.current) return
      setMailbox(null)
      setMailboxDirty(false)
      setMailboxTest(null)
      setMailboxError(errorMessage(error))
      throw error
    }
  }, [])

  useEffect(() => {
    if (!active) {
      ++sessionRequestVersion.current
      ++logRequestVersion.current
      logInstance.current = ''
      lastSeq.current = 0
      serverLatest.current = 0
      setLogs([])
      setStatusConnected(false)
      setLogsConnected(false)
      return
    }
    if (!configLoaded || (!dirty.size && !mailboxDirty)) {
      void refreshConfig().catch(error => setNotice({ text: errorMessage(error), error: true }))
    }
    void refreshStatus()
    void refreshLogs()
    const timer = window.setInterval(() => { void refreshStatus(); void refreshLogs() }, 1200)
    return () => window.clearInterval(timer)
  }, [active, refreshConfig, refreshStatus, refreshLogs])

  useEffect(() => {
    if (!active || page !== 'proxy') return
    void refreshProxy().catch(error => setNotice({ text: errorMessage(error), error: true }))
    const timer = window.setInterval(() => { void refreshProxy().catch(() => undefined) }, 5000)
    return () => window.clearInterval(timer)
  }, [active, page, refreshProxy])

  useEffect(() => {
    ++mailboxRequestVersion.current
    setMailbox(null)
    setMailboxDirty(false)
    setMailboxError('')
    setMailboxRecovery(null)
    setMailboxTest(null)
  }, [savedMailboxPath])

  useEffect(() => {
    if (!active || page !== 'mailbox' || !configLoaded || mailbox || mailboxDirty || mailboxError || saving || mailboxBusy) return
    setMailboxBusy(true)
    void refreshMailbox().catch(error => setNotice({ text: errorMessage(error), error: true }))
      .finally(() => setMailboxBusy(false))
  }, [active, page, configLoaded, mailbox, mailboxDirty, mailboxError, saving, mailboxBusy, savedMailboxPath, refreshMailbox])

  const signOut = async () => {
    if ((dirty.size || mailboxDirty) && !window.confirm(language === 'zh' ? '退出登录将丢弃未保存的修改，继续？' : 'Signing out discards unsaved changes. Continue?')) return
    try {
      await onSignOut()
    } catch (error) {
      setNotice({ text: errorMessage(error), error: true })
    }
  }

  useEffect(() => {
    const warnBeforeLeave = (event: BeforeUnloadEvent) => {
      if (!dirty.size && !mailboxDirty) return
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', warnBeforeLeave)
    return () => window.removeEventListener('beforeunload', warnBeforeLeave)
  }, [dirty, mailboxDirty])

  const isBusy = status.running || Boolean(status.maintenance) || statusConnected !== true

  const changeConfig = (key: string, value: ConfigValue) => {
    setHealth(null)
    if (key === 'proxy' || key.startsWith('proxy_')) setProxyPreflight(null)
    setConfig(previous => ({ ...previous, [key]: value }))
    setDirty(previous => {
      const next = new Set(previous)
      if (Object.is(savedConfig.current[key], value)) next.delete(key)
      else next.add(key)
      return next
    })
  }

  const saveConfig = async (): Promise<boolean> => {
    const invalidNumbers = invalidNumericFields(config)
    if (invalidNumbers.length) {
      const field = invalidNumbers[0]
      const label = language === 'zh' ? field.zh : field.en
      const range = field.min + '–' + field.max
      setNotice({
        text: language === 'zh'
          ? label + ' 必须是 ' + range + ' 范围内的整数。'
          : label + ' must be a whole number between ' + range + '.',
        error: true,
      })
      navigate('settings')
      return false
    }
    if (!dirty.size) {
      setNotice({ text: t(language, 'noChanges') })
      return true
    }
    if (dirty.has('outlook_accounts_file') && mailboxDirty && !window.confirm(language === 'zh' ? '更改文件路径会放弃未保存的邮箱池草稿，继续？' : 'Changing the file path discards the unsaved mailbox draft. Continue?')) return false
    setSaving(true)
    try {
      const updates: Config = {}
      for (const key of dirty) updates[key] = config[key]
      const result = await put<ConfigResponse>('/api/config', updates)
      savedConfig.current = result.config
      setConfig(result.config)
      setSavedMailboxPath(String(result.config.outlook_accounts_file ?? ''))
      setDirty(new Set())
      setNotice({ text: t(language, 'saved') })
      return true
    } catch (error) {
      setNotice({ text: errorMessage(error), error: true })
      return false
    } finally {
      setSaving(false)
      void refreshStatus()
    }
  }

  const runHealthCheck = async (connectivity: boolean) => {
    if (dirty.size && !(await saveConfig())) return
    setHealth(null)
    setHealthBusy(true)
    try {
      const result = await post<HealthReport>('/api/health-check', { connectivity })
      setHealth(result)
      setNotice({ text: result.ready ? t(language, 'healthReady') : t(language, 'healthIssues'), error: !result.ready })
    } catch (error) {
      setNotice({ text: errorMessage(error), error: true })
    } finally {
      setHealthBusy(false)
      void refreshStatus()
    }
  }

  const startTask = async () => {
    if (dirty.size && !(await saveConfig())) return
    try {
      await post('/api/start')
      setNotice({ text: t(language, 'starting') })
      await refreshStatus()
    } catch (error) {
      setNotice({ text: errorMessage(error), error: true })
    }
  }

  const stopTask = async () => {
    try {
      const result = await post<{ stopped: boolean }>('/api/stop')
      setNotice({ text: result.stopped ? t(language, 'stopSent') : t(language, 'noJob') })
      await refreshStatus()
    } catch (error) {
      setNotice({ text: errorMessage(error), error: true })
    }
  }

  const proxyAction = async (action: 'reload' | 'test' | 'preflight', nodeId?: string) => {
    if (dirty.size && !(await saveConfig())) return
    setProxyPreflight(null)
    setProxyBusy(true)
    try {
      const paths = {
        reload: '/api/proxy-pool/reload',
        test: '/api/proxy-pool/test',
        preflight: '/api/proxy-pool/preflight?node_id=' + encodeURIComponent(nodeId || ''),
      }
      const result = await post<ProxyActionResponse>(paths[action])
      if (result.nodes) setProxy(result)
      else await refreshProxy()
      if (action === 'preflight' && result.result) {
        setProxyPreflight(result.result)
        setNotice({
          text: t(language, result.result.ok ? 'preflightPassed' : 'preflightFailed'),
          error: !result.result.ok,
        })
      } else {
        setProxyPreflight(null)
        setNotice({ text: t(language, action === 'reload' ? 'reload' : 'test') })
      }
    } catch (error) {
      setNotice({ text: errorMessage(error) || t(language, 'proxyActionFailed'), error: true })
    } finally {
      setProxyBusy(false)
      void refreshStatus()
    }
  }

  const mailboxAction = async (action: 'reload' | 'save' | 'test') => {
    if (action !== 'reload' && !mailbox) return
    if (action === 'reload' && mailboxDirty && !window.confirm(language === 'zh' ? '放弃未保存的邮箱池草稿？' : 'Discard the unsaved mailbox draft?')) return
    if (action === 'test') setMailboxTest(null)
    setMailboxBusy(true)
    setMailboxOperation(action)
    try {
      if (action === 'reload') {
        await refreshMailbox()
      } else if (action === 'save' && mailbox) {
        const result = await put<{ ok: boolean; path: string; version: string; count: number; accounts?: MailboxPool['accounts'] }>('/api/mailboxes/outlook', {
          path: mailbox.path, data: mailbox.data, version: mailbox.version,
        })
        setMailbox(previous => previous ? {
          ...previous, path: result.path, version: result.version, count: result.count, invalid: 0, duplicates: [],
          accounts: result.accounts,
        } : previous)
        savedConfig.current = { ...savedConfig.current, outlook_accounts_file: result.path }
        setConfig(previous => ({ ...previous, outlook_accounts_file: result.path }))
        setSavedMailboxPath(result.path)
        setDirty(previous => { const next = new Set(previous); next.delete('outlook_accounts_file'); return next })
        setHealth(null)
        setMailboxDirty(false)
        setMailboxError('')
        setMailboxRecovery(null)
        setMailboxTest(null)
        setNotice({ text: t(language, 'mailboxSaved') })
      } else if (mailbox) {
        const result = await post<MailboxTest>('/api/mailboxes/outlook/test', { data: mailbox.data })
        setMailboxTest(result)
        setNotice({ text: t(language, 'mailboxTested'), error: result.unhealthy > 0 })
      }
    } catch (error) {
      setNotice({ text: errorMessage(error), error: true })
    } finally {
      setMailboxOperation(null)
      setMailboxBusy(false)
      void refreshStatus()
    }
  }

  const clearLogs = async () => {
    if (clearingLogs.current) return
    clearingLogs.current = true
    const requestVersion = ++logRequestVersion.current
    setLogs([])
    try {
      const data = await api<LogsResponse>('/api/logs?after=0')
      if (requestVersion !== logRequestVersion.current) return
      logInstance.current = data.instance
      setLogsConnected(true)
      serverLatest.current = data.latest
      lastSeq.current = data.latest
    } catch (error) {
      lastSeq.current = serverLatest.current
      setNotice({ text: errorMessage(error), error: true })
    } finally {
      clearingLogs.current = false
    }
  }

  const copyLogs = async (entries: LogEntry[]) => {
    try {
      await navigator.clipboard.writeText(entries.map(entry => entry.line).join('\n'))
      setNotice({ text: t(language, 'copied') })
      return true
    } catch {
      return false
    }
  }

  useEffect(() => {
    window.scrollTo(0, 0)
    if (previousPage.current !== page) heading.current?.focus({ preventScroll: true })
    previousPage.current = page
  }, [page])

  const pageInfo = pageMeta[page]
  const connectionLabel = statusConnected === false || logsConnected === false
    ? (language === 'zh' ? '连接中断' : 'Disconnected')
    : statusConnected === null || logsConnected === null
      ? (language === 'zh' ? '连接中' : 'Connecting')
      : (language === 'zh' ? '已连接' : 'Connected')
  const connectionState = statusConnected === false || logsConnected === false ? 'offline'
    : statusConnected === true && logsConnected === true ? 'online' : 'connecting'
  const statusText = connectionState === 'online' ? taskStatusLabel(status, language) : connectionLabel

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand-lockup"><BrandSymbol /><div><strong>{t(language, 'product')}</strong><small>{t(language, 'subtitle')}</small></div><button className="mobile-nav-toggle" type="button" aria-controls="workspace-navigation" aria-expanded={navOpen} aria-label={language === 'zh' ? '页面导航' : 'Page navigation'} onClick={() => setNavOpen(value => !value)}><Icon name={navOpen ? 'close' : 'menu'} /></button></div>
      <div className="sidebar-rule" />
      <span className="nav-caption">{language === 'zh' ? '工作区' : 'WORKSPACE'}</span>
      <nav id="workspace-navigation" className={'side-nav' + (navOpen ? ' is-open' : '')} aria-label={language === 'zh' ? '主导航' : 'Primary navigation'}>
        {(Object.keys(pageMeta) as Page[]).map(key => <button className={'nav-item' + (page === key ? ' active' : '')} type="button" key={key} aria-current={page === key ? 'page' : undefined} onClick={() => navigate(key)}>
          <span className="nav-mark"><Icon name={key} /></span><span>{t(language, pageMeta[key].label)}</span>{page === key && <span className="nav-current" />}
        </button>)}
      </nav>
      <div className="sidebar-bottom"><span className={'local-indicator ' + connectionState}><i aria-hidden="true" />{connectionLabel} · {auth.enabled ? (auth.username || (language === 'zh' ? '已登录' : 'Signed in')) : window.location.host}</span><span className="sidebar-note">{auth.enabled ? (language === 'zh' ? '已登录会话' : 'AUTHENTICATED SESSION') : t(language, 'local')}</span></div>
    </aside>

    <main className="main-area">
      <header className="topbar">
        <div className="breadcrumb"><span>{language === 'zh' ? '工作区' : 'Workspace'}</span><b>/</b><strong>{t(language, pageInfo.label)}</strong></div>
        <div className="topbar-actions">
          {connectionState === 'online' ? <StatusBadge status={status} language={language} /> : <span className={'status-badge connection-' + connectionState}><span className="status-dot" />{connectionLabel}</span>}
          <div className="language-switch" aria-label={t(language, 'language')}>
            <button type="button" aria-pressed={language === 'zh'} aria-label="中文" className={language === 'zh' ? 'active' : ''} onClick={() => setLanguage('zh')}>中</button>
            <button type="button" aria-pressed={language === 'en'} aria-label="English" className={language === 'en' ? 'active' : ''} onClick={() => setLanguage('en')}>EN</button>
          </div>
          <ThemePicker language={language} {...appearance} />
          {auth.enabled && <button className="button button-quiet logout-button" type="button" disabled={authBusy} onClick={() => void signOut()}>{t(language, 'logout')}</button>}
          <a className="repo-link" aria-label="GitHub" href="https://github.com/AaronL725/grok-register" target="_blank" rel="noreferrer"><span className="repo-link-label">GitHub</span><span className="repo-link-short" aria-hidden="true">GH</span> <Icon name="external" /></a>
        </div>
      </header>

      <div className="page-heading" data-page={page}>
        <div><h1 ref={heading} tabIndex={-1}>{t(language, pageInfo.title)}</h1><p>{t(language, pageInfo.description)}</p></div>
        <div className="global-actions">
          <button className="button button-quiet global-checks-toggle" type="button" aria-expanded={checksOpen} aria-controls="workspace-checks" onClick={() => setChecksOpen(open => !open)}>{language === 'zh' ? '检查' : 'Checks'} <span aria-hidden="true">{checksOpen ? '−' : '+'}</span></button>
          <div id="workspace-checks" className={'global-checks' + (checksOpen ? ' is-open' : '')}>
            <button className="button button-quiet" type="button" onClick={() => { setChecksOpen(false); void runHealthCheck(false) }} disabled={isBusy || healthBusy || saving}>{healthBusy ? t(language, 'checking') : t(language, 'staticCheck')}</button>
            <button className="button button-quiet" type="button" onClick={() => { setChecksOpen(false); void runHealthCheck(true) }} disabled={isBusy || healthBusy || saving}>{t(language, 'onlineCheck')}</button>
          </div>
          {status.running
            ? <button className="button button-danger" type="button" onClick={stopTask} disabled={statusConnected !== true}>{t(language, 'stop')}</button>
            : <button className="button button-primary" type="button" onClick={startTask} disabled={isBusy || saving || healthBusy}>{t(language, 'start')}</button>}
        </div>
      </div>

      {(statusConnected === false || logsConnected === false) && <div className="notice-bar is-error" role="status">{language === 'zh' ? '服务连接异常，显示的任务或日志可能不是最新状态。正在自动重连。' : 'Connection interrupted. Task or log data may be stale; reconnecting automatically.'}</div>}
      {notice && <div className={'notice-bar' + (notice.error ? ' is-error' : '')} role="status">
        <span>{notice.error ? '!' : '•'}</span>{notice.text}<button type="button" onClick={() => setNotice(null)} aria-label={language === 'zh' ? '关闭提示' : 'Dismiss'}><Icon name="close" /></button>
      </div>}

      <div className="page-content">
        {active && page === 'overview' && <OverviewPage status={status} statusText={statusText} logs={logs} health={health} language={language} checkDisabled={isBusy || healthBusy || saving} onCheck={() => void runHealthCheck(false)} onNavigate={navigate} />}
        {active && visitedPages.has('settings') && <div hidden={page !== 'settings'}><SettingsPage active={page === 'settings'} query={settingsQuery} onQueryChange={setSettingsQuery} config={config} dirty={dirty} language={language} disabled={isBusy || saving || configLoading || !configLoaded || mailboxBusy} saving={saving}
          loading={configLoading} loaded={configLoaded}
          onChange={changeConfig} onSave={() => void saveConfig()}
          onDiscard={() => { void refreshConfig().catch(error => setNotice({ text: errorMessage(error), error: true })) }}
          onReload={() => { void refreshConfig().catch(error => setNotice({ text: errorMessage(error), error: true })) }} /></div>}
        {active && page === 'proxy' && <ProxyPage snapshot={proxy} preflight={proxyPreflight} readError={proxyReadError} busy={proxyBusy || isBusy || saving} language={language} onAction={(action, nodeId) => void proxyAction(action, nodeId)} />}
        {active && page === 'mailbox' && mailboxError && <section className="surface"><p className="attempt-error">{mailboxError}</p><button className="button button-quiet" type="button" disabled={mailboxBusy || isBusy || saving} onClick={() => void mailboxAction('reload')}>{t(language, 'loadPool')}</button>{mailboxRecovery && <button className="button button-quiet" type="button" disabled={mailboxBusy || isBusy || saving} onClick={() => { setMailbox(mailboxRecovery); setMailboxDirty(true); setMailboxError(''); setMailboxRecovery(null) }}>{language === 'zh' ? '编辑替换文件（不会自动保存）' : 'Edit replacement file (not saved automatically)'}</button>}</section>}
        {active && page === 'mailbox' && <MailboxPage pool={mailbox} test={mailboxTest} language={language} operation={mailboxOperation} busy={mailboxBusy || isBusy || saving || dirty.has('outlook_accounts_file')} dirty={mailboxDirty}
          onReload={() => void mailboxAction('reload')} onSave={() => void mailboxAction('save')} onTest={() => void mailboxAction('test')}
          onDataChange={value => { setMailbox(previous => previous ? { ...previous, data: value } : previous); setMailboxTest(null); setMailboxDirty(true) }}
          onPathChange={value => { setMailbox(previous => previous ? { ...previous, path: value } : previous); setMailboxTest(null); setMailboxDirty(true) }} />}
        {active && visitedPages.has('console') && <div hidden={page !== 'console'}><ConsolePage active={page === 'console'} logs={logs} language={language} onClear={() => void clearLogs()} onCopy={copyLogs} /></div>}
        {active && visitedPages.has('accounts') && <div hidden={page !== 'accounts'}><AccountsPage active={page === 'accounts'} language={language} busy={isBusy || saving} onNotice={notify} /></div>}
        {active && visitedPages.has('history') && <div hidden={page !== 'history'}><HistoryPage active={page === 'history'} language={language} onNotice={notify} /></div>}
      </div>

      <footer className="page-footer"><span>{t(language, 'localOnly')}</span><span>{statusText}{status.error ? ' · ' + status.error : ''}</span></footer>
    </main>
  </div>
}
