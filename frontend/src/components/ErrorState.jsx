import { AlertCircle } from 'lucide-react'

export default function ErrorState({ message, onRetry }) {
  return (
    <div className="connection-row" role="alert">
      <AlertCircle size={20} color="#ef4444" />
      <div style={{ flex: 1 }}>
        <strong>Connection unavailable</strong>
        <span>{message}</span>
      </div>
      {onRetry && (
        <button className="icon-button" type="button" onClick={onRetry} aria-label="Retry connection">
          Retry
        </button>
      )}
    </div>
  )
}
