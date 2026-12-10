import { useLayoutEffect, useState } from 'react'
import type { Language } from './configFields'

type Theme = 'system' | 'light' | 'dark'

export function BrandSymbol() {
  return <img className="brand-symbol" src="/favicon.svg" alt="" width={42} height={42} />
}

export function Icon({ name }: { name: 'search' | 'external' | 'close' | 'menu' }) {
  return <svg className="ui-icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {name === 'search' ? <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></>
      : name === 'external' ? <path d="M6 18 18 6M8 6h10v10" />
      : name === 'menu' ? <path d="M4 6h16M4 12h16M4 18h16" />
      : <path d="m6 6 12 12M18 6 6 18" />}
  </svg>
}

export function SearchField({ value, onChange, label }: {
  value: string; onChange: (value: string) => void; label: string
}) {
  return <label className="search-box"><Icon name="search" /><input type="search" aria-label={label} placeholder={label} value={value} onChange={event => onChange(event.target.value)} /></label>
}

export function useAppearance() {
  const [theme, setTheme] = useState<Theme>(() => {
    const saved = localStorage.getItem('grok_register_theme')
    return saved === 'light' || saved === 'dark' ? saved : 'system'
  })
  useLayoutEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)')
    const apply = () => {
      const effective = theme === 'system' ? (media.matches ? 'dark' : 'light') : theme
      document.documentElement.dataset.theme = effective
      document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]').forEach(meta => {
        meta.content = effective === 'dark' ? '#10131d' : '#f1f4f9'
      })
    }
    apply()
    localStorage.setItem('grok_register_theme', theme)
    media.addEventListener('change', apply)
    return () => media.removeEventListener('change', apply)
  }, [theme])
  return { theme, setTheme }
}

export function ThemePicker({ language, theme, setTheme }: { language: Language } & ReturnType<typeof useAppearance>) {
  const zh = language === 'zh'
  return <select className="theme-picker" aria-label={zh ? '外观主题' : 'Appearance'} value={theme} onChange={event => setTheme(event.target.value as Theme)}>
    <option value="system">{zh ? '跟随系统' : 'System'}</option>
    <option value="light">{zh ? '浅色' : 'Light'}</option>
    <option value="dark">{zh ? '深色' : 'Dark'}</option>
  </select>
}

export function Metric({ label, value, tone = '' }: { label: string; value: number; tone?: string }) {
  return <article className="metric-card">
    <span className="metric-label">{label}</span>
    <strong className={'metric-value ' + tone}>{value.toLocaleString()}</strong>
  </article>
}

