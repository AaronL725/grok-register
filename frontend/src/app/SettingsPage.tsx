import { useEffect, useRef, useState } from 'react'
import { api, post, type Config, type ConfigValue } from '../lib/api'
import { configGroups, type ConfigField, type Language } from './configFields'
import { t } from './workspaceCopy'
import { errorMessage } from './uiErrors'

export function invalidNumericFields(config: Config): ConfigField[] {
  return configGroups.flatMap(group => group.fields).filter(field => {
    if (field.kind !== 'number') return false
    const value = config[field.key]
    if (field.nullable && value === null) return false
    return typeof value !== 'number' || !Number.isInteger(value)
      || (field.min != null && value < field.min)
      || (field.max != null && value > field.max)
  })
}

function ConfigControl({ field, value, language, disabled, onChange }: {
  field: ConfigField; value: ConfigValue | undefined; language: Language
  disabled: boolean; onChange: (value: ConfigValue) => void
}) {
  const label = language === 'zh' ? field.zh : field.en
  const help = language === 'zh' ? field.helpZh : field.helpEn
  if (field.kind === 'checkbox') {
    return <label className="toggle-field">
      <span className="toggle-copy"><strong>{label}</strong>{help && <small>{help}</small>}</span>
      <input type="checkbox" checked={Boolean(value)} disabled={disabled} onChange={event => onChange(event.target.checked)} />
      <span className="toggle-track" aria-hidden="true" />
    </label>
  }
  return <label className={'config-field' + (field.wide ? ' is-wide' : '')}>
    <span className="field-label">{label}</span>
    {field.kind === 'select' ? <select value={String(value ?? '')} disabled={disabled} onChange={event => onChange(event.target.value)}>
      {(field.options || []).map(option => <option key={option} value={option}>{option}</option>)}
    </select> : <input
      type={field.kind === 'password' ? 'password' : field.kind === 'number' ? 'number' : 'text'}
      value={value == null ? '' : String(value)} min={field.min} max={field.max} disabled={disabled}
      autoComplete={field.kind === 'password' ? 'new-password' : 'off'} spellCheck={false}
      onChange={event => {
        const raw = event.target.value
        onChange(field.kind === 'number' ? (field.nullable && raw === '' ? null : (raw === '' ? '' : Number(raw))) : raw)
      }}
    />}
    {help && <small>{help}</small>}
  </label>
}

export function SettingsPage({ active, config, dirty, language, disabled, saving, loading, loaded, query, onQueryChange, onChange, onSave, onDiscard, onReload }: {
  active: boolean; config: Config; dirty: Set<string>; language: Language; disabled: boolean; saving: boolean
  query: string; onQueryChange: (value: string) => void
  loading: boolean; loaded: boolean
  onChange: (key: string, value: ConfigValue) => void
  onSave: () => void; onDiscard: () => void; onReload: () => void
}) {
  const invalidNumbers = loaded ? invalidNumericFields(config) : []
  const needle = query.trim().toLocaleLowerCase()
  const filteredGroups = configGroups.map(group => ({
    ...group,
    fields: needle && ![group.zh, group.en].some(text => text.toLocaleLowerCase().includes(needle))
      ? group.fields.filter(field =>
        [field.zh, field.en, field.helpZh || '', field.helpEn || '', field.key]
          .some(text => text.toLocaleLowerCase().includes(needle)))
      : group.fields,
  })).filter(group => group.fields.length > 0)
  const [currentCategory, setCurrentCategory] = useState('')
  const [categoryOpen, setCategoryOpen] = useState(false)
  useEffect(() => {
    if (!active || query) return
    const update = () => {
      const sections = Array.from(document.querySelectorAll<HTMLElement>('.config-section[id^="config-group-"]'))
      const visible = sections.filter(section => section.getBoundingClientRect().top <= (window.innerWidth <= 700 ? 85 : 120))
      const current = visible[visible.length - 1] || sections[0]
      if (current) setCurrentCategory(current.id.replace('config-group-', ''))
    }
    window.addEventListener('scroll', update, { passive: true })
    update()
    return () => window.removeEventListener('scroll', update)
  }, [active, query])
  return <div className="page-stack">
    <div className="section-toolbar config-save-bar">
      <div><span className="eyebrow">{t(language, 'configGroups')}</span><p className="muted">{t(language, 'configHint')}</p>
        {invalidNumbers.length > 0 && <span className="validation-summary" role="status">{invalidNumbers.length} {language === 'zh' ? '项设置需要检查' : 'settings need review'}</span>}
      </div>
      <div className="toolbar-actions">
        {!loaded && <button className="button button-quiet" type="button" onClick={onReload} disabled={loading}>{loading ? t(language, 'loading') : t(language, 'reload')}</button>}
        <span className="dirty-count">{dirty.size ? dirty.size + ' ' + t(language, 'dirty') : ''}</span>
        <button className="button button-quiet" type="button" onClick={onDiscard} disabled={!dirty.size || disabled}>{t(language, 'discard')}</button>
        <button className="button button-primary" type="button" onClick={onSave} disabled={!dirty.size || disabled || saving || invalidNumbers.length > 0}>{saving ? t(language, 'saving') : t(language, 'save')}</button>
      </div>
    </div>
    <nav className="config-category-nav" aria-label={language === 'zh' ? '设置分类' : 'Settings categories'}>
      <label className="config-category-search"><span className="sr-only">{language === 'zh' ? '搜索配置项目' : 'Search settings'}</span>
        <input type="search" value={query} placeholder={language === 'zh' ? '搜索配置项目…' : 'Search settings…'} onChange={event => onQueryChange(event.target.value)} /></label>
      <button type="button" className="config-category-toggle" aria-expanded={categoryOpen} onClick={() => setCategoryOpen(open => !open)}>
        {language === 'zh' ? '配置分类' : 'Categories'} <span aria-hidden="true">{categoryOpen ? '−' : '+'}</span>
      </button>
      {categoryOpen && <div className="config-category-links">{configGroups.map(group => <button type="button" key={group.id} className={'config-category-link' + (currentCategory === group.id ? ' is-active' : '')}
        aria-current={currentCategory === group.id ? 'location' : undefined}
        onClick={() => {
          onQueryChange('')
          setCurrentCategory(group.id)
          setCategoryOpen(false)
          window.requestAnimationFrame(() => document.getElementById('config-group-' + group.id)?.scrollIntoView({ behavior: 'smooth' }))
        }}>
        {language === 'zh' ? group.zh : group.en}</button>)}</div>}
    </nav>
    {!filteredGroups.length && <p className="empty-state">{language === 'zh' ? '没有匹配的配置项' : 'No matching settings'}</p>}
    {filteredGroups.map(group => <section id={'config-group-' + group.id} className="surface config-section" key={group.id}>
      <div className="surface-heading">
        <div><h2>{language === 'zh' ? group.zh : group.en}</h2><p>{language === 'zh' ? group.descriptionZh : group.descriptionEn}</p></div>
        <span className="field-count">{String(group.fields.length).padStart(2, '0')}</span>
      </div>
      <div className="config-grid">
        {group.fields.map(field => <div key={field.key} className={'config-control-wrap' + (field.wide ? ' is-wide' : '')}>
          <ConfigControl field={field} value={config[field.key]} language={language} disabled={disabled} onChange={value => onChange(field.key, value)} />
          {loaded && invalidNumbers.some(invalid => invalid.key === field.key) && <small className="validation-error" role="alert">
            {language === 'zh' ? '请输入' : 'Enter'} {field.min}–{field.max} {language === 'zh' ? '范围内的整数' : 'as a whole number'}
          </small>}
        </div>)}
      </div>
      {group.id === 'adspower' && <AdsPowerDiagnostics
        key={String(config.adspower_enabled) + ':' + String(config.adspower_profile_limit) + ':' + String(config.adspower_account_quota) + ':' + String(dirty.size > 0)}
        language={language} enabled={config.adspower_enabled === true}
        kernelVersion={typeof config.adspower_kernel_version === 'string' ? config.adspower_kernel_version : ''}
        ownedSmokeEnabled={config.adspower_managed_cli_owned_page === true}
        sessionsEnabled={config.adspower_managed_cli_sessions === true}
        registrationEnabled={config.adspower_managed_cli_registration === true}
        disabled={disabled || dirty.size > 0} />}
    </section>)}
  </div>
}

type AdsPowerInstallPreview = { version: string; installed_version: string | null }

type AdsPowerDiagnostic = {
  managed_version?: string | null
  status: 'disabled' | 'missing_dependency' | 'missing_credentials' | 'unverified'
  cli_present: boolean | null
  credentials_present: boolean | null
  checked_at?: string
}

function AdsPowerDiagnostics({ language, enabled, disabled, kernelVersion, ownedSmokeEnabled, sessionsEnabled, registrationEnabled }: {
  language: Language; enabled: boolean; disabled: boolean
  kernelVersion: string; ownedSmokeEnabled: boolean; sessionsEnabled: boolean; registrationEnabled: boolean
}) {
  const [result, setResult] = useState<AdsPowerDiagnostic | null>(null)
  const [checking, setChecking] = useState(false)
  const [failed, setFailed] = useState(false)
  const [preview, setPreview] = useState<AdsPowerInstallPreview | null>(null)
  const [installationError, setInstallationError] = useState('')
  const [installing, setInstalling] = useState(false)
  const [checkingLatest, setCheckingLatest] = useState(false)
  const [runtime, setRuntime] = useState<string | null>(null)
  const [cliStatus, setCliStatus] = useState<string | null>(null)
  const [lifecycleBusy, setLifecycleBusy] = useState(false)
  const [profiles, setProfiles] = useState<Array<{profile_id: string; name: string; group_name: string}>>([])
  const [catalogAccess, setCatalogAccess] = useState<string | null>(null)
  const [selectedProfiles, setSelectedProfiles] = useState<string[]>([])
  const runtimeRequestVersion = useRef(0)
  const [managedSessions, setManagedSessions] = useState<{profiles: string[]; selected: string[]; capacity: number; count: number} | null>(null)
  const [sessionBusy, setSessionBusy] = useState<string | null>(null)
  const [sessionMessage, setSessionMessage] = useState('')
  const [kernelBusy, setKernelBusy] = useState(false)
  const [kernelMessage, setKernelMessage] = useState('')
  const [smokeBusy, setSmokeBusy] = useState(false)
  const [smokeMessage, setSmokeMessage] = useState('')
  const [sandboxBusy, setSandboxBusy] = useState(false)
  const [sandboxMessage, setSandboxMessage] = useState('')
  const zh = language === 'zh'
  const readableError = (error: unknown): string => {
    const code = errorMessage(error)
    const messages: Record<string, [string, string]> = {
      npm_tls_certificate_error: ['npm TLS 证书验证失败，请检查本机 NODE_EXTRA_CA_CERTS 与网络代理配置', 'npm TLS certificate verification failed; check NODE_EXTRA_CA_CERTS and proxy settings'],
      npm_network_error: ['npm 网络连接失败，请检查代理或 DNS', 'npm network request failed; check proxy or DNS'],
      npm_timeout: ['npm 请求超时，请检查网络与代理', 'npm request timed out; check network and proxy'],
      npm_launch_failed: ['无法启动 npm，请检查 Node.js 与 npm 安装', 'Could not launch npm; check Node.js/npm installation'],
      npm_execution_failed: ['npm 执行失败，请在本机检查 npm 日志', 'npm failed; inspect local npm logs'],
      cli_tls_certificate_error: ['CLI TLS 证书校验失败，请检查本机证书配置', 'CLI TLS verification failed; check local certificates'],
      cli_network_error: ['CLI 网络连接失败，请检查网络与代理', 'CLI network request failed; check network and proxy'],
      cli_timeout: ['CLI 命令超时', 'CLI command timed out'],
      cli_launch_failed: ['无法启动 CLI，请检查安装和运行时权限', 'Could not launch CLI; check installation and permissions'],
      cli_auth_or_login_rejected: ['CLI 认证被供应商拒绝：可能是登录状态或 API Key 问题，尚不能断定 Key 无效', 'Vendor rejected CLI authentication: login status or API key may be responsible'],
      runtime_ownership_unverified: ['无法证明本机 CLI 属于项目专用运行时，已拒绝访问', 'Cannot verify that this local CLI belongs to the managed runtime; access denied'],
      runtime_credential_mismatch: ['本机 CLI 保存的启动凭证与当前服务配置不一致', 'Managed CLI startup credential does not match this service configuration'],
      browser_test_disabled: ['请先开启并保存本机专用 CLI 的自有页面测试选项', 'Enable and save the isolated CLI owned-page test option first'],
      browser_status_unverified: ['无法确认该环境是否已开启，已拒绝重复启动', 'Cannot verify whether this profile is already open; refusing to start'],
      browser_page_unverified: ['浏览器连接或受控测试页验证失败', 'Browser connection or owned-page verification failed'],
      sandbox_page_contract_failed: ['自有沙箱页面缺少预期元素', 'Expected owned sandbox element is missing'],
      sandbox_browser_failed: ['自有沙箱浏览器操作失败', 'Owned sandbox browser operation failed'],
      invalid_debug_address: ['AdsPower 返回了无效或非本机 CDP 地址，已拒绝连接', 'AdsPower returned an invalid or non-loopback CDP address; connection blocked'],
      browser_cleanup_failed: ['浏览器测试后的环境关闭操作失败，请手动检查并关闭', 'Failed to close the browser profile after the test; inspect and close it manually'],
      kernel_installation_unverified: ['内核下载或安装尚未确认完成，请检查官方 CLI 环境', 'Kernel download or installation is not confirmed complete; inspect the official CLI environment'],
      managed_cli_platform_unavailable: ['指纹环境注册集成仅支持已验证的 Linux 专用 CLI 运行时', 'Registration with fingerprint profiles requires the verified Linux-only managed CLI runtime'],
      profile_capacity_unavailable: ['已选环境均被占用或无法安全接管，请先关闭占用环境', 'All selected profiles are busy or cannot be safely claimed; close them before retrying'],
      runtime_not_running: ['专用 AdsPower CLI 运行时尚未启动', 'The isolated AdsPower CLI runtime is not running'],
      invalid_kernel_version: ['请填写 Chrome 内核的 2–3 位版本号', 'Enter a 2–3 digit Chrome kernel version'],
      managed_sessions_disabled: ['请先保存并启用本机会话管理选项', 'Enable and save local session management first'],
      managed_profile_capacity_reached: ['已达到同时运行环境上限，请先关闭一个环境', 'Concurrent profile limit reached; close a managed profile first'],
      profile_already_managed: ['此环境已由项目管理', 'This profile is already managed by the application'],
      profile_not_managed: ['此环境不是由项目启动的，拒绝关闭', 'This profile was not launched by this application; refusing to close'],
      managed_profiles_still_open: ['还有项目管理的浏览器环境在运行，请先逐个关闭', 'Close all application-managed profiles before stopping the CLI'],
      managed_session_owner_changed: ['CLI 运行时已变化，无法安全接管旧环境', 'CLI runtime changed; cannot safely adopt old sessions'],
      managed_session_state_unverified: ['无法验证本机环境管理记录，已拒绝操作', 'Cannot verify local session ownership record; operation blocked'],
      profile_already_open: ['环境已在其他地方打开，拒绝接管', 'Profile is already open elsewhere; refusing to take over'],
      authentication_not_enforced: ['独立 CLI 的 Local API 未强制校验凭证，已阻止读取环境和页面测试。官方设置是否对独立 CLI 生效尚待供应商确认。', 'Standalone CLI Local API does not enforce authentication; profile access and owned-page tests remain blocked. Vendor confirmation is required for secure standalone configuration.'],
      authentication_unverified: ['无法确认 Local API 安全校验，已阻止环境访问。', 'Local API authentication could not be verified; profile access is blocked.'],
    }
    return messages[code]?.[zh ? 0 : 1] ?? code
  }
  const labels = {
    disabled: zh ? '未启用' : 'Disabled',
    missing_dependency: zh ? '缺少 CLI' : 'CLI not found',
    missing_credentials: zh ? '缺少凭证' : 'Credentials missing',
    unverified: zh ? '本地前提满足；运行时连接未验证' : 'Local prerequisites present; runtime connection unverified',
  }
  const refresh = async () => {
    setChecking(true)
    setResult(null)
    setFailed(false)
    try {
      setResult(await api<AdsPowerDiagnostic>('/api/adspower/diagnostics'))
    } catch {
      setFailed(true)
    } finally {
      setChecking(false)
    }
  }
  useEffect(() => {
    if (!enabled || disabled) return
    let cancelled = false
    const requestVersion = ++runtimeRequestVersion.current
    // A lightweight local-only status check enables the correct button.
    // Do not contact npm merely because the settings panel was opened.
    void api<{status: string}>('/api/adspower/cli-status')
      .then(data => { if (!cancelled && requestVersion === runtimeRequestVersion.current) setCliStatus(data.status) })
      .catch(() => { if (!cancelled && requestVersion === runtimeRequestVersion.current) setCliStatus('unverified') })
    return () => { cancelled = true }
  }, [enabled, disabled])

  const checkLatest = async () => {
    if (checkingLatest) return
    setCheckingLatest(true)
    setPreview(null)
    setInstallationError('')
    try {
      setPreview(await api<AdsPowerInstallPreview>('/api/adspower/install-preview'))
    } catch (error) {
      setInstallationError(readableError(error))
    } finally {
      setCheckingLatest(false)
    }
  }

  const install = async () => {
    if (!preview || installing) return
    setInstalling(true)
    setInstallationError('')
    try {
      await post('/api/adspower/install', { version: preview.version, confirm: true })
      await refresh()
      // The package is installed even if a separate status probe fails.
      // Do not misreport a successful install as an installation failure.
      const requestVersion = ++runtimeRequestVersion.current
      try {
        const state = await api<{status: string}>('/api/adspower/cli-status')
        if (requestVersion === runtimeRequestVersion.current) setCliStatus(state.status)
      } catch {
        if (requestVersion === runtimeRequestVersion.current) setCliStatus('unverified')
      }
      setPreview({ ...preview, installed_version: preview.version })
    } catch (error) {
      setInstallationError(readableError(error))
    } finally {
      setInstalling(false)
    }
  }
  const refreshSessions = async () => {
    if (!sessionsEnabled && !registrationEnabled) return
    try {
      setManagedSessions(await api<{profiles: string[]; selected: string[]; capacity: number; count: number}>('/api/adspower/sessions'))
    } catch (error) {
      setManagedSessions(null)
      setInstallationError(readableError(error))
    }
  }
  const manageSession = async (profileId: string, action: 'start' | 'stop') => {
    if (sessionBusy) return
    setSessionBusy(profileId)
    setSessionMessage('')
    try {
      await post('/api/adspower/sessions', {profile_id: profileId, action, confirm: true})
      await refreshSessions()
      setSessionMessage(action === 'start'
        ? (zh ? '浏览器环境已启动' : 'Browser profile launched')
        : (zh ? '浏览器环境已关闭' : 'Browser profile closed'))
    } catch (error) {
      setSessionMessage(readableError(error))
    } finally {
      setSessionBusy(null)
    }
  }
  const refreshRuntime = async () => {
    const requestVersion = ++runtimeRequestVersion.current
    setInstallationError('')
    try {
      const cli = await api<{status: string}>('/api/adspower/cli-status')
      if (requestVersion !== runtimeRequestVersion.current) return
      setCliStatus(cli.status)
      const state = await api<{status: string}>('/api/adspower/runtime-status')
      if (requestVersion !== runtimeRequestVersion.current) return
      setRuntime(state.status)
      const listing = await api<{profiles: Array<{profile_id: string; name: string; group_name: string}>; selected: string[]; access_model?: string}>('/api/adspower/profiles')
      if (requestVersion !== runtimeRequestVersion.current) return
      setProfiles(listing.profiles)
      setSelectedProfiles(listing.selected)
      setCatalogAccess(listing.access_model ?? null)
    } catch (error) {
      if (requestVersion !== runtimeRequestVersion.current) return
      setProfiles([])
      setSelectedProfiles([])
      setCatalogAccess(null)
      setInstallationError(readableError(error))
    } finally {
      if (requestVersion === runtimeRequestVersion.current) await refreshSessions()
    }
  }
  const lifecycle = async (action: 'start' | 'stop') => {
    if (lifecycleBusy) return
    runtimeRequestVersion.current += 1
    setLifecycleBusy(true)
    setInstallationError('')
    try {
      await post('/api/adspower/cli-lifecycle', { action, confirm: true })
      await refreshRuntime()
    } catch (error) {
      setInstallationError(readableError(error))
    } finally {
      setLifecycleBusy(false)
    }
  }
  const installKernel = async () => {
    if (kernelBusy || !kernelVersion || !(ownedSmokeEnabled || sessionsEnabled)) return
    setKernelBusy(true)
    setKernelMessage('')
    try {
      await post('/api/adspower/kernel', { confirm: true, version: kernelVersion })
      setKernelMessage(zh ? '官方 Chrome 内核安装完成' : 'Official Chrome kernel installation completed')
    } catch (error) {
      setKernelMessage(readableError(error))
    } finally {
      setKernelBusy(false)
    }
  }
  const testOwnedPage = async (profileId: string) => {
    if (smokeBusy || sandboxBusy || !selectedProfiles.includes(profileId)) return
    setSmokeBusy(true)
    setSmokeMessage('')
    try {
      await post('/api/adspower/smoke', { profile_id: profileId, confirm: true })
      setSmokeMessage(zh ? '自有页面测试成功' : 'Owned-page smoke test passed')
    } catch (error) {
      setSmokeMessage(readableError(error))
    } finally {
      setSmokeBusy(false)
    }
  }
  const testOwnedSandbox = async (profileId: string) => {
    if (sandboxBusy || smokeBusy || !selectedProfiles.includes(profileId)) return
    setSandboxBusy(true)
    setSandboxMessage('')
    try {
      await post('/api/adspower/sandbox-signup', { profile_id: profileId, confirm: true })
      setSandboxMessage(zh ? '自有注册沙箱端到端测试通过（未创建真实账号）' : 'Owned signup sandbox E2E passed (no real accounts created)')
    } catch (error) {
      setSandboxMessage(readableError(error))
    } finally {
      setSandboxBusy(false)
    }
  }
  const presence = (value: boolean | null) => value === null
    ? (zh ? '未检查' : 'Not checked')
    : value ? (zh ? '存在' : 'Present') : (zh ? '缺失' : 'Missing')
  return <div>
    <p className="muted">{!enabled ? labels.disabled : failed
      ? (zh ? '诊断请求失败' : 'Diagnostic request failed')
      : result ? labels[result.status] : (zh ? '尚未检查；请先保存配置' : 'Not checked; save configuration first')}</p>
    {enabled && result && <p className="muted">CLI: {presence(result.cli_present)} · ADS_API_KEY: {presence(result.credentials_present)} · {result.checked_at}
      {result.managed_version ? ' · v' + result.managed_version : ''}</p>}
    {enabled && preview && preview.installed_version !== preview.version && !disabled && <div className="config-field">
      <p>{zh ? '检测到官方最新版' : 'Latest official release'}: {preview.version}</p>
      <p className="muted">{zh ? '确认后将下载并安装至服务端专用用户目录；不会启动浏览器。' : 'Confirmation installs into a dedicated server-side user directory without launching a browser.'}</p>
      <button className="button button-quiet" type="button" disabled={installing}
        onClick={() => void install()}>{installing ? (zh ? '安装中…' : 'Installing…') : (zh ? '确认安装 AdsPower CLI ' : 'Confirm installation of AdsPower CLI ') + preview.version}</button>
    </div>}
    {enabled && preview && preview.installed_version === preview.version && <p className="muted">
      {zh ? '已安装 CLI ' : 'CLI installed: '}{preview.version}{zh ? '；尚未验证运行时连接。' : '; runtime connectivity is unverified.'}</p>}
    {enabled && !disabled && <div className="toolbar-actions">
      <button className="button button-quiet" type="button" disabled={lifecycleBusy || installing} onClick={() => void refreshRuntime()}>
        {zh ? '检查运行时与既有环境' : 'Check runtime and existing profiles'}
      </button>
      {runtime && <span className="muted">Local API: {runtime}{runtime === 'reachable' && (zh ? '（仅可达，不代表云端认证）' : ' (reachable only; cloud authentication unverified)')}</span>}
      {cliStatus && <span className="muted">CLI: {cliStatus}</span>}
      <button type="button" className="button button-quiet"
        disabled={disabled || lifecycleBusy || cliStatus !== 'stopped'}
        onClick={() => void lifecycle('start')}>{zh ? '确认启动 CLI' : 'Confirm CLI start'}</button>
      <button type="button" className="button button-quiet"
        disabled={disabled || lifecycleBusy || cliStatus !== 'running'}
        onClick={() => void lifecycle('stop')}>{zh ? '确认停止 CLI' : 'Confirm CLI stop'}</button>
    </div>}
    {enabled && (sessionsEnabled || registrationEnabled) && !disabled && <div className="config-field">
      <div className="toolbar-actions">
        <strong>{zh ? '浏览器环境管理' : 'Browser profile sessions'}</strong>
        <button type="button" className="button button-quiet" disabled={!!sessionBusy}
          onClick={() => void refreshSessions()}>{zh ? '刷新会话' : 'Refresh sessions'}</button>
      </div>
      <p className="muted">{managedSessions
        ? (zh ? '当前运行 ' : 'Currently running ') + managedSessions.count + ' / ' + managedSessions.capacity
        : (zh ? '尚未读取本机环境状态' : 'Local session status not checked')}</p>
      {managedSessions?.selected.map(profileId => {
        const running = managedSessions.profiles.includes(profileId)
        return <div key={profileId} className="toolbar-actions">
          <span>{profileId} · {running ? (zh ? '项目已启动' : 'Managed') : (zh ? '未由项目启动' : 'Not managed')}</span>
          {(sessionsEnabled || running) && <button type="button" className="button button-quiet" disabled={!!sessionBusy}
            onClick={() => void manageSession(profileId, running ? 'stop' : 'start')}>
            {sessionBusy === profileId
              ? (zh ? '处理中…' : 'Working…')
              : running ? (zh ? '关闭此环境' : 'Close profile') : (zh ? '启动此环境' : 'Open profile')}
          </button>}
        </div>
      })}
      {managedSessions?.profiles.filter(p => !managedSessions.selected.includes(p)).map(profileId =>
        <div key={profileId} className="toolbar-actions">
          <span>{profileId} · {zh ? '已取消选择，但仍由项目启动' : 'No longer selected; still owned by app'}</span>
          <button type="button" className="button button-quiet" disabled={!!sessionBusy}
            onClick={() => void manageSession(profileId, 'stop')}>{zh ? '关闭此环境' : 'Close profile'}</button>
        </div>)}
      {sessionMessage && <p className="muted">{sessionMessage}</p>}
      <p className="muted">{sessionsEnabled ? (zh
        ? '仅操作本机 CLI 及已保存的既有环境；不关闭外部启动的环境，不暴露 CDP 地址。'
        : 'Only saved existing profiles in the verified local CLI; never closes externally opened profiles or exposes CDP addresses.')
        : (zh ? '注册模式仅显示并允许关闭本项目已启动的环境，不允许手动启动新环境。'
          : 'Registration mode only lists and closes profiles launched by this application; it cannot start new profiles.')}</p>
    </div>}
    {enabled && (ownedSmokeEnabled || sessionsEnabled || registrationEnabled) && !disabled && kernelVersion && <div className="toolbar-actions">
      <button type="button" className="button button-quiet"
        disabled={kernelBusy || cliStatus !== 'running'}
        onClick={() => void installKernel()}>{kernelBusy
          ? (zh ? '安装内核中…' : 'Installing kernel…')
          : (zh ? '确认安装 Chrome 内核 ' : 'Confirm Chrome kernel install ') + kernelVersion}</button>
      <span className="muted">{zh ? '仅安装已保存版本，不会自动启动环境' : 'Installs only the saved version; does not launch a profile'}</span>
    </div>}
    {enabled && kernelMessage && <p className="muted">{kernelMessage}</p>}
    {enabled && catalogAccess === 'managed_cli_local_process' && <p className="muted">{zh
      ? '目录来自本机专用 CLI 进程，不代表供应商 Local API 已启用逐请求 Key 校验。可另行开启“单个环境自有页面测试”，手动验证浏览器内核与 CDP 连接。'
      : 'Catalog provided by the isolated local CLI process, not per-request API Key verification. Separately enable the single-profile owned-page test to verify browser kernel and CDP connectivity.'}</p>}
    {enabled && profiles.map(profile => <div key={profile.profile_id} className="toolbar-actions">
      <span>{profile.name || profile.profile_id} ({profile.profile_id})</span>
      {!selectedProfiles.includes(profile.profile_id) && <span className="muted">{zh ? '未保存为测试环境' : 'Not saved for testing'}</span>}
      <button type="button" className="button button-quiet"
        disabled={disabled || smokeBusy || sandboxBusy || !selectedProfiles.includes(profile.profile_id)}
        onClick={() => void testOwnedPage(profile.profile_id)}>
        {zh ? '测试自有页面（已保存选择才可用）' : 'Test owned page (saved selection only)'}
      </button>
      {ownedSmokeEnabled && <button type="button" className="button button-quiet"
        disabled={disabled || smokeBusy || sandboxBusy || !selectedProfiles.includes(profile.profile_id)}
        onClick={() => void testOwnedSandbox(profile.profile_id)}>
        {sandboxBusy ? (zh ? '验证沙箱中…' : 'Testing sandbox…')
          : (zh ? '验证自有注册沙箱（模拟账号）' : 'Test owned signup sandbox (simulated)')}
      </button>}
    </div>)}
    {enabled && smokeMessage && <p className="muted">{smokeMessage}</p>}
    {enabled && sandboxMessage && <p className="muted">{sandboxMessage}</p>}
    {enabled && installationError && <p className="validation-error">{installationError}</p>}
    <div className="toolbar-actions">
      <button className="button button-quiet" type="button" disabled={!enabled || disabled || checkingLatest || installing}
        onClick={() => void checkLatest()}>{checkingLatest
          ? (zh ? '查询中…' : 'Checking…')
          : (zh ? '检查最新 CLI 版本' : 'Check latest CLI version')}</button>
      <button className="button button-quiet" type="button" disabled={!enabled || disabled || checking}
        onClick={() => void refresh()}>{checking ? (zh ? '检查中' : 'Checking') : (zh ? '刷新本地诊断' : 'Refresh local diagnostics')}</button>
      <a href="https://help.adspower.com/docs/api" target="_blank" rel="noreferrer">{zh ? '官方帮助' : 'Official help'}</a>
    </div>
  </div>
}

