import { useEffect, useRef } from 'react';

const LAMP_COLORS = {
  GREEN: '#22ff88',
  RED: '#ff2d3d',
  GRAY: '#5b5f66',
};

const LAMP_TITLES = {
  GREEN: 'Spełniony',
  RED: 'Niespełniony',
  GRAY: 'Brak danych',
};

export default function Lamp({ name, status, crossoverDate, barsSince, crossoverPrice, order }) {
  const color = LAMP_COLORS[status] || LAMP_COLORS.GRAY;
  const title = LAMP_TITLES[status] || '—';

  return (
    <div className="rp-lamp-container" title={title}>
      <div className="rp-lamp" style={{ backgroundColor: color, boxShadow: `0 0 16px ${color}` }}></div>
      <div className="rp-lamp-label">{name.replace('EMA 9 × ', '')}</div>
      {status === 'GREEN' && (
        <div className="rp-lamp-order">{order != null ? order : ''}</div>
      )}
    </div>
  );
}