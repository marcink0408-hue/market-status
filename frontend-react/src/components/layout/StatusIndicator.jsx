export default function StatusIndicator({ status }) {
  const labels = {
    READY: 'READY',
    WATCH: 'WATCH',
    NO_SETUP: 'NO_SETUP',
    DATA_ERROR: 'BŁĄD DANYCH',
  };
  const classes = {
    READY: 'status-ready',
    WATCH: 'status-watch',
    NO_SETUP: 'status-nosetup',
    DATA_ERROR: 'status-error',
  };
  return (
    <span className={`status-pill ${classes[status] || 'status-none'}`} title={labels[status] || status}>
      {labels[status] || status}
    </span>
  );
}
