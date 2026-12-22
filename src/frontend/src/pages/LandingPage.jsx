import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Brand, ThemeToggle } from '../components/AppShell.jsx'
import { Icon } from '../components/Icon.jsx'

const steps = [
  { n: '01', title: 'Bring the claim', text: 'Paste an article, post, or message that you want to understand.', icon: 'doc' },
  { n: '02', title: 'Follow the evidence', text: 'We check factual claims against fact-checks and reference sources.', icon: 'search' },
  { n: '03', title: 'See the full picture', text: 'Get a clear verdict, language signals, and links you can inspect.', icon: 'chart' },
]

const features = [
  { icon: 'shield', title: 'Evidence over instinct', text: 'Every verdict comes with sources, context, and room for uncertainty.' },
  { icon: 'spark', title: 'See how it’s framed', text: 'Spot language patterns that can add pressure, bias, or drama.' },
  { icon: 'clock', title: 'Your research, together', text: 'Return to previous checks and keep useful sources close.' },
]

function PreviewCard() {
  return <motion.div className="hero-preview" initial={{ opacity: 0, y: 22, rotate: 1.5 }} animate={{ opacity: 1, y: 0, rotate: 0 }} transition={{ duration: .72, delay: .22, ease: [.2, .8, .2, 1] }}>
    <div className="preview-glow" />
    <div className="preview-top"><div><span className="eyebrow">ILLUSTRATIVE PREVIEW</span><h3>Here’s what you’ll see</h3></div><span className="preview-dots"><i /><i /><i /></span></div>
    <div className="preview-score-row"><div className="mini-gauge"><span>78</span></div><div><div className="preview-label">Some evidence found</div><p>2 claims checked · 3 sources</p></div></div>
    <div className="preview-divider" />
    <div className="preview-claim"><span className="verdict-pill verdict-true"><Icon name="checkCircle" size={15} /> True</span><p>“The report was published in 2023.”</p><span className="preview-source"><Icon name="doc" size={13} /> Source verified</span></div>
    <div className="preview-claim preview-claim-muted"><span className="verdict-pill verdict-unverified"><Icon name="helpCircle" size={15} /> Unverified</span><p>“This is the largest change in history.”</p><span className="preview-source"><Icon name="search" size={13} /> No matching evidence</span></div>
    <div className="preview-footer"><span><span className="live-dot" /> Example layout · sample content</span><span>Private by default</span></div>
  </motion.div>
}

export function LandingPage({ theme, onToggle }) {
  return <div className="landing-page">
    <div className="landing-ambient" aria-hidden="true"><div className="ambient-orb orb-one" /><div className="ambient-orb orb-two" /><div className="ambient-grid" /></div>
    <header className="landing-nav container-wide"><Brand /><nav className="landing-links" aria-label="Page navigation"><a href="#how-it-works">How it works</a><a href="#features">What you get</a></nav><div className="landing-nav-actions"><ThemeToggle theme={theme} onToggle={onToggle} /><Link className="nav-login" to="/login">Log in</Link><Link className="button button-small button-primary" to="/signup">Get started <Icon name="arrow" size={16} /></Link></div></header>
    <main>
      <section className="hero-section container-wide">
        <motion.div className="hero-copy" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .55 }}>
          <div className="hero-badge"><span className="badge-spark"><Icon name="spark" size={14} /></span> A clearer way to check what you read</div>
          <h1>Pause the scroll.<br /><span className="gradient-text">Check the claim.</span></h1>
          <p className="hero-lede">Make sense of the stories moving fast. ClearSignal finds the checkable claims, follows the evidence, and shows you what’s still uncertain.</p>
          <div className="hero-actions"><Link to="/signup" className="button button-primary button-large">Start a free check <Icon name="arrow" size={18} /></Link><a href="#how-it-works" className="text-link">See how it works <Icon name="arrow" size={16} /></a></div>
          <div className="hero-trust"><span className="trust-icon"><Icon name="shield" size={15} /></span><span>Private by default</span><span className="trust-separator">·</span><span>Sources you can inspect</span></div>
        </motion.div>
        <div className="hero-visual"><div className="visual-ring ring-a" /><div className="visual-ring ring-b" /><div className="visual-star star-a">✳</div><div className="visual-star star-b">✧</div><PreviewCard /></div>
      </section>

      <section className="how-section container-wide" id="how-it-works">
        <div className="section-heading"><div><span className="eyebrow">A SIMPLE PROCESS</span><h2>From “is this true?”<br /><span className="muted-heading">to “here’s what we know.”</span></h2></div><p>Keep your curiosity. Add a little context before you share.</p></div>
        <div className="steps-grid">{steps.map((step, index) => <motion.article key={step.n} className="step-card glass-card" initial={{ opacity: 0, y: 18 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, amount: .25 }} transition={{ delay: index * .1, duration: .45 }}>
          <div className="step-card-top"><span className="step-number">{step.n}</span><span className="step-icon"><Icon name={step.icon} size={20} /></span></div><h3>{step.title}</h3><p>{step.text}</p><div className="step-bottom-line" />
        </motion.article>)}</div>
      </section>

      <section className="features-section container-wide" id="features">
        <div className="features-intro"><span className="eyebrow">BUILT FOR BETTER QUESTIONS</span><h2>Clarity, with<br /><span className="gradient-text">the receipts.</span></h2><p>No mystery score without context. Explore the evidence, inspect the wording, and decide what deserves your trust.</p><Link to="/signup" className="text-link">Try it for yourself <Icon name="arrow" size={16} /></Link></div>
        <div className="feature-list">{features.map((feature, index) => <motion.div key={feature.title} className="feature-row" initial={{ opacity: 0, x: 16 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true }} transition={{ delay: index * .12 }}><span className="feature-icon"><Icon name={feature.icon} size={20} /></span><div><h3>{feature.title}</h3><p>{feature.text}</p></div><span className="feature-arrow"><Icon name="arrow" size={16} /></span></motion.div>)}</div>
      </section>

      <section className="landing-cta container-wide"><div className="cta-inner"><div className="cta-orbit" /><div className="cta-copy"><span className="eyebrow">STAY CURIOUS</span><h2>Make space for<br />a second look.</h2><p>Start with the story that made you pause.</p></div><Link className="button button-light button-large" to="/signup">Check your first claim <Icon name="arrow" size={18} /></Link></div></section>
    </main>
    <footer className="landing-footer container-wide"><Brand compact /><span>Thoughtful checks for a noisy feed.</span><span>© {new Date().getFullYear()} ClearSignal</span></footer>
  </div>
}
