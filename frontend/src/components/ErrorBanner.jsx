export default function ErrorBanner({
  message,
  error,
  title = 'Error',
  onDismiss,
  onClose,
}) {
  const text =
    typeof message === 'string'
      ? message
      : typeof error === 'string'
        ? error
        : error?.message || ''

  if (!text) return null

  const handleClose = onDismiss || onClose

  return (
    <div
      role="alert"
      className="glass-danger rounded-2xl px-4 py-3 flex items-start justify-between gap-3 text-red-900"
    >
      <div className="flex items-start gap-2.5 min-w-0">
        <div className="w-7 h-7 rounded-xl bg-red-500/15 border border-white/70 flex items-center justify-center shrink-0 mt-0.5 text-red-700">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
            <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
            <line x1="12" y1="9" x2="12" y2="13" />
            <line x1="12" y1="17" x2="12.01" y2="17" />
          </svg>
        </div>
        <div className="min-w-0">
          <p className="text-xs font-semibold tracking-tight text-red-900">{title}</p>
          <p className="text-[11.5px] text-red-800/90 break-words mt-0.5">{text}</p>
        </div>
      </div>

      {handleClose && (
        <button
          onClick={handleClose}
          aria-label="Dismiss error"
          className="glass-control w-6 h-6 rounded-lg flex items-center justify-center text-red-700 hover:bg-white/80 shrink-0 text-sm font-bold leading-none transition-smooth"
        >
          ×
        </button>
      )}
    </div>
  )
}
