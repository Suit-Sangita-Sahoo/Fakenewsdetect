import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { api } from '../lib/api.js'
import { useToast } from '../context/ToastContext.jsx'
import { EmptyState, Skeleton } from '../components/AnalysisUi.jsx'
import { Icon } from '../components/Icon.jsx'

const filters = ['All checks', 'Higher credibility', 'Mixed credibility', 'Low credibility', 'Not enough evidence']

export function HistoryPage() {
  const [reports, setReports] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('All checks')
  const [deleteId, setDeleteId] = useState(null)
  const [deleting, setDeleting] = useState(false)
  const toast = useToast()

  async function loadReports() {
    setError('')
    setLoading(true)
    try { setReports(await api.reports()) } catch (requestError) { setError(requestError.message) } finally { setLoading(false) }
  }
  useEffect(() => { loadReports() }, [])
  useEffect(() => {
    if (!deleteId) return undefined
    const handleKey = (event) => { if (event.key === 'Escape' && !deleting) setDeleteId(null) }
    window.addEventListener('keydown', handleKey)
    return () => window.removeEventListener('keydown', handleKey)
  }, [deleteId, deleting])

  const visible = useMemo(() => reports.filter((report) => {
    const matchesSearch = `${report.summary} ${report.label}`.toLowerCase().includes(search.toLowerCase())
    const matchesFilter = filter === 'All checks' || report.label === filter
    return matchesSearch && matchesFilter
  }), [reports, search, filter])

  async function confirmDelete() {
    if (!deleteId) return
    setDeleting(true)
    try {
      await api.deleteReport(deleteId)
      setReports((current) => current.filter((report) => report.id !== deleteId))
      toast('Report deleted.')
      setDeleteId(null)
    } catch (requestError) { toast(requestError.message, 'error') } finally { setDeleting(false) }
  }

  return <div className="history-page">
    <div className="page-heading"><div><span className="eyebrow">YOUR RESEARCH TRAIL</span><h1>Check history<span className="heading-period">.</span></h1><p>Every saved report, ready when you want to take another look.</p></div><Link className="button button-primary" to="/analyze"><Icon name="plus" size={17} /> New analysis</Link></div>
    <section className="history-panel panel-card">
      <div className="history-toolbar"><label className="search-field"><Icon name="search" size={17} /><span className="sr-only">Search reports</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search your checks…" /></label><label className="filter-field"><span className="sr-only">Filter reports by label</span><select value={filter} onChange={(event) => setFilter(event.target.value)}>{filters.map((item) => <option key={item}>{item}</option>)}</select><Icon name="chevron" size={15} /></label></div>
      {loading ? <div className="history-skeletons">{Array.from({ length: 4 }, (_, index) => <Skeleton key={index} lines={2} />)}</div> : error ? <div className="history-error" role="alert"><Icon name="warning" size={18} /><p>{error}</p><button className="button button-quiet" onClick={loadReports}>Retry</button></div> : visible.length === 0 ? <EmptyState icon={reports.length ? 'search' : 'clock'} title={reports.length ? 'No checks match that search' : 'Your history is clear for now'} detail={reports.length ? 'Try a different phrase or label filter.' : 'Your completed analyses will be saved here for easy reference.'} action={!reports.length && <Link to="/analyze" className="button button-quiet">Start your first check <Icon name="arrow" size={15} /></Link>} /> : <div className="history-table-wrap"><table className="history-table"><thead><tr><th scope="col">REPORT</th><th scope="col">RESULT</th><th scope="col">CLAIMS</th><th scope="col">DATE</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead><tbody>{visible.map((report, index) => <motion.tr key={report.id} initial={{ opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(index * .035, .25) }}><td><Link className="history-report-link" to={`/result/${report.id}`}><span className="history-file"><Icon name="doc" size={16} /></span><span><strong>{report.summary}</strong><small>ClearSignal report</small></span></Link></td><td><span className={`history-score ${report.score == null ? 'score-na' : ''}`}>{report.score == null ? '—' : report.score}<small>{report.label}</small></span></td><td><span className="claim-count">{report.claim_count || 0}</span></td><td><time dateTime={report.created_at}>{new Date(report.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}</time></td><td><button className="icon-button delete-report" aria-label={`Delete report: ${report.summary}`} onClick={() => setDeleteId(report.id)}><Icon name="trash" size={16} /></button></td></motion.tr>)}</tbody></table></div>}
      {!loading && !error && reports.length > 0 && <div className="history-count">Showing {visible.length} of {reports.length} saved {reports.length === 1 ? 'check' : 'checks'}</div>}
        </section>
    <AnimatePresence>{deleteId && <motion.div className="modal-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}><motion.div className="confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-title" aria-describedby="delete-copy" initial={{ opacity: 0, scale: .96, y: 8 }} animate={{ opacity: 1, scale: 1, y: 0 }} exit={{ opacity: 0, scale: .98 }}><span className="confirm-icon"><Icon name="trash" size={20} /></span><h2 id="delete-title">Delete this report?</h2><p id="delete-copy">This saved check will be removed from your history. This can’t be undone.</p><div className="confirm-actions"><button autoFocus className="button button-quiet" onClick={() => setDeleteId(null)} disabled={deleting}>Keep report</button><button className="button button-danger" onClick={confirmDelete} disabled={deleting}>{deleting ? 'Deleting…' : 'Delete report'}</button></div></motion.div></motion.div>}</AnimatePresence>
  </div>
}
