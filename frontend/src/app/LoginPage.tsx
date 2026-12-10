import { useState, type FormEvent } from 'react'

import type { Language } from './configFields'
import { BrandSymbol, ThemePicker, useAppearance } from './ui'

export function LoginPage({ language, onLanguageChange, onSubmit, busy, error, appearance }: {
  appearance: ReturnType<typeof useAppearance>
  language: Language
  onLanguageChange: (language: Language) => void
  onSubmit: (username: string, password: string) => void
  busy: boolean
  error: string
}) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const zh = language === 'zh'

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (busy) return
    onSubmit(username.trim(), password)
  }

  return <main className="login-shell">
    <section className="login-card">
      <div className="login-heading">
        <div className="brand-lockup login-brand">
          <BrandSymbol />
          <div><strong>GROK REGISTER</strong><small>{zh ? '安全控制台' : 'Secure control plane'}</small></div>
        </div>
        <div className="language-switch" aria-label={zh ? '语言' : 'Language'}>
          <button type="button" aria-pressed={language === 'zh'} aria-label="中文" className={language === 'zh' ? 'active' : ''} onClick={() => onLanguageChange('zh')}>中</button>
          <button type="button" aria-pressed={language === 'en'} aria-label="English" className={language === 'en' ? 'active' : ''} onClick={() => onLanguageChange('en')}>EN</button>
        </div>
      </div>
      <div className="login-appearance"><ThemePicker language={language} {...appearance} /></div>
      <span className="eyebrow">{zh ? '安全工作区' : 'Secure workspace'}</span>
      <h1>{zh ? '登录控制台' : 'Sign in to workspace'}</h1>
      <p className="login-description">
        {zh
          ? '此工作区已启用访问控制。登录后才能查看配置、账号和任务数据。'
          : 'This workspace is access-controlled. Sign in to view configuration, accounts, and job data.'}
      </p>
      <form className="login-form" onSubmit={submit}>
        <label className="login-field">
          <span>{zh ? '用户名' : 'Username'}</span>
          <input
            value={username}
            onChange={event => setUsername(event.target.value)}
            autoComplete="username"
            spellCheck={false}
            disabled={busy}
            autoFocus
          />
        </label>
        <label className="login-field">
          <span>{zh ? '密码' : 'Password'}</span>
          <input
            type="password"
            value={password}
            onChange={event => setPassword(event.target.value)}
            autoComplete="current-password"
            disabled={busy}
          />
        </label>
        {error && <p className="login-error" role="alert" aria-live="polite">{error}</p>}
        <button className="button button-primary login-submit" type="submit" disabled={busy || !username.trim() || !password}>
          {busy ? (zh ? '正在登录…' : 'Signing in…') : (zh ? '登录' : 'Sign in')}
        </button>
      </form>
      <p className="login-footnote">
        {zh ? '会话使用 HttpOnly Cookie，退出后立即失效。' : 'Sessions use an HttpOnly cookie and expire on sign out.'}
      </p>
    </section>
  </main>
}
