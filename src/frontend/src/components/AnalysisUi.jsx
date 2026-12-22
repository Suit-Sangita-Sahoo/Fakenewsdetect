import { useState } from 'react'
import { motion } from 'framer-motion'
import { Icon } from './Icon.jsx'

const verdictMeta = {
  True: { icon: 'checkCircle', className: 'verdict-true' },
  False: { icon: 'xCircle', className: 'verdict-false' },
  Misleading: { icon: 'warning', className: 'verdict-misleading' },
  Unverified: { icon: 'helpCircle', className: 'verdict-unverified' },
}

export function VerdictBadge({ verdict }) {
  const meta = verdictMeta[verdict] || verdictMeta.Unverified
  return <span className={`verdict-pill ${meta.className}`}><Icon name={meta.icon} size={16} />{verdict || 'Unverified'}</span>
}

export function ScoreGauge({ score, size = 174 }) {
  const stroke = 9
  const radius = (size - stroke) / 2
  const circumference = 2 * Math.PI * radius
  const value = score == null ? 0 : Math.max(0, Math.min(100, score))
  return <div className="score-gauge" role="img" aria-label={score == null ? 'Not enough evidence for a credibility score' : `Credibility score ${value} out of 100`} style={{ width: size, height: size }}>
    <svg viewBox={`0 0 ${size} ${size}`} aria-hidden="true"><circle className="gauge-track" cx={size / 2} cy={size / 2} r={radius} fill="none" strokeWidth={stroke} /><motion.circle className="gauge-value" cx={size / 2} cy={size / 2} r={radius} fill="none" strokeWidth={stroke} strokeLinecap="round" transform={`rotate(-90 ${size / 2} ${size / 2})`} strokeDasharray={circumference} initial={{ strokeDashoffset: circumference }} animate={{ strokeDashoffset: circumference * (1 - value / 100) }} transition={{ duration: 1.1, ease: [.2, .7, .2, 1] }} /></svg>
    <div className="gauge-center"><strong>{score == null ? '—' : value}</strong><span>{score == null ? 'not enough' : 'out of 100'}</span></div>
  </div>
}

export function HighlightText({ text, flags }) {
  if (!text) return <p className="original-unavailable">Your original text is only available in the session where you submitted it.</p>
  const matches = (flags || []).map((flag) => ({ flag, start: text.indexOf(flag.quote) })).filter((match) => match.start >= 0).sort((a, b) => a.start - b.start)
  const segments = []
  let cursor = 0
  for (const match of matches) {
    if (match.start < cursor) continue
    if (match.start > cursor) segments.push({ text: text.slice(cursor, match.start) })
    segments.push({ text: match.flag.quote, flag: match.flag })
    cursor = match.start + match.flag.quote.length
  }
  if (cursor < text.length) segments.push({ text: text.slice(cursor) })
  return <p className="highlighted-text">{segments.map((segment, index) => segment.flag
    ? <mark key={index} className={`flag-highlight flag-${segment.flag.type}`} tabIndex="0" data-tooltip={`${flagLabel(segment.flag.type)}: ${segment.flag.explanation}`} aria-label={`${segment.text}. ${flagLabel(segment.flag.type)}: ${segment.flag.explanation}`}>{segment.text}</mark>
    : <span key={index}>{segment.text}</span>)}</p>
}

export function flagLabel(type) {
  return ({ bias: 'Potential bias', clickbait: 'Clickbait', emotional_manipulation: 'Emotional language', logical_fallacy: 'Possible fallacy' })[type] || 'Language signal'
}

export function ClaimCard({ claim, index }) {
  const [open, setOpen] = useState(index === 0)
  return <motion.article className="claim-card" layout>
    <button className="claim-toggle" aria-expanded={open} onClick={() => setOpen((value) => !value)}>
      <span className="claim-index">{String(index + 1).padStart(2, '0')}</span><span className="claim-title">{claim.text}</span><VerdictBadge verdict={claim.verdict} /><Icon className={`claim-chevron ${open ? 'rotated' : ''}`} name="chevron" size={18} />
    </button>
    {open && <motion.div className="claim-content" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} transition={{ duration: .22 }}>
      <div className="claim-reasoning"><div className="claim-reasoning-heading"><span>WHY THIS VERDICT</span><span className="confidence">{Math.round((claim.confidence || 0) * 100)}% confidence</span></div><p>{claim.reasoning}</p></div>
      {claim.sources?.length > 0 ? <div className="claim-sources"><div className="claim-reasoning-heading"><span>RETRIEVED SOURCES</span><span>{claim.sources.length} {claim.sources.length === 1 ? 'source' : 'sources'}</span></div>{claim.sources.map((source, sourceIndex) => <a key={`${source.url}-${sourceIndex}`} className="source-link" href={safeExternalUrl(source.url)} target="_blank" rel="noopener noreferrer"><span className="source-icon"><Icon name="doc" size={16} /></span><span className="source-copy"><strong>{source.title}</strong><small>{safeHost(source.url)}</small></span><Icon name="external" size={15} /></a>)}</div> : <div className="no-sources"><Icon name="search" size={16} /><span>No matching sources were found for this claim.</span></div>}
    </motion.div>}
  </motion.article>
}

export function safeHost(url) {
  try { return new URL(url).hostname } catch { return url }
}

function safeExternalUrl(url) {
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? parsed.href : '#'
  } catch { return '#' }
}

export function Skeleton({ lines = 3 }) {
  return <div className="skeleton-card" aria-label="Loading content" role="status"><span className="sr-only">Loading…</span><i className="skeleton-title" />{Array.from({ length: lines }, (_, index) => <i key={index} className="skeleton-line" />)}</div>
}

export function EmptyState({ icon = 'doc', title, detail, action }) {
  return <div className="empty-state"><span className="empty-icon"><Icon name={icon} size={22} /></span><h3>{title}</h3><p>{detail}</p>{action}</div>
}
