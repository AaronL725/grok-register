import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  AUTH_REQUIRED_EVENT, advanceSessionGeneration, api, getAuthStatus, login as loginRequest, logout as logoutRequest, post, put,
  type AuthStatus, type Config, type ConfigValue, type HealthReport, type LogEntry,
  type MailboxPool, type MailboxTest, type ProxyNode, type ProxyPreflightResult,
  type ProxySnapshot, type TaskStatus,
} from '../lib/api'
import { configGroups, type ConfigField, type Language } from './configFields'
import { AccountsPage } from './accounts/AccountsPage'
import { HistoryPage } from './history/HistoryPage'
import { LoginPage } from './LoginPage'
import { BrandSymbol, Icon, SearchField, ThemePicker } from './ui'

type Page = 'overview' | 'settings' | 'proxy' | 'mailbox' | 'console' | 'accounts' | 'history'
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

const copy = {
  zh: {
    product: 'GROK REGISTER', subtitle: '本地自动化工作台',
    overview: '总览', settings: '配置中心', proxy: '代理池', mailbox: '邮箱池', console: '运行日志',
    accounts: '账号管理', history: '任务历史',
    overviewTitle: '工作台总览', settingsTitle: '配置中心', proxyTitle: '代理网络', mailboxTitle: 'Outlook 邮箱池', consoleTitle: '运行日志',
    accountsTitle: '账号管理', historyTitle: '任务历史',
    overviewDesc: '查看任务状态、执行进度与系统检查结果。',
    settingsDesc: '管理注册参数、邮箱服务、代理网络和后处理集成。',
    proxyDesc: '查看节点探测、运行健康与出口状态，并执行注册路径预检。',
    mailboxDesc: '维护 Outlook 邮箱凭据池，并在保存前测试 IMAP / Microsoft Graph。',
    consoleDesc: '查看实时任务日志，支持搜索与复制。',
    accountsDesc: '筛选账号、管理凭据记录，并执行重新登录与授权恢复。',
    historyDesc: '查看注册批次、失败诊断、截图和重新登录历史。',
    local: '仅本机控制台', idle: '待机', running: '运行中', maintenance: '维护操作中', stopped: '已停止',
    target: '目标数量', success: '成功', failed: '失败', pending: '待恢复', uncertain: '结果不确定', warnings: '警告',
    progress: '执行进度', quickActions: '快捷入口', latestActivity: '最新活动', activityDesc: '最近的注册活动记录', systemHealth: '依赖健康检查',
    noActivity: '暂无活动记录', open: '打开', save: '保存修改', discard: '放弃修改', dirty: '项未保存',
    saved: '配置已保存', noChanges: '没有需要保存的修改', start: '开始任务', stop: '停止任务',
    staticCheck: '静态检查', onlineCheck: '联网检查', loading: '加载中…', loadFailed: '加载失败',
    reload: '重新加载', test: '测试节点', preflight: '路径预检', noNodes: '没有可显示的代理节点',
    source: '订阅源', node: '节点', protocol: '协议', backend: '后端', endpoint: '入口类型',
    probe: '探测状态', runtime: '运行健康', latency: '延迟', exitIp: '出口 IP',
    sessions: '并发', failures: '失败', cooldown: '冷却', lastError: '最近错误',
    healthy: '正常', unhealthy: '异常', unavailable: '不可用', unknown: '未探测',
    rotating: '旋转入口', fixed: '固定节点', noSamples: '暂无业务样本',
    mailboxPath: '邮箱池文件', mailboxFormat: '每行格式：email----password----clientId----refreshToken----auto/imap/graph',
    mailboxData: '邮箱账号列表', count: '账号数量', invalid: '无效记录', duplicates: '重复邮箱',
    loadPool: '读取文件', savePool: '保存邮箱池', testPool: '测试邮箱池', healthyMail: '可用', unhealthyMail: '不可用',
    testResults: '连接测试结果', imap: 'IMAP', graph: 'Graph', usable: '可用', notUsable: '不可用',
    logs: '日志', searchLogs: '搜索日志内容…', copyLogs: '复制日志', clearLogs: '清空视图',
    noLogs: '暂无日志', configGroups: '配置分组', error: '错误', warning: '警告',
    healthReady: '检查通过', healthIssues: '存在需要处理的问题', healthNone: '尚未运行健康检查',
    language: '语言', general: '基础设置', mail: '邮箱服务', grok2api: 'Grok2API 集成', cpa: 'CPA / OIDC 集成',
    unsaved: '有未保存的修改', proxyActionFailed: '代理池操作失败', mailboxSaved: '邮箱池已保存',
    mailboxTested: '邮箱池测试完成', preflightDone: '注册路径预检结果', preflightPassed: '注册路径预检通过', preflightFailed: '注册路径预检未通过',
    reachable: '网络可达', notReachable: '网络不可达', cloudflareBlock: '检测到 Cloudflare 拦截', noJob: '当前没有运行中的任务',
    stopSent: '已发送停止请求', copied: '日志已复制', copyFailed: '复制失败',
    saving: '正在保存…', checking: '正在检查…', starting: '正在启动…',
    configHint: '敏感配置以密码形式显示。保存时仅提交发生变化的字段。',
    invalidNumbers: '数值配置必须是范围内的整数，修正后才能保存。',
    healthSummary: '检查摘要', localOnly: 'LOCAL CONTROL PLANE',
    logout: '退出登录', loginFailed: '登录失败', sessionExpired: '会话已过期，请重新登录', authChecking: '正在验证访问权限…',
  },
  en: {
    product: 'GROK REGISTER', subtitle: 'Local automation workspace',
    overview: 'Overview', settings: 'Configuration', proxy: 'Proxy pool', mailbox: 'Mailbox pool', console: 'Activity log',
    accounts: 'Accounts', history: 'Task history',
    overviewTitle: 'Workspace overview', settingsTitle: 'Configuration', proxyTitle: 'Proxy network', mailboxTitle: 'Outlook mailbox pool', consoleTitle: 'Activity log',
    accountsTitle: 'Account management', historyTitle: 'Task history',
    overviewDesc: 'Monitor task status, execution progress and system checks.',
    settingsDesc: 'Manage registration, email, proxy and post-processing settings.',
    proxyDesc: 'Inspect node probes, runtime health and exits; run registration-path preflight.',
    mailboxDesc: 'Manage Outlook credentials and test IMAP / Microsoft Graph before saving.',
    consoleDesc: 'Inspect live task logs, search messages and copy output.',
    accountsDesc: 'Filter saved accounts and manage reauthentication and authorization recovery.',
    historyDesc: 'Inspect registration runs, failure diagnostics, screenshots and reauthentication history.',
    local: 'Local console only', idle: 'Idle', running: 'Running', maintenance: 'Maintenance', stopped: 'Stopped',
    target: 'Target', success: 'Succeeded', failed: 'Failed', pending: 'Pending', uncertain: 'Uncertain', warnings: 'Warnings',
    progress: 'Execution progress', quickActions: 'Quick access', latestActivity: 'Latest activity', activityDesc: 'Recent registration activity', systemHealth: 'Dependency health',
    noActivity: 'No recent activity', open: 'Open', save: 'Save changes', discard: 'Discard changes', dirty: 'unsaved',
    saved: 'Configuration saved', noChanges: 'There are no changes to save', start: 'Start task', stop: 'Stop task',
    staticCheck: 'Static check', onlineCheck: 'Connectivity check', loading: 'Loading…', loadFailed: 'Load failed',
    reload: 'Reload', test: 'Test nodes', preflight: 'Path preflight', noNodes: 'No proxy nodes to display',
    source: 'Sources', node: 'Node', protocol: 'Protocol', backend: 'Backend', endpoint: 'Endpoint',
    probe: 'Probe', runtime: 'Runtime health', latency: 'Latency', exitIp: 'Exit IP',
    sessions: 'Sessions', failures: 'Failures', cooldown: 'Cooldown', lastError: 'Last error',
    healthy: 'Healthy', unhealthy: 'Unhealthy', unavailable: 'Unavailable', unknown: 'Not probed',
    rotating: 'Rotating gateway', fixed: 'Fixed node', noSamples: 'No business samples',
    mailboxPath: 'Mailbox file', mailboxFormat: 'One row: email----password----clientId----refreshToken----auto/imap/graph',
    mailboxData: 'Mailbox accounts', count: 'Accounts', invalid: 'Invalid rows', duplicates: 'Duplicate emails',
    loadPool: 'Load file', savePool: 'Save pool', testPool: 'Test pool', healthyMail: 'Healthy', unhealthyMail: 'Unhealthy',
    testResults: 'Connection results', imap: 'IMAP', graph: 'Graph', usable: 'Usable', notUsable: 'Unavailable',
    logs: 'Logs', searchLogs: 'Search log messages…', copyLogs: 'Copy logs', clearLogs: 'Clear view',
    noLogs: 'No logs yet', configGroups: 'Configuration groups', error: 'Error', warning: 'Warning',
    healthReady: 'Checks passed', healthIssues: 'Some checks need attention', healthNone: 'No health check has been run',
    language: 'Language', general: 'General', mail: 'Email services', grok2api: 'Grok2API integration', cpa: 'CPA / OIDC integration',
    unsaved: 'You have unsaved changes', proxyActionFailed: 'Proxy pool operation failed', mailboxSaved: 'Mailbox pool saved',
    mailboxTested: 'Mailbox pool test completed', preflightDone: 'Registration path preflight result', preflightPassed: 'Registration path preflight passed', preflightFailed: 'Registration path preflight failed',
    reachable: 'Reachable', notReachable: 'Unreachable', cloudflareBlock: 'Cloudflare block detected', noJob: 'No registration job is running',
    stopSent: 'Stop request sent', copied: 'Logs copied', copyFailed: 'Copy failed',
    saving: 'Saving…', checking: 'Checking…', starting: 'Starting…',
    configHint: 'Sensitive settings are masked. Only changed fields are submitted when saving.',
    invalidNumbers: 'Numeric settings must be whole numbers within their allowed ranges.',
    healthSummary: 'Check summary', localOnly: 'LOCAL CONTROL PLANE',
    logout: 'Sign out', loginFailed: 'Sign-in failed', sessionExpired: 'Session expired. Please sign in again.', authChecking: 'Checking access…',
  },
} as const

const pageMeta: Record<Page, { label: keyof typeof copy.zh; title: keyof typeof copy.zh; description: keyof typeof copy.zh; mark: string }> = {
  overview: { label: 'overview', title: 'overviewTitle', description: 'overviewDesc', mark: '01' },
  settings: { label: 'settings', title: 'settingsTitle', description: 'settingsDesc', mark: '02' },
  proxy: { label: 'proxy', title: 'proxyTitle', description: 'proxyDesc', mark: '03' },
  mailbox: { label: 'mailbox', title: 'mailboxTitle', description: 'mailboxDesc', mark: '04' },
  console: { label: 'console', title: 'consoleTitle', description: 'consoleDesc', mark: '05' },
  accounts: { label: 'accounts', title: 'accountsTitle', description: 'accountsDesc', mark: '06' },
  history: { label: 'history', title: 'historyTitle', description: 'historyDesc', mark: '07' },
}

function t(language: Language, key: keyof typeof copy.zh): string {
  return copy[language][key]
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

function invalidNumericFields(config: Config): ConfigField[] {
  return configGroups.flatMap(group => group.fields).filter(field => {
    if (field.kind !== 'number') return false
    const value = config[field.key]
    if (field.nullable && value === null) return false
    return typeof value !== 'number' || !Number.isInteger(value)
      || (field.min != null && value < field.min)
      || (field.max != null && value > field.max)
  })
}

function taskStatusLabel(status: TaskStatus, language: Language): string {
  if (status.running) return t(language, 'running')
  if (status.maintenance) return t(language, 'maintenance')
  return status.cancelled ? t(language, 'stopped') : t(language, 'idle')
}

function StatusBadge({ status, language }: { status: TaskStatus; language: Language }) {
  const label = taskStatusLabel(status, language)
  return <span className={'status-badge ' + (status.running ? 'is-running' : status.maintenance ? 'is-maintenance' : '')}>
    <span className="status-dot" />{label}
  </span>
}

function Metric({ label, value, tone = '' }: { label: string; value: number; tone?: string }) {
  return <article className="metric-card">
    <span className="metric-label">{label}</span>
    <strong className={'metric-value ' + tone}>{value.toLocaleString()}</strong>
  </article>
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

function SettingsPage({ config, dirty, language, disabled, saving, loading, loaded, onChange, onSave, onDiscard, onReload }: {
  config: Config; dirty: Set<string>; language: Language; disabled: boolean; saving: boolean
  loading: boolean; loaded: boolean
  onChange: (key: string, value: ConfigValue) => void
  onSave: () => void; onDiscard: () => void; onReload: () => void
}) {
  const invalidNumbers = invalidNumericFields(config)
  return <div className="page-stack">
    <div className="section-toolbar">
      <div><span className="eyebrow">{t(language, 'configGroups')}</span><p className="muted">{t(language, 'configHint')}</p>
        {invalidNumbers.length > 0 && <p className="validation-error">{t(language, 'invalidNumbers')} · {invalidNumbers.map(field => language === 'zh' ? field.zh : field.en).join(', ')}</p>}
      </div>
      <div className="toolbar-actions">
        {!loaded && <button className="button button-quiet" type="button" onClick={onReload} disabled={loading}>{loading ? t(language, 'loading') : t(language, 'reload')}</button>}
        <span className="dirty-count">{dirty.size ? dirty.size + ' ' + t(language, 'dirty') : ''}</span>
        <button className="button button-quiet" type="button" onClick={onDiscard} disabled={!dirty.size || disabled}>{t(language, 'discard')}</button>
        <button className="button button-primary" type="button" onClick={onSave} disabled={!dirty.size || disabled || saving || invalidNumbers.length > 0}>{saving ? t(language, 'saving') : t(language, 'save')}</button>
      </div>
    </div>
    {configGroups.map(group => <section className="surface config-section" key={group.id}>
      <div className="surface-heading">
        <div><h2>{language === 'zh' ? group.zh : group.en}</h2><p>{language === 'zh' ? group.descriptionZh : group.descriptionEn}</p></div>
        <span className="field-count">{String(group.fields.length).padStart(2, '0')}</span>
      </div>
      <div className="config-grid">
        {group.fields.map(field => <ConfigControl key={field.key} field={field} value={config[field.key]} language={language} disabled={disabled} onChange={value => onChange(field.key, value)} />)}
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

function OverviewPage({ status, logs, health, language, onNavigate }: {
  status: TaskStatus; logs: LogEntry[]; health: HealthReport | null
  language: Language; onNavigate: (page: Page) => void
}) {
  const completed = status.success + status.fail + status.pending + status.uncertain
  const percent = status.target > 0 ? Math.min(100, completed / status.target * 100) : 0
  const actions: Array<{ page: Page; title: string; description: string; mark: string }> = [
    { page: 'settings', title: t(language, 'settings'), description: language === 'zh' ? '调整运行参数与集成配置' : 'Adjust runtime and integration settings', mark: 'CFG' },
    { page: 'proxy', title: t(language, 'proxy'), description: language === 'zh' ? '查看代理节点与出口状态' : 'Inspect proxy nodes and exits', mark: 'NET' },
    { page: 'mailbox', title: t(language, 'mailbox'), description: language === 'zh' ? '管理 Outlook 凭据与连通性' : 'Manage Outlook credentials and connectivity', mark: 'MAIL' },
    { page: 'console', title: t(language, 'console'), description: language === 'zh' ? '查看实时执行日志' : 'Inspect live execution logs', mark: 'LOG' },
  ]
  return <div className="page-stack">
    <section className="metric-grid">
      <Metric label={t(language, 'target')} value={status.target} />
      <Metric label={t(language, 'success')} value={status.success} tone="tone-good" />
      <Metric label={t(language, 'failed')} value={status.fail} tone="tone-bad" />
      <Metric label={t(language, 'pending')} value={status.pending} tone="tone-warn" />
      <Metric label={t(language, 'uncertain')} value={status.uncertain} />
      <Metric label={t(language, 'warnings')} value={status.warnings} tone="tone-warn" />
    </section>
    <div className="content-grid">
      <section className="surface progress-surface">
        <div className="surface-heading"><div><h2>{t(language, 'progress')}</h2><p>{t(language, 'quickActions')}</p></div><strong className="progress-percent">{Math.round(percent)}%</strong></div>
        <div className="progress-track"><span style={{ width: percent + '%' }} /></div>
        <div className="progress-foot"><span>{completed} / {status.target || 0}</span><span>{taskStatusLabel(status, language)}</span></div>
        <div className="shortcut-grid">
          {actions.map(action => <button className="shortcut-card" key={action.page} type="button" onClick={() => onNavigate(action.page)}>
            <span className="shortcut-mark">{action.mark}</span><strong>{action.title}</strong><small>{action.description}</small><span className="shortcut-arrow"><Icon name="external" /></span>
          </button>)}
        </div>
      </section>
      <section className="surface health-surface">
        <div className="surface-heading"><div><h2>{t(language, 'systemHealth')}</h2><p>{t(language, 'healthSummary')}</p></div><span className={'health-indicator ' + (health ? (health.ready ? 'good' : 'warn') : '')} /></div>
        {!health ? <p className="empty-state">{t(language, 'healthNone')}</p> : <>
          <div className="health-result"><strong>{health.ready ? t(language, 'healthReady') : t(language, 'healthIssues')}</strong><span>{health.error_count} {t(language, 'error')} · {health.warning_count} {t(language, 'warning')}</span></div>
          <div className="health-list">{health.checks.map(check => <div className="health-row" key={check.key}>
            <span className={'health-tag ' + check.status.toLowerCase()}>{check.status}</span><span>{check.name}</span><small>{check.message}</small>
          </div>)}</div>
        </>}
      </section>
    </div>
    <section className="surface activity-surface">
      <div className="surface-heading"><div><h2>{t(language, 'latestActivity')}</h2><p>{t(language, 'activityDesc')}</p></div><button className="text-button" type="button" onClick={() => onNavigate('console')}>{t(language, 'open')} <Icon name="external" /></button></div>
      {logs.length ? <div className="activity-list">{logs.slice(-8).reverse().map(entry => <div className="activity-row" key={entry.seq}>
        <span className="activity-seq">{String(entry.seq).padStart(5, '0')}</span><span>{entry.line}</span>
      </div>)}</div> : <p className="empty-state">{t(language, 'noActivity')}</p>}
    </section>
    <aside className="sponsor-section" aria-label={language === 'zh' ? '项目赞助' : 'Project sponsor'}>
      <span className="sponsor-label">{language === 'zh' ? '项目赞助' : 'Project sponsor'}</span>
    <a className="sponsor-banner" href="https://www.adspower.net/share/ZD0o6F" target="_blank" rel="sponsored noopener noreferrer">
      <img src={new URL('../assets/adspower-banner.jpg', import.meta.url).href} width={2048} height={240} alt={language === 'zh' ? 'AdsPower 赞助广告（在新标签页打开）' : 'AdsPower sponsor (opens in a new tab)'} />
    </a>

    </aside>
  </div>
}

function ProxyPage({ snapshot, preflight, busy, language, onAction }: {
  snapshot: ProxySnapshot | null; preflight: ProxyPreflightResult | null
  busy: boolean; language: Language
  onAction: (action: 'reload' | 'test' | 'preflight', nodeId?: string) => void
}) {
  const nodes = snapshot?.nodes || []
  const sources = snapshot?.sources || {}
  const probeLabel = (status?: string) => status === 'healthy' ? t(language, 'healthy')
    : status === 'unhealthy' ? t(language, 'unhealthy') : status === 'unavailable' ? t(language, 'unavailable') : t(language, 'unknown')
  const probeDetails = (node: ProxyNode, family: 'ipv4_probe' | 'ipv6_probe') => {
    const probe = node[family]
    if (!probe?.status || probe.status === 'unknown') return (family === 'ipv4_probe' ? 'IPv4' : 'IPv6') + ' —'
    return (family === 'ipv4_probe' ? 'IPv4' : 'IPv6') + ' ' + probeLabel(probe.status) +
      (probe.latency_ms ? ' · ' + probe.latency_ms + 'ms' : '') + (probe.exit_ip ? ' · ' + probe.exit_ip : '')
  }
  return <div className="page-stack">
    <div className="section-toolbar"><div><span className="eyebrow">NETWORK / PROBES</span><p className="muted">{snapshot?.mode || '—'} · {nodes.length} nodes</p></div>
      <div className="toolbar-actions">
        <button className="button button-quiet" type="button" disabled={busy} onClick={() => onAction('reload')}>{t(language, 'reload')}</button>
        <button className="button button-primary" type="button" disabled={busy} onClick={() => onAction('test')}>{busy ? t(language, 'checking') : t(language, 'test')}</button>
      </div>
    </div>
    {snapshot?.error && <section className="surface proxy-manager-error">
      <strong>{t(language, 'loadFailed')}</strong><p>{snapshot.error}</p>
    </section>}
    <section className="surface">
      <div className="surface-heading"><div><h2>{t(language, 'source')}</h2><p>{language === 'zh' ? '本地文件与订阅源解析摘要' : 'Local file and subscription parsing summary'}</p></div></div>
      <div className="source-grid">{(['subscription', 'file'] as const).map(key => {
        const source = sources[key]
        const protocols = Object.entries(source?.protocol_counts || {})
          .map(([name, count]) => name + ':' + count).join(' · ')
        return <div className="source-card" key={key}>
          <strong>{key === 'subscription' ? (language === 'zh' ? '远端订阅' : 'Subscription') : (language === 'zh' ? '本地文件' : 'Local file')}</strong>
          <span>{source ? (source.supported || 0) + ' / ' + (source.total_lines || 0) : '—'}</span>
          <small>{source ? [source.decoded_base64 ? 'Base64' : '', protocols, source.stale ? 'Last known good (stale)' : '', source.skipped ? 'Skipped: ' + source.skipped : '', source.error || ''].filter(Boolean).join(' · ') || 'OK' : '—'}</small>
        </div>
      })}</div>
    </section>
    <section className="surface">
      <div className="surface-heading"><div><h2>{language === 'zh' ? '节点运行状态' : 'Node runtime status'}</h2><p>{language === 'zh' ? '探测状态与业务运行健康分别展示' : 'Probe status and business runtime health are shown independently'}</p></div></div>
      {!nodes.length ? <p className="empty-state">{t(language, 'noNodes')}</p> : <div className="table-wrap">
        <table className="data-table proxy-data-table"><thead><tr>
          <th>{t(language, 'node')}</th><th>{t(language, 'protocol')}</th><th>{t(language, 'backend')}</th>
          <th>{t(language, 'probe')}</th><th>{t(language, 'runtime')}</th><th>{t(language, 'latency')}</th>
          <th>{t(language, 'exitIp')}</th><th>{t(language, 'sessions')}</th><th>{t(language, 'failures')}</th>
          <th>{t(language, 'cooldown')}</th><th />
        </tr></thead><tbody>{nodes.map(node => {
          const sampleCount = Number(node.business_samples || 0)
          const runtime = node.rotating
            ? t(language, 'rotating') + ' · ' + (node.gateway_success_rate == null ? '—' : Math.round(node.gateway_success_rate * 1000) / 10 + '%')
            : sampleCount ? (node.health || '—') + ' · n=' + sampleCount : t(language, 'noSamples')
          const latency = probeDetails(node, 'ipv4_probe') + ' / ' + probeDetails(node, 'ipv6_probe')
          return <tr key={node.id}>
            <td><strong>{node.name || node.proxy || node.id}</strong><small className="cell-sub">{node.id}</small></td>
            <td>{node.protocol || '—'}</td><td>{node.backend || 'native'}</td>
            <td><span className={'health-tag ' + (node.probe_status === 'healthy' ? 'ok' : node.probe_status === 'unhealthy' ? 'error' : 'warn')}>{probeLabel(node.probe_status)}</span></td>
            <td>{runtime}</td><td>{latency}</td><td>{node.exit_ip || '—'}</td>
            <td>{node.inflight ?? '—'}</td>
            <td>{node.rotating ? (node.exit_failures || 0) + ' exits' : (node.failure_count || 0) + ' · T' + (node.transport_failures || 0) + ' / C' + (node.configuration_failures || 0)}</td>
            <td>{node.rotating ? '—' : node.cooldown_sec ? node.cooldown_sec + 's' : '—'}</td>
            <td><button className="button button-small" type="button" disabled={busy} onClick={() => onAction('preflight', node.id)}>{t(language, 'preflight')}</button></td>
          </tr>
        })}</tbody></table>
      </div>}
      {nodes.some(node => node.probe_error || node.last_error) && <div className="node-errors">
        {nodes.filter(node => node.probe_error || node.last_error).map(node => <p key={node.id}><strong>{node.name || node.id}</strong> · {node.probe_error || node.last_error}</p>)}
      </div>}
    </section>
    {preflight && <section className="surface">
      <div className="surface-heading">
        <div><h2>{t(language, 'preflightDone')}</h2><p>{preflight.id}</p></div>
        <span className={'health-tag ' + (preflight.ok ? 'ok' : 'error')}>
          {preflight.ok ? t(language, 'preflightPassed') : t(language, 'preflightFailed')}
        </span>
      </div>
      <div className="preflight-results">
        {preflight.targets.map(target => <article className="preflight-target" key={target.url}>
          <strong>{target.url}</strong>
          <span className={'health-tag ' + (target.usable ? 'ok' : 'error')}>
            {target.usable ? t(language, 'usable') : t(language, 'notUsable')}
          </span>
          <small>
            {target.reachable ? t(language, 'reachable') : t(language, 'notReachable')}
            {' · HTTP '}{target.status_code || '—'}{' · '}{target.latency_ms}ms
            {target.cloudflare_block ? ' · ' + t(language, 'cloudflareBlock') : ''}
          </small>
          {target.error && <small className="preflight-error">{target.error}</small>}
        </article>)}
      </div>
    </section>}
  </div>
}

function MailboxPage({ pool, test, language, busy, dirty, onReload, onSave, onTest, onDataChange, onPathChange }: {
  pool: MailboxPool | null; test: MailboxTest | null; language: Language; busy: boolean; dirty: boolean
  onReload: () => void; onSave: () => void; onTest: () => void
  onDataChange: (value: string) => void; onPathChange: (value: string) => void
}) {
  return <div className="page-stack">
    <section className="surface mailbox-editor">
      <div className="surface-heading"><div><h2>{t(language, 'mailboxData')}</h2><p>{t(language, 'mailboxFormat')}</p></div>{dirty && <span className="dirty-count">{t(language, 'unsaved')}</span>}</div>
      <label className="config-field"><span className="field-label">{t(language, 'mailboxPath')}</span>
        <input value={pool?.path || ''} disabled={busy || !pool} onChange={event => onPathChange(event.target.value)} spellCheck={false} /><small className="muted">{language === 'zh' ? '如需编辑另一份已有文件，请先在设置中切换路径并加载。' : 'To edit another existing file, change its path in settings and load it first.'}</small></label>
      <label className="config-field mailbox-textarea"><span className="field-label">{t(language, 'mailboxData')}</span>
        <textarea value={pool?.data || ''} disabled={busy || !pool} onChange={event => onDataChange(event.target.value)} spellCheck={false} autoComplete="off" /></label>
      <div className="mailbox-actions"><div className="toolbar-actions">
        <button className="button button-quiet" type="button" disabled={busy} onClick={onReload}>{t(language, 'loadPool')}</button>
        <button className="button button-quiet" type="button" disabled={busy || !pool} onClick={onTest}>{busy ? t(language, 'checking') : t(language, 'testPool')}</button>
      </div><button className="button button-primary" type="button" disabled={busy || !pool || !pool.data.trim()} onClick={onSave}>{busy ? t(language, 'saving') : t(language, 'savePool')}</button></div>
    </section>
    <section className="metric-grid mailbox-metrics">
      <Metric label={t(language, 'count')} value={pool?.count || 0} />
      <Metric label={t(language, 'invalid')} value={pool?.invalid || 0} tone={pool?.invalid ? 'tone-bad' : ''} />
      <Metric label={t(language, 'duplicates')} value={pool?.duplicates.length || 0} tone={pool?.duplicates.length ? 'tone-warn' : ''} />
      {test && <Metric label={t(language, 'healthyMail')} value={test.healthy} tone="tone-good" />}
      {test && <Metric label={t(language, 'unhealthyMail')} value={test.unhealthy} tone={test.unhealthy ? 'tone-bad' : ''} />}
    </section>
    {pool?.duplicates.length ? <section className="surface"><div className="surface-heading"><h2>{t(language, 'duplicates')}</h2></div><p className="muted">{pool.duplicates.join(' · ')}</p></section> : null}
    {test && <section className="surface"><div className="surface-heading"><div><h2>{t(language, 'testResults')}</h2><p>{test.healthy}/{test.count} · IMAP {test.imap} · Graph {test.graph}</p></div></div>
      <div className="mail-test-list">{test.results.map(item => <article className="mail-test-row" key={item.email + ':' + item.mode}>
        <div><strong>{item.email}</strong><small>{item.mode.toUpperCase()}</small></div>
        <span className={'health-tag ' + (item.usable ? 'ok' : 'error')}>{item.usable ? t(language, 'usable') : t(language, 'notUsable')}</span>
        <div className="mail-channel"><strong>{t(language, 'imap')}</strong><span>{item.imap?.ok ? 'OK' : item.imap?.error || '—'}</span></div>
        <div className="mail-channel"><strong>{t(language, 'graph')}</strong><span>{item.graph?.ok ? 'OK' : item.graph?.error || '—'}</span></div>
      </article>)}</div>
    </section>}
  </div>
}

function ConsolePage({ logs, language, onClear, onCopy }: {
  logs: LogEntry[]; language: Language; onClear: () => void; onCopy: (entries: LogEntry[]) => void
}) {
  const [query, setQuery] = useState('')
  const [manualCopy, setManualCopy] = useState(false)
  const copyText = useRef<HTMLTextAreaElement>(null)
  const terminalRef = useRef<HTMLDivElement>(null)
  const followLogs = useRef(true)
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return needle ? logs.filter(entry => entry.line.toLowerCase().includes(needle)) : logs
  }, [logs, query])
  const lastVisibleSeq = filtered[filtered.length - 1]?.seq
  useEffect(() => {
    const terminal = terminalRef.current
    if (terminal && followLogs.current) terminal.scrollTop = terminal.scrollHeight
  }, [lastVisibleSeq])
  return <section className="surface console-surface">
    <div className="console-toolbar">
      <SearchField value={query} onChange={setQuery} label={t(language, 'searchLogs')} />
      <div className="toolbar-actions">
        <button className="button button-quiet" type="button" onClick={() => { if (navigator.clipboard?.writeText) onCopy(filtered); else setManualCopy(true) }}>{t(language, 'copyLogs')}</button>
        <button className="button button-quiet" type="button" onClick={onClear}>{t(language, 'clearLogs')}</button>
      </div>
    </div>
    {manualCopy && <div className="manual-copy"><label>{language === 'zh' ? '手动复制日志' : 'Copy logs manually'}<textarea ref={copyText} readOnly value={filtered.map(entry => entry.line).join('\n')} /></label><button type="button" className="button button-quiet" onClick={() => copyText.current?.select()}>{language === 'zh' ? '全选' : 'Select all'}</button><button type="button" className="button button-quiet" onClick={() => setManualCopy(false)}>{language === 'zh' ? '关闭' : 'Close'}</button></div>}
    <div className="terminal" ref={terminalRef} onScroll={() => {
      const terminal = terminalRef.current
      if (terminal) followLogs.current = terminal.scrollHeight - terminal.scrollTop - terminal.clientHeight < 100
    }}>
      {filtered.length ? filtered.map(entry => {
        const tone = entry.line.includes('[!]') ? 'log-error' : entry.line.toLowerCase().includes('warn') ? 'log-warn' : entry.line.includes('[+]') ? 'log-good' : ''
        return <div className={'terminal-line ' + tone} key={entry.seq}><span className="terminal-seq">{String(entry.seq).padStart(5, '0')}</span><span>{entry.line}</span></div>
      }) : <div className="terminal-empty">{logs.length ? t(language, 'noActivity') : t(language, 'noLogs')}</div>}
    </div>
    <div className="terminal-footer"><span>{filtered.length} / {logs.length} {t(language, 'logs')}</span><span>{language === 'zh' ? '实时日志' : 'Live logs'}</span></div>
  </section>
}

export function App() {
  const [language, setLanguage] = useState<Language>(() => localStorage.getItem('grok_register_lang') === 'en' ? 'en' : 'zh')
  const [auth, setAuth] = useState<AuthStatus | null>(null)
  const [authBusy, setAuthBusy] = useState(false)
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

  if (!auth.authenticated) {
    return <LoginPage
      language={language}
      onLanguageChange={setLanguage}
      onSubmit={(username, password) => void signIn(username, password)}
      busy={authBusy}
      error={authError}
    />
  }

  return <Workspace auth={auth} language={language} setLanguage={setLanguage} onSignOut={signOut} authBusy={authBusy} />
}

function Workspace({ auth, language, setLanguage, onSignOut, authBusy }: {
  auth: AuthStatus; language: Language; setLanguage: (language: Language) => void
  onSignOut: () => Promise<void>; authBusy: boolean
}) {
  const [page, setPage] = useState<Page>('overview')
  const [config, setConfig] = useState<Config>({})
  const [configLoaded, setConfigLoaded] = useState(false)
  const [configLoading, setConfigLoading] = useState(false)
  const [dirty, setDirty] = useState<Set<string>>(new Set())
  const [status, setStatus] = useState<TaskStatus>(initialStatus)
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [health, setHealth] = useState<HealthReport | null>(null)
  const [proxy, setProxy] = useState<ProxySnapshot | null>(null)
  const [proxyPreflight, setProxyPreflight] = useState<ProxyPreflightResult | null>(null)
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
  const [statusConnected, setStatusConnected] = useState<boolean | null>(null)
  const [logsConnected, setLogsConnected] = useState<boolean | null>(null)
  const pollingStatus = useRef(false)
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
    try {
      const data = await api<StatusResponse>('/api/status')
      setStatusConnected(true)
      setStatus({
        running: data.running, target: data.target, success: data.success, fail: data.fail,
        pending: data.pending, uncertain: data.uncertain, warnings: data.warnings,
        cancelled: data.cancelled, error: data.error, maintenance: data.maintenance,
        started_at: data.started_at, finished_at: data.finished_at, accounts_file: data.accounts_file,
      })
    } catch {
      setStatusConnected(false)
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
      setConfig(data.config)
      setSavedMailboxPath(String(data.config.outlook_accounts_file ?? ''))
      setDirty(new Set())
      setConfigLoaded(true)
    } finally {
      if (requestVersion === configRequestVersion.current) setConfigLoading(false)
    }
  }, [])

  const refreshProxy = useCallback(async () => {
    const data = await api<ProxyResponse>('/api/proxy-pool/status')
    setProxy(data)
  }, [])

  const refreshMailbox = useCallback(async () => {
    const version = ++mailboxRequestVersion.current
    setMailboxError('')
    try {
      const data = await api<MailboxResponse>('/api/mailboxes/outlook')
      if (version !== mailboxRequestVersion.current) return
      setMailboxRecovery(null)
      if (data.load_error) {
        setMailboxRecovery(data)
        setMailboxError(data.load_error)
        return
      }
      setMailbox(data)
      setMailboxDirty(false)
      setMailboxTest(null)
    } catch (error) {
      if (version !== mailboxRequestVersion.current) return
      setMailboxError(errorMessage(error))
      throw error
    }
  }, [])

  useEffect(() => {
    void refreshConfig().catch(error => setNotice({ text: errorMessage(error), error: true }))
    void refreshStatus()
    void refreshLogs()
    const timer = window.setInterval(() => { void refreshStatus(); void refreshLogs() }, 1200)
    return () => window.clearInterval(timer)
  }, [refreshConfig, refreshStatus, refreshLogs])

  useEffect(() => {
    if (page !== 'proxy') return
    void refreshProxy().catch(error => setNotice({ text: errorMessage(error), error: true }))
    const timer = window.setInterval(() => { void refreshProxy().catch(() => undefined) }, 5000)
    return () => window.clearInterval(timer)
  }, [page, refreshProxy])

  useEffect(() => {
    ++mailboxRequestVersion.current
    setMailbox(null)
    setMailboxDirty(false)
    setMailboxError('')
    setMailboxRecovery(null)
    setMailboxTest(null)
  }, [savedMailboxPath])

  useEffect(() => {
    if (page !== 'mailbox' || !configLoaded || mailbox || mailboxDirty || mailboxError || saving || mailboxBusy) return
    setMailboxBusy(true)
    void refreshMailbox().catch(error => setNotice({ text: errorMessage(error), error: true }))
      .finally(() => setMailboxBusy(false))
  }, [page, configLoaded, mailbox, mailboxDirty, mailboxError, saving, mailboxBusy, savedMailboxPath, refreshMailbox])

  const signOut = async () => {
    if ((dirty.size || mailboxDirty) && !window.confirm(language === 'zh' ? '退出登录将丢弃未保存的修改，继续？' : 'Signing out discards unsaved changes. Continue?')) return
    try {
      await onSignOut()
    } catch (error) {
      setNotice({ text: errorMessage(error), error: true })
    }
  }

  const isBusy = status.running || Boolean(status.maintenance) || statusConnected !== true

  const changeConfig = (key: string, value: ConfigValue) => {
    setHealth(null)
    if (key === 'proxy' || key.startsWith('proxy_')) setProxyPreflight(null)
    setConfig(previous => ({ ...previous, [key]: value }))
    setDirty(previous => new Set(previous).add(key))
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
      setPage('settings')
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
    } catch {
      setNotice({ text: t(language, 'copyFailed'), error: true })
    }
  }

  useEffect(() => { window.scrollTo(0, 0) }, [page])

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
      <div className="brand-lockup"><BrandSymbol /><div><strong>{t(language, 'product')}</strong><small>{t(language, 'subtitle')}</small></div></div>
      <div className="sidebar-rule" />
      <span className="nav-caption">{language === 'zh' ? '工作区' : 'WORKSPACE'}</span>
      <nav className="side-nav" aria-label={language === 'zh' ? '主导航' : 'Primary navigation'}>
        {(Object.keys(pageMeta) as Page[]).map(key => <button className={'nav-item' + (page === key ? ' active' : '')} type="button" key={key} aria-current={page === key ? 'page' : undefined} onClick={() => setPage(key)}>
          <span className="nav-mark">{pageMeta[key].mark}</span><span>{t(language, pageMeta[key].label)}</span>{page === key && <span className="nav-current" />}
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
          <ThemePicker language={language} />
          {auth.enabled && <button className="button button-quiet logout-button" type="button" disabled={authBusy} onClick={() => void signOut()}>{t(language, 'logout')}</button>}
          <a className="repo-link" href="https://github.com/AaronL725/grok-register" target="_blank" rel="noreferrer">GitHub <Icon name="external" /></a>
        </div>
      </header>

      <div className="page-heading">
        <div><span className="eyebrow">GROK REGISTER / {pageInfo.mark}</span><h1>{t(language, pageInfo.title)}</h1><p>{t(language, pageInfo.description)}</p></div>
        <div className="global-actions">
          <button className="button button-quiet" type="button" onClick={() => runHealthCheck(false)} disabled={isBusy || healthBusy || saving}>{healthBusy ? t(language, 'checking') : t(language, 'staticCheck')}</button>
          <button className="button button-quiet" type="button" onClick={() => runHealthCheck(true)} disabled={isBusy || healthBusy || saving}>{t(language, 'onlineCheck')}</button>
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
        {page === 'overview' && <OverviewPage status={status} logs={logs} health={health} language={language} onNavigate={setPage} />}
        {page === 'settings' && <SettingsPage config={config} dirty={dirty} language={language} disabled={isBusy || saving || configLoading || !configLoaded || mailboxBusy} saving={saving}
          loading={configLoading} loaded={configLoaded}
          onChange={changeConfig} onSave={() => void saveConfig()}
          onDiscard={() => { void refreshConfig().catch(error => setNotice({ text: errorMessage(error), error: true })) }}
          onReload={() => { void refreshConfig().catch(error => setNotice({ text: errorMessage(error), error: true })) }} />}
        {page === 'proxy' && <ProxyPage snapshot={proxy} preflight={proxyPreflight} busy={proxyBusy || isBusy || saving} language={language} onAction={(action, nodeId) => void proxyAction(action, nodeId)} />}
        {page === 'mailbox' && mailboxError && <section className="surface"><p className="attempt-error">{mailboxError}</p><button className="button button-quiet" type="button" disabled={mailboxBusy || isBusy || saving} onClick={() => void mailboxAction('reload')}>{t(language, 'loadPool')}</button>{mailboxRecovery && <button className="button button-quiet" type="button" disabled={mailboxBusy || isBusy || saving} onClick={() => { setMailbox(mailboxRecovery); setMailboxDirty(true); setMailboxError(''); setMailboxRecovery(null) }}>{language === 'zh' ? '编辑替换文件（不会自动保存）' : 'Edit replacement file (not saved automatically)'}</button>}</section>}
        {page === 'mailbox' && <MailboxPage pool={mailbox} test={mailboxTest} language={language} busy={mailboxBusy || isBusy || saving || dirty.has('outlook_accounts_file')} dirty={mailboxDirty}
          onReload={() => void mailboxAction('reload')} onSave={() => void mailboxAction('save')} onTest={() => void mailboxAction('test')}
          onDataChange={value => { setMailbox(previous => previous ? { ...previous, data: value } : previous); setMailboxTest(null); setMailboxDirty(true) }}
          onPathChange={value => { setMailbox(previous => previous ? { ...previous, path: value } : previous); setMailboxTest(null); setMailboxDirty(true) }} />}
        {page === 'console' && <ConsolePage logs={logs} language={language} onClear={() => void clearLogs()} onCopy={entries => void copyLogs(entries)} />}
        {page === 'accounts' && <AccountsPage language={language} busy={isBusy || saving} onNotice={notify} />}
        {page === 'history' && <HistoryPage language={language} onNotice={notify} />}
      </div>

      <footer className="page-footer"><span>{t(language, 'localOnly')}</span><span>{statusText}{status.error ? ' · ' + status.error : ''}</span></footer>
    </main>
  </div>
}
