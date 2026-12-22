import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { Icon } from '../components/Icon.jsx'

const ToastContext = createContext(() => {})

export function ToastProvider({ children }) {
  const [toast, setToast] = useState(null)
  const showToast = useCallback((message, tone = 'success') => {
    const id = Date.now()
    setToast({ id, message, tone })
    window.setTimeout(() => setToast((current) => current?.id === id ? null : current), 3600)
  }, [])
  const value = useMemo(() => showToast, [showToast])
  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="toast-region" aria-live="polite" aria-atomic="true">
        <AnimatePresence>
          {toast && <motion.div key={toast.id} className={`toast toast-${toast.tone}`} initial={{ opacity: 0, y: 12, scale: .96 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 8 }}>
            <Icon name={toast.tone === 'error' ? 'warning' : 'check'} size={17} />
            <span>{toast.message}</span>
            <button className="icon-button toast-close" onClick={() => setToast(null)} aria-label="Dismiss notification"><Icon name="close" size={15} /></button>
          </motion.div>}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  )
}

export const useToast = () => useContext(ToastContext)
