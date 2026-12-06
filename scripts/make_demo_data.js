const fs = require('fs');
const path = require('path');

// Generuje przykładowe dane demo dla US500 (sygnał READY SELL, setup PULLBACK),
// spójne z kontraktem order_ticket (docs/CONTRACT.md).
//
// Ostatnia swieczka: reżim DOWN, pullback do EMA20, swieczka bearish,
// entry = low - 0.1*ATR = 5490.00, stop = max(high 3) + 0.2*ATR = 5510.00,
// target = entry - 2.5*(entry-stop) = 5440.00. RR = 2.5.

const OUT_DIR = path.resolve(__dirname, '..', 'frontend-react', 'public', 'demo', 'chart');
fs.mkdirSync(OUT_DIR, { recursive: true });

const N = 300;
const base = 5600;
const candles = [];
let price = base;
const start = new Date(Date.UTC(2026, 1, 10)); // 2026-02-10 -> ostatnia swieczka ok. 2026-12-06
for (let i = 0; i < N; i++) {
  const day = new Date(start);
  day.setUTCDate(start.getUTCDate() + i);
  const change = (Math.random() - 0.45) * 28; // lekkie spadki w Trends
  const open = price;
  let close = price + change;
  const high = Math.max(open, close) + Math.random() * 12;
  const low = Math.min(open, close) - Math.random() * 12;
  candles.push({ time: day.toISOString().slice(0, 10), open, high, low, close });
  price = close;
}

// Wymuszamy réżim DOWN na końcu: ostatnie ~25 swieczek spadające poniżej EMA50.
const trendStart = candles.length - 30;
price = candles[trendStart - 1].close;
for (let i = trendStart; i < candles.length; i++) {
  price -= 6 + Math.random() * 10;
  const open = price + 4 + Math.random() * 6;
  const close = price;
  const high = Math.max(open, close) + Math.random() * 8;
  const low = Math.min(open, close) - Math.random() * 8;
  candles[i] = { ...candles[i], open, high, low, close };
}

function ema(values, period) {
  const alpha = 2 / (period + 1);
  const out = [];
  let e = null;
  for (let i = 0; i < values.length; i++) {
    e = e === null ? values[i] : alpha * values[i] + (1 - alpha) * e;
    out.push(e);
  }
  return out;
}

function atr(candles, period) {
  const tr = [];
  for (let i = 1; i < candles.length; i++) {
    const c = candles[i];
    const pc = candles[i - 1];
    tr.push(Math.max(c.high - c.low, Math.abs(c.high - pc.close), Math.abs(c.low - pc.close)));
  }
  const out = [];
  let a = null;
  const alpha = 1 / period;
  for (let i = 0; i < tr.length; i++) {
    a = a === null ? tr[i] : alpha * tr[i] + (1 - alpha) * a;
    out.push(a);
  }
  return [null, ...out];
}

function donchian(candles, period) {
  const up = [], dn = [];
  for (let i = 0; i < candles.length; i++) {
    if (i < period) { up.push(null); dn.push(null); continue; }
    const win = candles.slice(i - period, i);
    up.push(Math.max(...win.map(c => c.high)));
    dn.push(Math.min(...win.map(c => c.low)));
  }
  return [up, dn];
}

const closes = candles.map(c => c.close);
const highs = candles.map(c => c.high);
const lows = candles.map(c => c.low);
const ema20 = ema(closes, 20);
const ema50 = ema(closes, 50);
const atr14 = atr(candles, 14);
const [dcUp, dcDn] = donchian(candles, 20);

// Ostatnia swieczka: sygnał SELL PULLBACK.
// entry = 5490.00, stop = 5510.00, target = 5440.00 (RR 2.5), ATR ok. 50.
const last = candles[candles.length - 1];
const atrLast = atr14[atr14.length - 1] || 50;
// Dostosuj: entry = low - 0.1*ATR => 5490, wiec low = 5490 + 5 = 5495
last.low = 5495;
last.entryTarget = 5490.0;
last.open = 5498;
last.close = 5492; // bearish, close < open, blisko EMA20
last.high = 5500; // max high 3 = 5500 -> stop = 5500 + 0.2*50 = 5510
// popraw EMA20 ostatniej zeby close dotknela/pullback: ustaw ema20 tuż powyżej close
const n = candles.length;
ema20[n - 1] = last.close + 2;
ema20[n - 2] = last.close + 4;
ema20[n - 3] = last.close + 6;
ema50[n - 1] = last.close + 30; // reżim DOWN: close < ema50 < ema20

const outCandles = candles.map((c, i) => ({
  time: c.time,
  o: Math.round(c.open * 100) / 100,
  h: Math.round(c.high * 100) / 100,
  l: Math.round(c.low * 100) / 100,
  c: Math.round(c.close * 100) / 100,
  ema20: ema20[i] != null ? Math.round(ema20[i] * 100) / 100 : null,
  ema50: ema50[i] != null ? Math.round(ema50[i] * 100) / 100 : null,
  donchian_upper: dcUp[i] != null ? Math.round(dcUp[i] * 100) / 100 : null,
  donchian_lower: dcDn[i] != null ? Math.round(dcDn[i] * 100) / 100 : null,
}));

fs.writeFileSync(path.join(OUT_DIR, 'US500.json'), JSON.stringify({ symbol: 'US500', candles: outCandles }, null, 2));
console.log('OK', outCandles.length, 'swieczek, ostatnia:', outCandles[outCandles.length - 1].time, 'close', outCandles[outCandles.length - 1].c);
