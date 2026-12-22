async function request(path, options = {}) {
  let response
  try {
    response = await fetch(path, {
      ...options,
      credentials: 'include',
      headers: {
        ...(options.body && !(options.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}),
        ...options.headers,
      },
    })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new Error('Could not reach the server. Check your connection and try again.')
  }

  if (response.status === 204) return null
  let payload
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  if (!response.ok) {
    throw new Error(payload?.error?.message || 'Something went wrong. Please try again.')
  }
  return payload
}

export const api = {
  me: () => request('/api/v1/auth/me'),
  signup: (data) => request('/api/v1/auth/signup', { method: 'POST', body: JSON.stringify(data) }),
  login: (data) => request('/api/v1/auth/login', { method: 'POST', body: JSON.stringify(data) }),
  logout: () => request('/api/v1/auth/logout', { method: 'POST' }),
  analyze: (text, signal, alertEmail = '') => {
    const body = { text }
    if (alertEmail && alertEmail.trim()) body.alert_email = alertEmail.trim()
    return request('/api/analyze', { method: 'POST', body: JSON.stringify(body), signal })
  },
  testAlertEmail: (email = '') => {
    const body = {}
    if (email && email.trim()) body.email = email.trim()
    return request('/api/alerts/test-email', { method: 'POST', body: JSON.stringify(body) })
  },
  extractImageText: (file, signal) => {
    const body = new FormData()
    body.append('image', file)
    return request('/api/analyze/image-text', { method: 'POST', body, signal })
  },
  reports: () => request('/api/reports'),
  news: ({ q = '', category = '' } = {}) => {
    const params = new URLSearchParams()
    if (q.trim()) params.set('q', q.trim())
    if (category) params.set('category', category)
    const suffix = params.size ? `?${params.toString()}` : ''
    return request(`/api/news${suffix}`)
  },
  dashboardStats: () => request('/api/dashboard/stats'),
  report: (id) => request(`/api/reports/${encodeURIComponent(id)}`),
  deleteReport: (id) => request(`/api/reports/${encodeURIComponent(id)}`, { method: 'DELETE' }),
}
