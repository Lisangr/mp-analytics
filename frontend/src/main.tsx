import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './index.css'

// Sentry включается только при заданном VITE_SENTRY_DSN (собирается в бандл на этапе build)
const sentryDsn = import.meta.env.VITE_SENTRY_DSN as string | undefined
if (sentryDsn) {
  void import('@sentry/react').then((Sentry) =>
    Sentry.init({ dsn: sentryDsn, tracesSampleRate: 0.1 }),
  )
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
