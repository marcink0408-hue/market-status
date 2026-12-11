/**
 * MARKET STATUS – most integracyjny z MARCIN PLATFORM (postMessage).
 * Nasłuchuje wiadomości z portalu i odpowiada na nie używając danych
 * aplikacji (pliki JSON: state.json, chart/*.json, history/signals.json).
 * Nie przekazuje tokenów ani kluczy API przez ten kanał.
 *
 * Komunikacja odbywa się przez postMessage z walidacją origin/source.
 * Wszystkie dane pochodzą z rzeczywistych plików danych aplikacji.
 */

const PORTAL_ORIGIN = "https://marcink0408-hue.github.io";
const MESSAGE_TYPE_REQUEST = "MARKET_STATUS_INTEGRATION_REQUEST";
const MESSAGE_TYPE_RESPONSE = "MARKET_STATUS_INTEGRATION_RESPONSE";

const APP_ID = "market-status";
const APP_NAME = "Market Status";
const APP_URL = "https://marcink0408-hue.github.io/market-status/";

function dataDir() {
  if (typeof import.meta !== 'undefined' && import.meta.env && import.meta.env.DEV) {
    return 'output';
  }
  return 'data';
}

function baseUrl() {
  const base = typeof import.meta !== 'undefined' && import.meta.env && import.meta.env.BASE_URL
    ? import.meta.env.BASE_URL
    : '/';
  return base.endsWith('/') ? base : base + '/';
}

function url(path) {
  return baseUrl() + path + '?v=' + Date.now();
}

const state = {
  appData: null,
  history: null,
  chartData: {},
  loadingPromises: {},
  initialized: false,
  bridgeInitialized: false,
  lastDataLoad: null,
};

function isTrustedSource(event) {
  if (!event || event.origin !== PORTAL_ORIGIN) return false;
  if (!event.source) return false;
  return true;
}

function makeResponse(requestId, success, data, error) {
  return {
    type: MESSAGE_TYPE_RESPONSE,
    requestId,
    success,
    data,
    error,
    timestamp: new Date().toISOString(),
  };
}

function sendResponse(source, response) {
  if (!source) return;
  try {
    source.postMessage(response, PORTAL_ORIGIN);
  } catch { }
}

async function fetchJSON(path) {
  const res = await fetch(url(path), { cache: 'no-store' });
  if (!res.ok) throw new Error('HTTP ' + res.status + ' dla ' + path);
  return await res.json();
}

async function loadAppData() {
  if (state.appData) return state.appData;
  if (state.loadingPromises.state) return state.loadingPromises.state;
  state.loadingPromises.state = fetchJSON(dataDir() + '/state.json')
    .then(function(data) {
      state.appData = data;
      state.lastDataLoad = new Date().toISOString();
      return data;
    })
    .finally(function() { delete state.loadingPromises.state; });
  return state.loadingPromises.state;
}

async function loadHistory() {
  if (state.history) return state.history;
  if (state.loadingPromises.history) return state.loadingPromises.history;
  state.loadingPromises.history = fetchJSON('history/signals.json')
    .then(function(data) {
      state.history = data;
      return data;
    })
    .finally(function() { delete state.loadingPromises.history; });
  return state.loadingPromises.history;
}

async function loadChart(symbol) {
  if (state.chartData[symbol]) return state.chartData[symbol];
  var key = 'chart_' + symbol;
  if (state.loadingPromises[key]) return state.loadingPromises[key];
  state.loadingPromises[key] = fetchJSON(dataDir() + '/chart/' + symbol + '.json')
    .then(function(data) {
      state.chartData[symbol] = data;
      return data;
    })
    .finally(function() { delete state.loadingPromises[key]; });
  return state.loadingPromises[key];
}

function buildAIContext(query, limit) {
  var qLower = (query || '').toLowerCase();
  var maxLimit = Math.min(limit || 10, 50);

  var instruments = (state.appData && state.appData.instruments) || [];
  var lastBarDate = state.appData ? state.appData.last_bar_date : null;
  var generatedAt = state.appData ? state.appData.generated_at : null;

  var readyInstruments = instruments.filter(function(i) { return i.status === 'READY'; });
  var watchInstruments = instruments.filter(function(i) { return i.status === 'WATCH'; });
  var noSetupInstruments = instruments.filter(function(i) { return i.status === 'NO_SETUP'; });
  var errorInstruments = instruments.filter(function(i) { return i.status === 'DATA_ERROR'; });

  var activeSignals = readyInstruments.filter(function(i) { return i.signal; }).map(function(i) {
    return {
      symbol: i.symbol,
      xtb_symbol: i.xtb_symbol || i.symbol,
      type: i.signal.type,
      direction: i.signal.direction,
      entry: i.signal.entry,
      stop: i.signal.stop,
      target: i.signal.target,
      evidence_status: i.signal.evidence_status,
      status: i.signal.status,
      valid_until: i.signal.valid_until,
      order_ticket: i.order_ticket,
      signal_bar_date: i.signal.signal_bar_date,
    };
  });

  var historySignals = (state.history && state.history.signals) || {};
  var closedSignals = Object.values(historySignals)
    .filter(function(s) { return s.status !== 'PENDING' && s.status !== 'OPEN'; })
    .slice(0, maxLimit)
    .map(function(s) {
      return {
        symbol: s.symbol,
        signal_bar_date: s.signal_bar_date,
        type: s.type,
        direction: s.direction,
        entry: s.entry,
        stop: s.stop,
        target: s.target,
        status: s.status,
        result_r: s.result_r,
        exit_reason: s.exit_reason,
        exit_date: s.exit_date,
        evidence_status: s.evidence_status,
        strategy: s.strategy,
      };
    });

  var stats = state.history ? state.history.stats : {};

  var strategies = [];
  var seenStrategies = new Set();
  instruments.forEach(function(i) {
    var s = i.strategy;
    if (s && !seenStrategies.has(s)) {
      seenStrategies.add(s);
      strategies.push({ name: s, symbol: i.symbol });
    }
  });

  var lines = [];
  lines.push('MARKET STATUS – dane aplikacji (aktualizacja: ' + (state.lastDataLoad || 'n/d') + ')');
  lines.push('Ostatnia świeca rynkowa: ' + (lastBarDate || 'n/d'));
  lines.push('Wygenerowano: ' + (generatedAt || 'n/d'));
  lines.push('');
  lines.push('Instrumenty:');
  lines.push('- READY: ' + readyInstruments.length);
  lines.push('- WATCH (obserwowane): ' + watchInstruments.length);
  lines.push('- Brak setupu: ' + noSetupInstruments.length);
  lines.push('- Błąd danych: ' + errorInstruments.length);
  lines.push('');
  lines.push('Aktywne sygnały (READY):');

  if (activeSignals.length === 0) {
    lines.push('Brak aktywnych sygnałów.');
  } else {
    activeSignals.slice(0, maxLimit).forEach(function(s) {
      var dir = s.direction === 'LONG' ? 'LONG (kupno)' : 'SHORT (sprzedaż)';
      lines.push(
        '- ' + s.symbol.toUpperCase() + ': ' + dir + ', wejście ' + s.entry + ', SL ' + s.stop + ', TP ' + s.target + ', ' +
        'status sygnału: ' + (s.status || '—') + ', evidence: ' + (s.evidence_status || '—') + ', ważne do: ' + (s.valid_until || '—')
      );
    });
  }

  lines.push('');
  lines.push('Zamknięte sygnały (historyczne): ' + closedSignals.length);
  if (closedSignals.length === 0) {
    lines.push('Brak zamkniętych sygnałów w historii.');
  } else {
    closedSignals.slice(0, maxLimit).forEach(function(s) {
      var dir = s.direction === 'LONG' ? 'LONG' : 'SHORT';
      var r = s.result_r != null ? 'R: ' + s.result_r.toFixed(2) : '—';
      lines.push(
        '- ' + s.symbol.toUpperCase() + ' ' + dir + ' (' + s.type + '), ' + s.status + ', ' + r + ', wyjście: ' + (s.exit_date || '—')
      );
    });
  }

  lines.push('');
  lines.push('Statystyki: łącznie ' + (stats.total || 0) + ', TP: ' + (stats.tp || 0) + ', ' +
    'SL: ' + (stats.sl || 0) + ', czas/wygasłe: ' + (stats.time_exit || 0) + ', ' +
    'śr. R: ' + (stats.avg_r != null ? stats.avg_r.toFixed(2) : '—'));

  lines.push('');
  lines.push('Uwagi:');
  lines.push('- Market Status służy wyłącznie do analizy rynku i ręcznego podejmowania decyzji.');
  lines.push('- Aplikacja nie wykonuje transakcji automatycznie.');
  lines.push('- Dane mogą być nieaktualne – sprawdź datę ostatniej świecy przed podejmowaniem decyzji.');

  if (!state.lastDataLoad) {
    lines.push('OSTRZEŻENIE: Dane nie zostały jeszcze załadowane.');
  }

  return { success: true, data: lines.join('\n') };
}

function searchRecords(query, limit) {
  var qLower = (query || '').toLowerCase();
  var maxLimit = Math.min(limit || 10, 50);
  var results = [];

  var instruments = (state.appData && state.appData.instruments) || [];

  instruments.forEach(function(i) {
    var name = (i.xtb_symbol || i.symbol || '').toUpperCase();
    var searchable = [name, i.symbol, i.group, i.regime, i.status].join(' ').toLowerCase();
    if (!qLower || searchable.includes(qLower)) {
      results.push({
        id: 'instrument-' + i.symbol,
        title: name,
        description: 'Instrument ' + i.group + ' – status ' + i.status + ', trend ' + (i.regime || '—'),
        type: 'instrument',
        source: APP_NAME,
        url: APP_URL + '#instrument/' + i.symbol,
        appId: APP_ID,
        appName: APP_NAME,
        icon: '📊',
        date: state.lastDataLoad || '',
      });
    }
  });

  instruments.filter(function(i) { return i.status === 'READY' && i.signal; }).forEach(function(i) {
    var s = i.signal;
    var dir = s.direction === 'LONG' ? 'Kupno' : 'Sprzedaż';
    var name = (i.xtb_symbol || i.symbol || '').toUpperCase();
    var searchable = [name, dir, s.type, s.evidence_status].join(' ').toLowerCase();
    if (!qLower || searchable.includes(qLower)) {
      results.push({
        id: 'signal-' + i.symbol + '+' + s.signal_bar_date,
        title: name + ' – ' + dir + ' (' + s.type + ')',
        description: 'Sygnał ' + (s.evidence_status || '–') + ': wejście ' + s.entry + ', SL ' + s.stop + ', TP ' + s.target,
        type: 'signal',
        source: APP_NAME,
        url: APP_URL + '#instrument/' + i.symbol,
        appId: APP_ID,
        appName: APP_NAME,
        icon: '🎯',
        date: s.signal_bar_date || '',
      });
    }
  });

  var historySignals = (state.history && state.history.signals) || {};
  Object.values(historySignals).slice(0, maxLimit).forEach(function(s) {
    if (s.status === 'PENDING' || s.status === 'OPEN') return;
    var dir = s.direction === 'LONG' ? 'Kupno' : 'Sprzedaż';
    var name = s.symbol.toUpperCase();
    var searchable = [name, dir, s.type, s.status, s.strategy || ''].join(' ').toLowerCase();
    if (!qLower || searchable.includes(qLower)) {
      results.push({
        id: 'history-' + s.symbol + '+' + s.signal_bar_date,
        title: name + ' – ' + dir + ' (' + s.type + ') [' + s.status + ']',
        description: 'Wynik: ' + (s.result_r != null ? s.result_r.toFixed(2) + ' R' : '—') + ', wyjście: ' + (s.exit_date || '—'),
        type: 'signal_history',
        source: APP_NAME,
        url: APP_URL + '#history/' + s.symbol,
        appId: APP_ID,
        appName: APP_NAME,
        icon: '📜',
        date: s.signal_bar_date || '',
      });
    }
  });

  var seenStrategies = new Set();
  instruments.forEach(function(i) {
    var strat = i.strategy;
    if (strat && !seenStrategies.has(strat)) {
      seenStrategies.add(strat);
      var searchable = strat.toLowerCase();
      if (!qLower || searchable.includes(qLower)) {
        results.push({
          id: 'strategy-' + strat,
          title: strat,
          description: 'Strategia handlowa używana przez ' + i.symbol.toUpperCase(),
          type: 'strategy',
          source: APP_NAME,
          url: APP_URL + '#strategies',
          appId: APP_ID,
          appName: APP_NAME,
          icon: '📈',
          date: state.lastDataLoad || '',
        });
      }
    }
  });

  results.sort(function(a, b) { return (b.date || '').localeCompare(a.date || ''); });
  results.splice(maxLimit);

  return { success: true, data: results };
}

async function fetchNotifications() {
  var notifications = [];
  var now = new Date();

  try {
    await loadAppData();
    await loadHistory();
  } catch {
    return { success: true, data: [] };
  }

  var instruments = (state.appData && state.appData.instruments) || [];
  var historySignals = (state.history && state.history.signals) || {};

  instruments.filter(function(i) { return i.status === 'READY' && i.signal; }).forEach(function(i) {
    var s = i.signal;
    var key = 'signal-new-' + i.symbol + '+' + s.signal_bar_date;
    notifications.push({
      id: key,
      title: 'Nowy sygnał: ' + (i.xtb_symbol || i.symbol).toUpperCase(),
      content: (s.direction === 'LONG' ? 'Kupno' : 'Sprzedaż') + ' ' + s.type + ' – wejście ' + s.entry + ', SL ' + s.stop + ', TP ' + s.target,
      date: s.signal_bar_date || new Date().toISOString(),
      category: 'nowy_sygnal',
      source: APP_NAME,
      appId: APP_ID,
      appName: APP_NAME,
      url: APP_URL + '#instrument/' + i.symbol,
      read: false,
    });
  });

  Object.values(historySignals).forEach(function(s) {
    if (s.status === 'PENDING' || s.status === 'OPEN') return;
    var key = 'signal-status-' + s.symbol + '+' + s.signal_bar_date;
    var dir = s.direction === 'LONG' ? 'Kupno' : 'Sprzedaż';
    var category = 'info';
    var title = 'Sygnał zakończony: ' + s.symbol.toUpperCase();
    var content = dir + ' (' + s.type + ') – status: ' + s.status;

    if (s.status === 'TP') {
      category = 'tp_hit';
      title = 'Cel cenowy osiągnięty: ' + s.symbol.toUpperCase();
      content = dir + ' (' + s.type + ') – Take Profit osiągnięty, wynik ' + (s.result_r != null ? s.result_r.toFixed(2) + ' R' : '—');
    } else if (s.status === 'SL') {
      category = 'sl_hit';
      title = 'Stop Loss trafiony: ' + s.symbol.toUpperCase();
      content = dir + ' (' + s.type + ') – Stop Loss trafiony, wynik ' + (s.result_r != null ? s.result_r.toFixed(2) + ' R' : '—');
    } else if (s.status === 'TIME_EXIT') {
      category = 'time_exit';
      title = 'Sygnał zakończony przez czas: ' + s.symbol.toUpperCase();
      content = dir + ' (' + s.type + ') – wyjście po czasie, wynik ' + (s.result_r != null ? s.result_r.toFixed(2) + ' R' : '—');
    } else if (s.status === 'EXPIRED') {
      category = 'expired';
      title = 'Sygnał wygasły: ' + s.symbol.toUpperCase();
      content = dir + ' (' + s.type + ') – sygnał wygasł przed wejściem';
    }

    notifications.push({
      id: key,
      title: title,
      content: content,
      date: s.exit_date || s.updated_at || new Date().toISOString(),
      category: category,
      source: APP_NAME,
      appId: APP_ID,
      appName: APP_NAME,
      url: APP_URL + '#history/' + s.symbol,
      read: false,
    });
  });

  var lastBarDate = state.appData ? state.appData.last_bar_date : null;
  if (lastBarDate) {
    var last = new Date(lastBarDate);
    var today = new Date();
    today.setUTCHours(0, 0, 0, 0);
    last.setUTCHours(0, 0, 0, 0);
    var ageDays = (today - last) / (1000 * 60 * 60 * 24);
    if (ageDays > 4) {
      notifications.push({
        id: 'data-stale-warning',
        title: 'Dane mogą być nieaktualne',
        content: 'Ostatnia świeca rynkowa: ' + lastBarDate + ' (' + Math.round(ageDays) + ' dni temu). Próg nieaktualności: 4 dni.',
        date: new Date().toISOString(),
        category: 'data_stale',
        source: APP_NAME,
        appId: APP_ID,
        appName: APP_NAME,
        url: APP_URL,
        read: false,
      });
    }
  }

  var errorInstruments = instruments.filter(function(i) { return i.status === 'DATA_ERROR'; });
  if (errorInstruments.length > 0) {
    notifications.push({
      id: 'pipeline-data-error',
      title: 'Błąd danych rynkowych',
      content: 'Brak danych dla instrumentów: ' + errorInstruments.map(function(i) { return i.symbol.toUpperCase(); }).join(', '),
      date: new Date().toISOString(),
      category: 'data_error',
      source: APP_NAME,
      appId: APP_ID,
      appName: APP_NAME,
      url: APP_URL,
      read: false,
    });
  }

  var seenIds = new Set();
  var uniqueNotifications = notifications.filter(function(n) {
    if (seenIds.has(n.id)) return false;
    seenIds.add(n.id);
    return true;
  });

  uniqueNotifications.sort(function(a, b) { return new Date(b.date) - new Date(a.date); });
  uniqueNotifications.splice(50);

  return { success: true, data: uniqueNotifications };
}

async function handleRequest(req, source) {
  var id = req.id;
  var action = req.action;
  var payload = req.payload;
  var respond = function(success, data, error) { sendResponse(source, makeResponse(id, success, data, error)); };

  try {
    switch (action) {
      case 'ping':
        respond(true, {
          appId: APP_ID,
          appName: APP_NAME,
          version: '3.0',
          status: 'ok',
          url: APP_URL,
          capabilities: ['ai_context', 'search', 'notifications'],
        });
        break;

      case 'ai_context': {
        try {
          await loadAppData();
          await loadHistory();
          var result = buildAIContext(payload.query || '', payload.limit || 10);
          respond(result.success, result.data, result.error);
        } catch (e) {
          respond(false, undefined, e.message || 'Błąd pobierania kontekstu AI');
        }
        break;
      }

      case 'search': {
        try {
          await loadAppData();
          await loadHistory();
          var result = searchRecords(payload.query || '', payload.limit || 10);
          respond(result.success, result.data, result.error);
        } catch (e) {
          respond(false, undefined, e.message || 'Błąd wyszukiwania');
        }
        break;
      }

      case 'notifications': {
        try {
          var result = await fetchNotifications();
          respond(result.success, result.data, result.error);
        } catch (e) {
          respond(false, undefined, e.message || 'Błąd pobierania powiadomień');
        }
        break;
      }

      default:
        respond(false, undefined, 'Nieznana akcja: ' + action);
        break;
    }
  } catch (e) {
    respond(false, undefined, e.message || 'Błąd wewnętrzny');
  }
}

export function initPortalBridge() {
  if (state.bridgeInitialized || typeof window === 'undefined') return;
  state.bridgeInitialized = true;

  window.addEventListener('message', async function(event) {
    if (!isTrustedSource(event)) return;
    var data = event.data;
    if (!data || data.type !== MESSAGE_TYPE_REQUEST) return;
    if (!data.id || typeof data.id !== 'string') return;
    if (!data.action || typeof data.action !== 'string') return;
    await handleRequest(data, event.source);
  });

  state.initialized = true;
  console.log('[MARKET_STATUS] Most integracyjny zainicjalizowany (appId: ' + APP_ID + ')');
}

export function isPortalBridgeActive() {
  return state.initialized;
}

export { APP_ID, APP_NAME, APP_URL, PORTAL_ORIGIN, MESSAGE_TYPE_REQUEST, MESSAGE_TYPE_RESPONSE };

if (typeof window !== 'undefined') {
  initPortalBridge();
}