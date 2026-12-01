'use strict';
const el = id => document.getElementById(id);
let pending = false;
const value = (x, unit = '') => x == null ? 'n. v.' : `${Number(x).toLocaleString('de-DE', {maximumFractionDigits: 2})}${unit}`;

async function command(running) {
  try {
    const response = await fetch('/api/commands', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({type: 'set_running', running, request_id: crypto.randomUUID()})});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    await poll();
  } catch (error) { el('status').textContent = error.message; }
}

async function poll() {
  if (pending) return;
  pending = true;
  try {
    const response = await fetch('/api/state', {cache: 'no-store'});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const state = await response.json();
    el('status').textContent = state.connected ? 'Backend verbunden · Sender bereit' : 'Backend verbunden · Sender nicht bereit';
    el('device').textContent = state.error || (state.report_age == null ? 'Noch kein Bericht empfangen' : `Letzter Bericht vor ${value(state.report_age, ' s')}`);
    el('start').disabled = !state.connected || !state.paused;
    el('stop').disabled = !state.connected || state.paused;
    const latest = state.latest;
    el('result').textContent = latest ? `Letzte Runde: ${latest.status || latest.type} · ${latest.received ?? 'n. v.'} von ${latest.sent ?? 'n. v.'} Paketen` : 'Noch kein Messergebnis vorhanden.';
    el('history').replaceChildren(...state.history.slice().reverse().map(item => {
      const row = document.createElement('tr');
      const fields = [value(item.time, ' s'), value(item.rssi_avg_dbm, ' dBm'), value(item.rtt_avg_ms, ' ms'),
        `${item.received ?? 'n. v.'} / ${item.sent ?? 'n. v.'}`, item.status || item.type];
      for (const field of fields) { const cell = document.createElement('td'); cell.textContent = field; row.append(cell); }
      return row;
    }));
  } catch (error) {
    el('status').textContent = 'Backend nicht erreichbar';
    el('start').disabled = el('stop').disabled = true;
  } finally { pending = false; }
}
el('start').addEventListener('click', () => command(true));
el('stop').addEventListener('click', () => command(false));
poll();
setInterval(poll, 500);
