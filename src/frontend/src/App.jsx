import { useEffect, useState } from 'react'
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext.jsx'
import { ToastProvider } from './context/ToastContext.jsx'
import { AppShell } from './components/AppShell.jsx'
import { LandingPage } from './pages/LandingPage.jsx'
import { AuthPage } from './pages/AuthPage.jsx'
import { DashboardPage } from './pages/DashboardPage.jsx'
import { AnalyzePage } from './pages/AnalyzePage.jsx'
import { ResultPage } from './pages/ResultPage.jsx'
import { HistoryPage } from './pages/HistoryPage.jsx'
import { TrendingNewsPage } from './pages/TrendingNewsPage.jsx'

function ProtectedRoute() {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <div className="auth-loading"><div className="loading-orbit" /><span>Opening your workspace…</span></div>
  return user ? <Outlet /> : <Navigate to="/login" replace state={{ from: location.pathname }} />
}

function ThemedApp() {
  const [theme, setTheme] = useState('dark')
  useEffect(() => { document.documentElement.dataset.theme = theme }, [theme])
  const toggleTheme = () => setTheme((value) => value === 'dark' ? 'light' : 'dark')
  return <Routes>
    <Route path="/" element={<LandingPage theme={theme} onToggle={toggleTheme} />} />
    <Route path="/login" element={<AuthPage mode="login" theme={theme} onToggle={toggleTheme} />} />
    <Route path="/signup" element={<AuthPage mode="signup" theme={theme} onToggle={toggleTheme} />} />
    <Route element={<ProtectedRoute />}>
      <Route element={<AppShell theme={theme} onToggle={toggleTheme} />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/analyze" element={<AnalyzePage />} />
        <Route path="/result/:reportId" element={<ResultPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/trending" element={<TrendingNewsPage />} />
      </Route>
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
}

export default function App() {
  return <AuthProvider><ToastProvider><ThemedApp /></ToastProvider></AuthProvider>
}
