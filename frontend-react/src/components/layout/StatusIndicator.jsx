import { statusPl } from '../../utils/format.js';

export default function StatusIndicator({ status }) {
  const classes = {
    READY: 'status-ready',
    WATCH: 'status-watch',
    NO_SETUP: 'status-nosetup',
    DATA_ERROR: 'status-error',
  };
  return (
    <span className={`status-pill ${classes[status] || 'status-none'}`} title={statusPl(status) || status}>
      {statusPl(status) || status}
    </span>
  );
}
