export default function LoadingState({ label = 'Loading...' }) {
  return (
    <div className="loading-state" role="status" aria-live="polite">
      <div>
        <div className="spinner" style={{ margin: '0 auto 12px' }} />
        <span>{label}</span>
      </div>
    </div>
  )
}
