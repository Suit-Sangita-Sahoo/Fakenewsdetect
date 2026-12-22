import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { useAuth } from '../context/AuthContext.jsx'
import { useToast } from '../context/ToastContext.jsx'
import { Icon } from './Icon.jsx'

const links = [
  { to: '/dashboard', label: 'Overview', icon: 'chart' },
  { to: '/analyze', label: 'New analysis', icon: 'spark' },
  { to: '/history', label: 'History', icon: 'clock' },
  { to: '/trending', label: 'Trending news', icon: 'doc' },
]

export function Brand({ compact = false }) {
  return <Link to="/" className={`brand ${compact ? 'brand-compact' : ''}`} aria-label="ClearSignal home">
    <span className="brand-mark"><span /><span /><span /></span>
    <span>clear<span className="brand-light">signal</span></span>
  </Link>
}

export function ThemeToggle({ theme, onToggle }) {
  return <button className="theme-toggle" onClick={onToggle} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`} title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}>
    <Icon name={theme === 'dark' ? 'sun' : 'moon'} size={18} />
  </button>
}

function Sidebar({ theme, onToggle }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const section = location.pathname.startsWith('/result/') ? 'Analysis report' : location.pathname === '/analyze' ? 'New analysis' : location.pathname === '/history' ? 'History' : location.pathname === '/trending' ? 'Trending news' : 'Overview'
  const toast = useToast()
  async function signOut() {
    try {
      await logout()
      navigate('/')
      toast('You are signed out.')
    } catch (error) { toast(error.message, 'error') }
  }
  return <>
    <aside className="sidebar">
      <div className="sidebar-brand-row"><Brand /><ThemeToggle theme={theme} onToggle={onToggle} /></div>
      <div className="sidebar-section-label">Workspace</div>
      <nav aria-label="Main navigation" className="side-nav">
        {links.map((item) => <NavLink key={item.to} to={item.to} className={({ isActive }) => `side-link ${isActive ? 'active' : ''}`}>
          <Icon name={item.icon} size={18} /><span>{item.label}</span>{item.to === '/analyze' && <span className="nav-plus"><Icon name="plus" size={14} /></span>}
        </NavLink>)}
      </nav>
      <div className="sidebar-tip">
        <span className="tip-icon"><Icon name="shield" size={18} /></span>
        <strong>Evidence first</strong>
        <p>Every verdict is tied to sources you can open and inspect.</p>
      </div>
      <div className="sidebar-bottom">
        <div className="user-chip"><span className="avatar">{user?.name?.slice(0, 1)?.toUpperCase() || 'C'}</span><span className="user-copy"><strong>{user?.name || 'Your account'}</strong><small>{user?.email}</small></span><button className="icon-button signout" onClick={signOut} aria-label="Sign out" title="Sign out"><Icon name="logout" size={17} /></button></div>
      </div>
    </aside>
    <header className="mobile-bar"><Brand compact /><div className="mobile-actions"><ThemeToggle theme={theme} onToggle={onToggle} /><button className="icon-button" onClick={signOut} aria-label="Sign out"><Icon name="logout" size={18} /></button></div></header>
    <nav className="mobile-nav" aria-label="Mobile navigation">{links.map((item) => <NavLink key={item.to} to={item.to} className={({ isActive }) => `mobile-nav-link ${isActive ? 'active' : ''}`}><Icon name={item.icon} size={18} /><span>{item.label}</span></NavLink>)}</nav>
    <main className="app-main"><div className="workspace-topbar"><div><span className="breadcrumb">Workspace <span>/</span> {section}</span></div><div className="topbar-right"><span className="secure-note"><Icon name="shield" size={15} /> Private workspace</span><ThemeToggle theme={theme} onToggle={onToggle} /></div></div><motion.div className="page-wrap" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .28 }}><Outlet /></motion.div></main>
  </>
}

export function AppShell({ theme, onToggle }) {
  return <Sidebar theme={theme} onToggle={onToggle} />
}
