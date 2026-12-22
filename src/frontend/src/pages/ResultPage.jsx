import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { motion } from 'framer-motion'
import { api } from '../lib/api.js'
import { getOriginalText } from '../lib/sessionText.js'
import { Icon } from '../components/Icon.jsx'
import { ClaimCard, EmptyState, flagLabel, HighlightText, ScoreGauge, Skeleton } from '../components/AnalysisUi.jsx'

function safeNewsLink(value) {
  try {
    const url = new URL(value)
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : null
  } catch { return null }
}

export function ResultPage() {
  const { reportId } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const [report, setReport] = useState(location.state?.report || null)
  const [originalText] = useState(location.state?.originalText || getOriginalText(reportId))
  const [loading, setLoading] = useState(!location.state?.report)
  const [error, setError] = useState('')
  useEffect(() => {
    if (location.state?.report) return undefined
    let active = true
    api.report(reportId).then((value) => active && setReport(value)).catch((requestError) => active && setError(requestError.message)).finally(() => active && setLoading(false))
    return () => { active = false }
  }, [reportId, location.state])

  if (loading) return <div className="result-page"><div className="page-heading"><Skeleton lines={1} /></div><Skeleton lines={4} /></div>
  if (error || !report) return <div className="result-page"><div className="page-heading"><span className="eyebrow">REPORT UNAVAILABLE</span><h1>We couldn’t open this check.</h1><p>{error || 'This report may have been removed.'}</p><Link className="button button-primary" to="/history">Back to history</Link></div></div>

  return <div className="result-page">
    <div className="result-back-row"><button className="back-button" onClick={() => navigate(-1)}><Icon name="arrowLeft" size={16} /> Back</button><Link className="button button-quiet button-small" to="/analyze"><Icon name="plus" size={15} /> New check</Link></div>
    <div className="page-heading result-heading"><div><span className="eyebrow">YOUR CHECK · {new Date(report.created_at || Date.now()).toLocaleDateString(undefined, { month: 'long', day: 'numeric', year: 'numeric' })}</span><h1>Here’s what we found<span className="heading-period">.</span></h1><p>Read the evidence and keep the limits of this check in view.</p></div></div>
    <motion.section className="result-summary panel-card" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .35 }}>
      <div className="summary-gauge"><ScoreGauge score={report.score} size={170} /></div><div className="summary-copy"><span className="eyebrow">CREDIBILITY SNAPSHOT</span><h2>{report.label}</h2><p>{report.summary}</p><div className="summary-meta"><span><Icon name="search" size={15} /> {report.claims?.length || 0} claims checked</span><span><Icon name="doc" size={15} /> {report.claims?.reduce((sum, claim) => sum + (claim.sources?.length || 0), 0) || 0} retrieved sources</span></div></div><div className="summary-note"><Icon name="helpCircle" size={17} /><span>A score is a guide to the evidence found, not a measure of absolute truth.</span></div>
    </motion.section>
    {report.email_alert_status && (
      <div className={report.email_alert_sent ? 'clean-language' : 'news-unavailable'} role="status" style={{ marginTop: '1rem' }}>
        <Icon name={report.email_alert_sent ? 'checkCircle' : 'warning'} size={17} />
        <p style={{ margin: 0 }}>{report.email_alert_status}</p>
      </div>
    )}

    <section className="result-section"><div className="section-title-row"><div><span className="eyebrow">FACTUAL CLAIMS</span><h2>What could be checked</h2><p>Opinions and value judgments are not treated as factual claims.</p></div><span className="count-chip">{report.claims?.length || 0} {report.claims?.length === 1 ? 'claim' : 'claims'}</span></div>
      {report.claims?.length ? <div className="claims-stack">{report.claims.map((claim, index) => <ClaimCard key={`${index}-${claim.text}`} claim={claim} index={index} />)}</div> : <EmptyState icon="helpCircle" title="No checkable factual claims found" detail="This text may be mostly opinion, or it may not contain a specific claim that sources can verify." />}
    </section>

    <section className="result-section news-coverage-section"><div className="section-title-row"><div><span className="eyebrow">RELATED NEWS COVERAGE</span><h2>What publishers are reporting</h2><p>Related headlines provide context; they do not prove a claim.</p></div></div>
      {report.news_coverage_unavailable && <div className="news-unavailable" role="status"><Icon name="info" size={16} /> News coverage unavailable. Fact-check and Wikipedia evidence were still used.</div>}
      {report.news_coverage?.some((item) => item.articles?.length) ? <div className="news-coverage-list">{report.news_coverage.map((coverage, claimIndex) => coverage.articles?.length ? <div className="news-claim-group" key={`${coverage.claim_text}-${claimIndex}`}><h3>{coverage.claim_text}</h3><div className="news-grid">{coverage.articles.map((article, articleIndex) => {
        const href = safeNewsLink(article.link)
        return <article className="news-card panel-card" key={`${article.link}-${articleIndex}`}><span className="news-publisher">{article.publisher}</span><h4>{href ? <a href={href} target="_blank" rel="noopener noreferrer">{article.title}</a> : article.title}</h4>{article.published_at && <time dateTime={article.published_at}>{new Date(article.published_at).toLocaleString()}</time>}{article.description && <p>{article.description}</p>}</article>
      })}</div></div> : null)}</div> : !report.news_coverage_unavailable ? <p className="news-empty">No related news headlines were found for these claims.</p> : null}
      <p className="news-delay-footnote">NewsData.io free-plan articles may be delayed by up to 12 hours.</p>
    </section>

    <section className="result-section language-section"><div className="section-title-row"><div><span className="eyebrow">HOW IT’S FRAMED</span><h2>Language signals</h2><p>These are indicators in the wording, not proof of intent.</p></div><span className="count-chip">{report.language_flags?.length || 0} found</span></div>
      {report.language_flags?.length ? <div className="language-card panel-card"><div className="flags-list">{report.language_flags.map((flag, index) => <article className={`flag-item flag-type-${flag.type}`} key={`${flag.type}-${index}`}><span className="flag-symbol"><Icon name={flag.type === 'logical_fallacy' ? 'helpCircle' : flag.type === 'bias' ? 'chart' : 'warning'} size={17} /></span><div><span className="flag-type-label">{flagLabel(flag.type)}</span><blockquote>“{flag.quote}”</blockquote><p>{flag.explanation}</p></div></article>)}</div></div> : <div className="clean-language"><Icon name="checkCircle" size={18} /><p>No specific language signals were identified in this check.</p></div>}
    </section>

    <section className="result-section original-section"><div className="section-title-row"><div><span className="eyebrow">THE ORIGINAL TEXT</span><h2>See the wording in context</h2><p>Focus or hover on a highlighted phrase for its explanation.</p></div></div><div className="original-card panel-card"><HighlightText text={originalText} flags={report.language_flags} /></div>{!originalText && <p className="session-note"><Icon name="info" size={15} /> Reloaded reports don’t store your original text. Submit a new check to view phrase highlights in context.</p>}</section>

    <section className="tips-card panel-card"><span className="tips-icon"><Icon name="spark" size={19} /></span><div className="tips-copy"><span className="eyebrow">KEEP GOING</span><h2>Ways to verify for yourself</h2><ul>{report.tips_to_verify?.map((tip, index) => <li key={index}><span>{String(index + 1).padStart(2, '0')}</span>{tip}</li>)}</ul></div></section>
    <div className="result-footer-note"><Icon name="shield" size={16} /><span>ClearSignal can miss context or newer information. Open the sources before sharing a conclusion.</span></div>
  </div>
}
