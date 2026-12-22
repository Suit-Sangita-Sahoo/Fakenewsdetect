import { useMemo, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { useAuth } from '../context/AuthContext.jsx'
import { ThemeToggle } from '../components/AppShell.jsx'
import { Icon } from '../components/Icon.jsx'

function passwordStrength(password) {
  const checks = [password.length >= 12, /[a-z]/.test(password), /[A-Z]/.test(password), /\d/.test(password), /[^A-Za-z0-9]/.test(password)]
  return { score: checks.filter(Boolean).length, checks }
}

export function AuthPage({ mode, theme, onToggle }) {
  const isSignup = mode === 'signup'
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const strength = useMemo(() => passwordStrength(password), [password])
  const { login, signup } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  async function submit(event) {
    event.preventDefault()
    setError('')
    if (isSignup && strength.score < 5) {
      setError('Use at least 12 characters with lowercase, uppercase, a number, and a symbol.')
      return
    }
    setPending(true)
    try {
      if (isSignup) await signup(name, email, password)
      else await login(email, password)
      navigate(location.state?.from || '/dashboard', { replace: true })
    } catch (requestError) {
      setError(requestError.message)
    } finally { setPending(false) }
  }

  return <div className="auth-page">
    <aside className="auth-aside"><Link to="/" className="auth-back"><Icon name="arrowLeft" size={17} /> Back to home</Link><div className="auth-art-copy"><div className="auth-art-mark"><Icon name="shield" size={27} /></div><span className="eyebrow">A LITTLE MORE CONTEXT</span><h2>Trust starts<br />with a <span className="gradient-text">closer look.</span></h2><p>Follow the claim. Read the evidence. Keep your own judgment.</p><div className="auth-art-lines"><span /><span /><span /></div></div><span className="auth-aside-foot">A more thoughtful way to read what’s next.</span></aside>
    <main className="auth-main"><div className="auth-top"><Link to="/" className="brand-mobile">clear<span>signal</span></Link><ThemeToggle theme={theme} onToggle={onToggle} /></div>
      <motion.div className="auth-form-wrap" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .35 }}>
        <div className="auth-heading"><span className="eyebrow">YOUR PERSONAL WORKSPACE</span><h1>{isSignup ? 'Create your account' : 'Welcome back'}</h1><p>{isSignup ? 'A clear place to keep your research.' : 'Pick up where your curiosity left off.'}</p></div>
        <form className="auth-form" onSubmit={submit} noValidate>
          {isSignup && <label className="field-label">Your name<input autoComplete="name" value={name} onChange={(event) => setName(event.target.value)} placeholder="How should we address you?" maxLength={80} required /></label>}
          <label className="field-label">Email address<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" required /></label>
          <label className="field-label">Password<div className="password-field"><input type={showPassword ? 'text' : 'password'} autoComplete={isSignup ? 'new-password' : 'current-password'} value={password} onChange={(event) => setPassword(event.target.value)} placeholder={isSignup ? 'Create a strong password' : 'Enter your password'} maxLength={128} required /><button type="button" className="password-toggle" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? 'Hide' : 'Show'}</button></div></label>
          {isSignup && password.length > 0 && <div className="strength-wrap" aria-live="polite"><div className="strength-track" aria-label={`Password strength: ${strength.score} of 5`}><span style={{ width: `${strength.score * 20}%` }} className={`strength-fill strength-${strength.score}`} /></div><span className="strength-text">{strength.score < 3 ? 'Keep going' : strength.score < 5 ? 'Almost there' : 'Strong password'}</span><ul className="password-rules"><li className={strength.checks[0] ? 'passed' : ''}>12+ characters</li><li className={strength.checks.slice(1).every(Boolean) ? 'passed' : ''}>Uppercase, lowercase, number & symbol</li></ul></div>}
          {error && <div className="inline-error" role="alert"><Icon name="warning" size={17} /><span>{error}</span></div>}
          <button className="button button-primary auth-submit" disabled={pending}>{pending ? <><span className="button-spinner" /> {isSignup ? 'Creating account…' : 'Signing in…'}</> : <>{isSignup ? 'Create account' : 'Log in'} <Icon name="arrow" size={17} /></>}</button>
        </form>
        <p className="auth-switch">{isSignup ? 'Already have an account?' : 'New to ClearSignal?'} <Link to={isSignup ? '/login' : '/signup'}>{isSignup ? 'Log in' : 'Create an account'}</Link></p>
        <p className="auth-privacy"><Icon name="shield" size={14} /> Your account is protected with a secure session cookie.</p>
      </motion.div>
    </main>
  </div>
}
