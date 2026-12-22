import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { api } from '../lib/api.js'
import { useAuth } from '../context/AuthContext.jsx'
import { Icon } from '../components/Icon.jsx'
import { EmptyState, Skeleton } from '../components/AnalysisUi.jsx'

const verdicts = ['True', 'False', 'Misleading', 'Unverified']

function Distribution({ stats }) {
  const counts = stats?.verdict_counts || Object.fromEntries(verdicts.map((verdict) => [verdict, 0]))
  const total = Object.values(counts).reduce((sum, value) => sum + value, 0)
  return <div className="distribution-card panel-card">
    <div className="panel-heading"><div><span className="eyebrow">WHAT THE EVIDENCE SAYS</span><h2>Verdict distribution</h2></div><span className="panel-icon"><Icon name="chart" size={18} /></span></div>
    {total === 0 ? <div className="chart-empty"><div className="chart-ring-empty"><Icon name="chart" size={22} /></div><p>Your claim breakdown will show up here after your first check.</p></div> : <>
      <div className="distribution-total"><strong>{total}</strong><span>claims reviewed across your reports</span></div>
      <div className="distribution-bar" role="img" aria-label={verdicts.map((verdict) => `${counts[verdict]} ${verdict}`).join(', ')}>{verdicts.map((verdict) => counts[verdict] > 0 && <span key={verdict} className={`bar-${verdict.toLowerCase()}`} style={{ width: `${counts[verdict] / total * 100}%` }} />)}</div>
      <div className="distribution-legend">{verdicts.map((verdict) => <div key={verdict} className="legend-row"><span className={`legend-dot dot-${verdict.toLowerCase()}`} /><span>{verdict}</span><strong>{counts[verdict]}</strong></div>)}</div>
    </>}
  </div>
}

export function DashboardPage() {
  const { user } = useAuth()
  const [reports, setReports] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    Promise.all([api.reports(), api.dashboardStats()]).then(([items, summary]) => {
      if (active) { setReports(items); setStats(summary) }
    }).catch((requestError) => active && setError(requestError.message)).finally(() => active && setLoading(false))
    return () => { active = false }
  }, [])
  const claims = stats?.total_claims || 0
  const average = stats?.average_score ?? null
  const totalReports = stats?.total_reports || 0
  const cards = [{ icon: 'doc', label: 'Total checks', value: totalReports, hint: 'Saved to your workspace' }, { icon: 'search', label: 'Claims reviewed', value: claims, hint: 'Across all your checks' }, { icon: 'spark', label: 'Average score', value: average == null ? '—' : `${average}`, hint: average == null ? 'More evidence needed' : 'Out of 100' }]
  return <div className="dashboard-page">
    <div className="page-heading dashboard-heading"><div><span className="eyebrow">YOUR WORKSPACE</span><h1>Good to see you, {user?.name?.split(' ')[0] || 'there'}<span className="heading-period">.</span></h1><p>Your recent checks and evidence, all in one place.</p></div><Link className="button button-primary" to="/analyze"><Icon name="plus" size={17} /> New analysis</Link></div>
    {error && <div className="page-error" role="alert"><Icon name="warning" size={17} />{error}<button className="text-button" onClick={() => window.location.reload()}>Try again</button></div>}
    {loading ? <div className="stats-grid">{cards.map((item) => <Skeleton key={item.label} lines={1} />)}</div> : <motion.div className="stats-grid" initial="hidden" animate="show" variants={{ show: { transition: { staggerChildren: .07 } } }}>{cards.map((item) => <motion.div className="stat-card panel-card" key={item.label} variants={{ hidden: { opacity: 0, y: 12 }, show: { opacity: 1, y: 0 } }}><span className="stat-icon"><Icon name={item.icon} size={18} /></span><span className="stat-label">{item.label}</span><strong className="stat-value">{item.value}</strong><span className="stat-hint">{item.hint}</span></motion.div>)}</motion.div>}
    <div className="dashboard-content-grid"><Distribution stats={stats} />
      <section className="recent-panel panel-card"><div className="panel-heading"><div><span className="eyebrow">YOUR LATEST RESEARCH</span><h2>Recent checks</h2></div><Link to="/history" className="subtle-link">View all <Icon name="arrow" size={15} /></Link></div>
        {loading ? <div className="recent-loading"><Skeleton lines={3} /></div> : reports.length === 0 ? <EmptyState icon="spark" title="Your first check starts here" detail="Paste a story or claim and see where the evidence leads." action={<Link to="/analyze" className="button button-quiet">Start an analysis <Icon name="arrow" size={15} /></Link>} /> : <div className="recent-list">{reports.slice(0, 5).map((report) => <Link className="recent-item" to={`/result/${report.id}`} key={report.id}><span className="recent-file"><Icon name="doc" size={17} /></span><span className="recent-copy"><strong>{report.summary}</strong><small>{new Date(report.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })} · {report.claim_count || 0} claims</small></span><span className="recent-result">{report.score == null ? <span className="score-small-na">—</span> : <strong>{report.score}</strong>}<span>{report.label}</span></span><Icon className="recent-arrow" name="arrow" size={16} /></Link>)}</div>}
      </section>
    </div>
    <div className="dashboard-note"><Icon name="shield" size={16} /><p>Scores are evidence-informed signals, not a substitute for your own judgment. Open the sources and see what they say.</p></div>
  </div>
}
