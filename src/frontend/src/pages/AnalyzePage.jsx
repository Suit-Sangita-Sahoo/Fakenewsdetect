import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { api } from '../lib/api.js'
import { rememberOriginalText } from '../lib/sessionText.js'
import { useToast } from '../context/ToastContext.jsx'
import { Icon } from '../components/Icon.jsx'

const samples = [
  { type: 'NEWS ARTICLE', text: 'The city council approved a new housing plan on Tuesday. The project is expected to add 1,200 homes over the next five years.' },
  { type: 'VIRAL MESSAGE', text: 'Forward this to everyone: drinking lemon water every morning removes toxins and prevents seasonal flu.' },
  { type: 'SOCIAL POST', text: 'Scientists say the moon is moving closer to Earth every year, which could make tides stronger by 2030.' },
]
const stages = ['Extracting claims', 'Finding evidence', 'Checking each claim', 'Scoring credibility']

export function AnalyzePage() {
  const [text, setText] = useState('')
  const [alertEmail, setAlertEmail] = useState('')
  const [pending, setPending] = useState(false)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState('')
  const [readingImage, setReadingImage] = useState(false)
  const [imageName, setImageName] = useState('')
  const controller = useRef(null)
  const navigate = useNavigate()
  const location = useLocation()
  const toast = useToast()

  useEffect(() => {
    if (typeof location.state?.prefill === 'string') setText(location.state.prefill.slice(0, 8000))
  }, [location.key, location.state])

  useEffect(() => {
    if (!pending) return undefined
    const timer = window.setInterval(() => setProgress((value) => Math.min(value + 1, stages.length - 1)), 1600)
    return () => window.clearInterval(timer)
  }, [pending])

  async function runAnalysis(event) {
    event.preventDefault()
    setError('')
    if (text.trim().length < 30) {
      setError('Add at least 30 characters so we have enough context to check.')
      return
    }
    if (text.length > 8000) {
      setError('Keep your text under 8,000 characters.')
      return
    }
    setPending(true)
    setProgress(0)
    controller.current = new AbortController()
    try {
      const report = await api.analyze(text.trim(), controller.current.signal, alertEmail)
      setProgress(stages.length - 1)
      rememberOriginalText(report.id, text.trim())
      navigate(`/result/${report.id}`, { state: { report, originalText: text.trim() } })
      if (report.email_alert_sent) {
        toast(`Your analysis is ready. ${report.email_alert_status || 'Alert email sent.'}`)
      } else if (report.email_alert_status) {
        toast(`Analysis ready. ${report.email_alert_status}`)
      } else {
        toast('Your analysis is ready.')
      }
    } catch (requestError) {
      if (requestError.name !== 'AbortError') setError(requestError.message)
      setPending(false)
    } finally {
      controller.current = null
    }
  }

  async function uploadScreenshot(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setError('')
    if (!['image/png', 'image/jpeg'].includes(file.type)) {
      setError('Choose a PNG or JPG screenshot.')
      return
    }
    if (file.size > 4 * 1024 * 1024) {
      setError('Screenshots must be 4 MB or smaller.')
      return
    }
    setReadingImage(true)
    try {
      const result = await api.extractImageText(file)
      setText(result.text.slice(0, 8000))
      setImageName(file.name)
      toast('Screenshot text is ready to review and edit.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setReadingImage(false)
    }
  }

  return <div className="analyze-page">
    <div className="page-heading analyze-heading"><div><span className="eyebrow">A CLOSER LOOK</span><h1>What would you like to check?</h1><p>Paste a story, post, or claim. We’ll separate facts from opinions and show the evidence.</p></div><span className="privacy-chip"><Icon name="shield" size={15} /> Private session</span></div>
    <div className="analyze-layout">
      <form className="analyze-composer panel-card" onSubmit={runAnalysis}>
        <div className="composer-top"><div className="composer-title"><span className="composer-icon"><Icon name="doc" size={19} /></span><div><strong>Your source text</strong><small>Paste the full context for a more useful check</small></div></div><span className="supported-types">Article · Post · Forward</span></div>
        <label className="sr-only" htmlFor="source-text">Paste an article, post, or forwarded message</label>
        <label className="screenshot-upload">{readingImage ? 'Reading screenshot text…' : 'Upload WhatsApp screenshot'}<input type="file" accept="image/png,image/jpeg" onChange={uploadScreenshot} disabled={pending || readingImage} aria-label="Upload PNG or JPG screenshot, up to 4 MB" /></label>
        {imageName && <p className="input-note" role="status">Text from {imageName} is editable below.</p>}
        <textarea id="source-text" value={text} onChange={(event) => { setText(event.target.value); setError('') }} maxLength={8000} placeholder="Paste the text you want to understand…" aria-describedby="text-counter input-note" disabled={pending} />
        <div className="field" style={{ marginTop: '0.75rem' }}>
          <label htmlFor="alert-email" className="input-note" style={{ display: 'block', marginBottom: '0.35rem' }}>
            Fake news alert email (optional) — sends an alert if False/Misleading claims are found
          </label>
          <input
            id="alert-email"
            type="email"
            value={alertEmail}
            onChange={(event) => setAlertEmail(event.target.value)}
            placeholder="name@example.com (or leave empty to use ALERT_RECIPIENT_EMAIL)"
            disabled={pending}
            style={{ width: '100%' }}
          />
        </div>
        <div className="composer-bottom"><span id="input-note" className="input-note"><Icon name="shield" size={14} /> Your text is analyzed securely and isn’t shown publicly.</span><span className={`char-counter ${text.length > 7600 ? 'near-limit' : ''}`} id="text-counter">{text.length.toLocaleString()} <span>/ 8,000</span></span></div>
        {error && <div className="inline-error analysis-error" role="alert"><Icon name="warning" size={17} />{error}</div>}
        <div className="composer-actions"><span className="min-length-note">At least 30 characters</span><button className="button button-primary analyze-submit" disabled={pending || text.trim().length < 30}><Icon name="spark" size={17} /> Analyze this text <Icon name="arrow" size={16} /></button></div>
      </form>
      <aside className="sample-panel"><div className="sample-heading"><span className="eyebrow">NEED A STARTING POINT?</span><h2>Try a sample</h2><p>Choose one to add it to the text box.</p></div><div className="sample-list">{samples.map((sample) => <button type="button" className="sample-card" key={sample.type} onClick={() => { setText(sample.text); setError('') }} disabled={pending}><span className="sample-type">{sample.type}</span><span className="sample-copy">{sample.text}</span><span className="sample-use">Use this <Icon name="arrow" size={14} /></span></button>)}</div><div className="sample-callout"><Icon name="helpCircle" size={17} /><p>Strong checks need a claim that can be confirmed or challenged with evidence.</p></div></aside>
    </div>
    <div className="analysis-caveat"><Icon name="spark" size={16} /><p>Analysis can be incomplete. Treat verdicts as evidence-informed signals and open the sources before drawing conclusions.</p></div>
    <AnimatePresence>
      {pending && <motion.div className="progress-overlay" role="status" aria-live="polite" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}><motion.div className="progress-dialog" initial={{ y: 12, scale: .97 }} animate={{ y: 0, scale: 1 }} exit={{ y: 8, scale: .98 }}><div className="progress-orb"><span /><Icon name="spark" size={25} /></div><span className="eyebrow">WORKING THROUGH THE EVIDENCE</span><h2>Give us a moment.</h2><p>We’re checking what can be checked and keeping uncertainty visible.</p><div className="progress-steps">{stages.map((stage, index) => <div className={`progress-step ${index < progress ? 'complete' : ''} ${index === progress ? 'current' : ''}`} key={stage}><span className="progress-marker">{index < progress ? <Icon name="check" size={13} /> : index + 1}</span><span>{stage}</span>{index === progress && <span className="progress-breathe" />}</div>)}</div><button className="progress-cancel" onClick={() => { controller.current?.abort(); setPending(false); setError('Analysis cancelled.') }}>Cancel analysis</button></motion.div></motion.div>}
    </AnimatePresence>
  </div>
}
