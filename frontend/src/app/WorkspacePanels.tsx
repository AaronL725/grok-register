import type { MailboxPool, MailboxTest, ProxyNode, ProxyPreflightResult, ProxySnapshot } from '../lib/api'
import type { Language } from './configFields'
import { Metric } from './ui'
import { t } from './workspaceCopy'

export function ProxyPage({ snapshot, preflight, readError, busy, language, onAction }: {
  snapshot: ProxySnapshot | null; preflight: ProxyPreflightResult | null; readError: string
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
    <div className="section-toolbar"><div><span className="eyebrow">{language === 'zh' ? '网络 / 探测' : 'NETWORK / PROBES'}</span><p className="muted">{language === 'zh' ? (snapshot?.mode === 'direct' ? '直连' : snapshot?.mode === 'proxy' ? '代理模式' : snapshot?.mode || '—') : snapshot?.mode || '—'} · {nodes.length} {language === 'zh' ? '个节点' : 'nodes'}</p></div>
      <div className="toolbar-actions">
        <button className="button button-quiet" type="button" disabled={busy} onClick={() => onAction('reload')}>{t(language, 'reload')}</button>
        <button className="button button-primary" type="button" disabled={busy} onClick={() => onAction('test')}>{busy ? t(language, 'checking') : t(language, 'test')}</button>
      </div>
    </div>
    {readError && <p className="attempt-error" role="alert">{language === 'zh' ? '代理数据未更新：' : 'Proxy data not updated: '}{readError}</p>}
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
          <small>{source ? [source.decoded_base64 ? 'Base64' : '', protocols, source.stale ? (language === 'zh' ? '使用上次有效结果（已过期）' : 'Last known good (stale)') : '', source.skipped ? (language === 'zh' ? '已跳过：' : 'Skipped: ') + source.skipped : '', source.error || ''].filter(Boolean).join(' · ') || 'OK' : '—'}</small>
        </div>
      })}</div>
    </section>
    <section className="surface">
      <div className="surface-heading"><div><h2>{language === 'zh' ? '节点运行状态' : 'Node runtime status'}</h2><p>{language === 'zh' ? '探测状态与业务运行健康分别展示' : 'Probe status and business runtime health are shown independently'}</p></div></div>
      {!nodes.length ? <p className="empty-state">{!snapshot && !readError ? t(language, 'loading') : readError ? (language === 'zh' ? '无法获取节点数据' : 'Unable to load node data') : t(language, 'noNodes')}</p> : <div className="table-wrap" tabIndex={0} role="region" aria-label={language === 'zh' ? '代理节点列表' : 'Proxy nodes'}>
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

export function MailboxPage({ pool, test, language, operation, busy, dirty, onReload, onSave, onTest, onDataChange, onPathChange }: {
  pool: MailboxPool | null; test: MailboxTest | null; language: Language; busy: boolean; dirty: boolean
  operation: 'reload' | 'save' | 'test' | null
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
        <button className="button button-quiet" type="button" disabled={busy || !pool} onClick={onTest}>{operation === 'test' ? t(language, 'checking') : t(language, 'testPool')}</button>
      </div><button className="button button-primary" type="button" disabled={busy || !pool || !pool.data.trim()} onClick={onSave}>{operation === 'save' ? t(language, 'saving') : t(language, 'savePool')}</button></div>
    </section>
    {dirty && <p className="muted" role="status">{language === 'zh' ? '以下统计来自上次保存/加载的文件，不包含当前未保存的修改。' : 'Counts below reflect the last loaded/saved file, not the unsaved draft.'}</p>}
    <section className="metric-grid mailbox-metrics">
      {pool ? <>
        <Metric label={t(language, 'count')} value={pool.count} />
        <Metric label={t(language, 'invalid')} value={pool.invalid} tone={pool.invalid ? 'tone-bad' : ''} />
        <Metric label={t(language, 'duplicates')} value={pool.duplicates.length} tone={pool.duplicates.length ? 'tone-warn' : ''} />
      </> : <p className="empty-state" role="status">{operation === 'reload' ? t(language, 'loading') : language === 'zh' ? '尚未加载文件数据' : 'File data is not loaded'}</p>}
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

