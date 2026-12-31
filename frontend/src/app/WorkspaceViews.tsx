import { useEffect, useMemo, useRef, useState } from 'react'
import type { HealthReport, LogEntry, TaskStatus } from '../lib/api'
import type { Language } from './configFields'
import { Icon, Metric, SearchField } from './ui'
import { t, type Page } from './workspaceCopy'

export function taskStatusLabel(status: TaskStatus, language: Language): string {
  if (status.running) return t(language, 'running')
  if (status.maintenance) return t(language, 'maintenance')
  return status.cancelled ? t(language, 'stopped') : t(language, 'idle')
}

export function StatusBadge({ status, language }: { status: TaskStatus; language: Language }) {
  const label = taskStatusLabel(status, language)
  return <span className={'status-badge ' + (status.running ? 'is-running' : status.maintenance ? 'is-maintenance' : '')}>
    <span className="status-dot" />{label}
  </span>
}

export function OverviewPage({ status, statusText, logs, health, language, checkDisabled, onCheck, onNavigate }: {
  status: TaskStatus; statusText: string; logs: LogEntry[]; health: HealthReport | null
  language: Language; checkDisabled: boolean; onCheck: () => void; onNavigate: (page: Page) => void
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
    <aside className="sponsor-section" aria-label={language === 'zh' ? '项目赞助' : 'Project sponsors'}>
      <span className="sponsor-label">{language === 'zh' ? '项目赞助' : 'Project sponsors'}</span>
      <a className="sponsor-banner" href="https://www.adspower.net/share/ZD0o6F" target="_blank" rel="sponsored noopener noreferrer">
        <img src={new URL('../assets/adspower-banner.jpg', import.meta.url).href} width={2048} height={240} alt={language === 'zh' ? 'AdsPower 赞助广告（在新标签页打开）' : 'AdsPower sponsor (opens in a new tab)'} />
      </a>
      <a className="sponsor-banner" href="https://vmcardio.com/zh/register?code=OPLFY8E5WC" target="_blank" rel="sponsored noopener noreferrer">
        <img src={new URL('../assets/vmcard-banner.png', import.meta.url).href} width={2048} height={240} alt={language === 'zh' ? 'VMcard 赞助广告（在新标签页打开）' : 'VMcard sponsor (opens in a new tab)'} />
      </a>
    </aside>
    <div className="content-grid">
      <section className="surface progress-surface">
        <div className="surface-heading"><div><h2>{t(language, 'progress')}</h2><p>{t(language, 'quickActions')}</p></div><strong className="progress-percent">{Math.round(percent)}%</strong></div>
        <div className="progress-track" role="progressbar" aria-label={t(language, 'progress')} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(percent)}><span style={{ width: percent + '%' }} /></div>
        <div className="progress-foot"><span>{completed} / {status.target || 0}</span><span>{statusText}</span></div>
        <div className="shortcut-grid">
          {actions.map(action => <button className="shortcut-card" key={action.page} type="button" onClick={() => onNavigate(action.page)}>
            <span className="shortcut-mark"><Icon name={action.page} /></span><strong>{action.title}</strong><small>{action.description}</small><span className="shortcut-arrow"><Icon name="external" /></span>
          </button>)}
        </div>
      </section>
      <section className="surface health-surface">
        <div className="surface-heading"><div><h2>{t(language, 'systemHealth')}</h2><p>{t(language, 'healthSummary')}</p></div><span className={'health-indicator ' + (health ? (health.ready ? 'good' : 'warn') : '')} /></div>
        {!health ? <div className="health-empty"><p className="empty-state">{t(language, 'healthNone')}</p><button className="button button-quiet" type="button" disabled={checkDisabled} onClick={onCheck}>{language === 'zh' ? '运行静态检查' : 'Run static check'}</button></div> : <>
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

  </div>
}

export function ConsolePage({ active = true, logs, language, onClear, onCopy }: {
  active?: boolean; logs: LogEntry[]; language: Language; onClear: () => void; onCopy: (entries: LogEntry[]) => Promise<boolean>
}) {
  const [query, setQuery] = useState('')
  const [manualCopy, setManualCopy] = useState(false)
  const copyText = useRef<HTMLTextAreaElement>(null)
  const terminalRef = useRef<HTMLDivElement>(null)
  const [following, setFollowing] = useState(true)
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return needle ? logs.filter(entry => entry.line.toLowerCase().includes(needle)) : logs
  }, [logs, query])
  const lastVisibleSeq = filtered[filtered.length - 1]?.seq
  useEffect(() => {
    const terminal = terminalRef.current
    if (terminal && active && following) terminal.scrollTop = terminal.scrollHeight
  }, [active, following, lastVisibleSeq])
  return <section className="surface console-surface">
    <div className="console-toolbar">
      <SearchField value={query} onChange={setQuery} label={t(language, 'searchLogs')} />
      <div className="toolbar-actions">
        <button className="button button-quiet" type="button" onClick={() => { void onCopy(filtered).then(ok => { if (!ok) setManualCopy(true) }) }}>{t(language, 'copyLogs')}</button>
        <button className="button button-quiet" type="button" onClick={onClear}>{t(language, 'clearLogs')}</button>
        {!following && <button className="button button-primary" type="button" onClick={() => {
          setFollowing(true)
          if (terminalRef.current) terminalRef.current.scrollTop = terminalRef.current.scrollHeight
        }}>{language === 'zh' ? '返回最新' : 'Jump to latest'}</button>}
      </div>
    </div>
    {manualCopy && <div className="manual-copy"><label>{language === 'zh' ? '手动复制日志' : 'Copy logs manually'}<textarea ref={copyText} readOnly value={filtered.map(entry => entry.line).join('\n')} /></label><button type="button" className="button button-quiet" onClick={() => copyText.current?.select()}>{language === 'zh' ? '全选' : 'Select all'}</button><button type="button" className="button button-quiet" onClick={() => setManualCopy(false)}>{language === 'zh' ? '关闭' : 'Close'}</button></div>}
    <div className="terminal" tabIndex={0} role="region" aria-label={t(language, 'logs')} ref={terminalRef} onScroll={() => {
      const terminal = terminalRef.current
      if (terminal) setFollowing(terminal.scrollHeight - terminal.scrollTop - terminal.clientHeight < 100)
    }}>
      {filtered.length ? filtered.map(entry => {
        const tone = entry.line.includes('[!]') ? 'log-error' : entry.line.toLowerCase().includes('warn') ? 'log-warn' : entry.line.includes('[+]') ? 'log-good' : ''
        return <div className={'terminal-line ' + tone} key={entry.seq}><span className="terminal-seq">{String(entry.seq).padStart(5, '0')}</span><span>{entry.line}</span></div>
      }) : <div className="terminal-empty">{logs.length ? (language === 'zh' ? '没有匹配的日志' : 'No matching log messages') : t(language, 'noLogs')}</div>}
    </div>
    <div className="terminal-footer"><span>{filtered.length} / {logs.length} {t(language, 'logs')}{logs.length >= 2000 && (language === 'zh' ? ' · 最近 2000 条' : ' · last 2,000 kept')}</span><span>{language === 'zh' ? '实时日志' : 'Live logs'}</span></div>
  </section>
}

