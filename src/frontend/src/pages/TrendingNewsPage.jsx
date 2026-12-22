import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Icon } from '../components/Icon.jsx'
import { EmptyState, Skeleton } from '../components/AnalysisUi.jsx'
import { api } from '../lib/api.js'

const categories = [
  ['top', 'Top stories'], ['business', 'Business'], ['crime', 'Crime'], ['domestic', 'Domestic'],
  ['education', 'Education'], ['entertainment', 'Entertainment'], ['environment', 'Environment'],
  ['food', 'Food'], ['health', 'Health'], ['lifestyle', 'Lifestyle'], ['politics', 'Politics'],
  ['science', 'Science'], ['sports', 'Sports'], ['technology', 'Technology'], ['tourism', 'Tourism'], ['world', 'World'],
]

function safeNewsLink(value) {
  try {
    const url = new URL(value)
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : null
  } catch { return null }
}

export function TrendingNewsPage() {
  const [category, setCategory] = useState('top')
  const [query, setQuery] = useState('')
  const [submittedQuery, setSubmittedQuery] = useState('')
  const [articles, setArticles] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const load = useCallback(async (nextCategory, nextQuery) => {
    setLoading(true)
    setError('')
    try {
      const result = await api.news({ category: nextCategory, q: nextQuery })
      setArticles(result.articles || [])
    } catch (requestError) {
      setArticles([])
      setError(requestError.message)
    } finally { setLoading(false) }
  }, [])

  useEffect(() => { load(category, submittedQuery) }, [category, submittedQuery, load])

  function submitSearch(event) {
    event.preventDefault()
    setSubmittedQuery(query.trim())
  }

  return <div className="trending-page">
    <div className="page-heading"><div><span className="eyebrow">WHAT’S IN THE NEWS</span><h1>Trending news<span className="heading-period">.</span></h1><p>Explore related headlines, then check the claims against evidence.</p></div></div>
    <div className="news-delay-note"><Icon name="info" size={16} /><span>News may be delayed by up to 12 hours on the NewsData.io free plan.</span></div>
    <form className="news-search panel-card" onSubmit={submitSearch}>
      <label className="sr-only" htmlFor="news-query">Search news</label>
      <input id="news-query" value={query} onChange={(event) => setQuery(event.target.value)} maxLength={100} placeholder="Search topics, people, or events" />
      <button className="button button-primary button-small" type="submit"><Icon name="search" size={16} /> Search</button>
    </form>
    <div className="news-category-row" aria-label="News categories">{categories.map(([value, label]) => <button type="button" key={value} className={`news-category ${category === value ? 'active' : ''}`} aria-pressed={category === value} onClick={() => setCategory(value)}>{label}</button>)}</div>
    {loading ? <div className="news-grid" aria-live="polite"><Skeleton lines={4} /><Skeleton lines={4} /><Skeleton lines={4} /></div> : error ? <div className="news-error panel-card" role="alert"><Icon name="warning" size={18} /><div><strong>News coverage unavailable</strong><p>{error}</p><button className="button button-quiet button-small" onClick={() => load(category, submittedQuery)}>Try again</button></div></div> : articles.length === 0 ? <EmptyState icon="search" title="No matching headlines" detail="Try another search or category. News coverage is not a fact check." /> : <div className="news-grid">{articles.map((article, index) => {
      const href = safeNewsLink(article.link)
      return <article className="news-card panel-card" key={`${article.link}-${index}`}>
        <span className="news-publisher">{article.publisher}</span>
        <h2>{href ? <a href={href} target="_blank" rel="noopener noreferrer">{article.title}</a> : article.title}</h2>
        {article.published_at && <time dateTime={article.published_at}>{new Date(article.published_at).toLocaleString()}</time>}
        {article.description && <p>{article.description}</p>}
        <button type="button" className="button button-quiet button-small news-analyze" onClick={() => navigate('/analyze', { state: { prefill: `${article.title}\n\n${article.description || ''}`.trim() } })}><Icon name="spark" size={15} /> Analyze this</button>
      </article>
    })}</div>}
  </div>
}
