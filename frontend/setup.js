'use strict';
const el = id => document.getElementById(id);
let board = null;
let busy = false;
function controls() {
  el('inspect').disabled = busy || !el('port').value;
  el('refresh').disabled = busy;
  el('flash').disabled = busy || !board || el('confirm').value !== 'FLASH';
  el('deploy').disabled = busy || !board;
}
function clearBoard() { board = null; el('board').textContent = 'Noch kein Board geprüft.'; controls(); }
async function call(path, body) {
  const response = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Aktion fehlgeschlagen');
  return result;
}
async function action(callback) {
  busy = true; controls(); el('status').textContent = 'Bitte warten …';
  try { await callback(); } catch (error) { el('status').textContent = error.message; }
  finally { busy = false; controls(); }
}
async function refresh() {
  clearBoard();
  const data = await (await fetch('/api/ports')).json();
  el('port').replaceChildren(...data.ports.map(item => {
    const option = document.createElement('option'); option.value = item.port;
    option.textContent = `${item.port} — ${item.description}`; return option;
  }));
  el('status').textContent = data.ports.length ? 'USB-Ports aktualisiert.' : 'Kein serieller USB-Port gefunden.';
  controls();
}
el('refresh').addEventListener('click', () => action(refresh));
el('port').addEventListener('change', clearBoard);
el('confirm').addEventListener('input', controls);
el('inspect').addEventListener('click', () => action(async () => {
  clearBoard();
  board = await call('/api/setup/inspect', {port: el('port').value});
  el('board').textContent = `${board.port} · MAC ${board.mac} · Flash ${board.flash_mb} MB`;
  el('details').textContent = board.details; el('details').hidden = false;
  el('status').textContent = 'Board erkannt.';
}));
el('flash').addEventListener('click', () => action(async () => {
  if (!confirm(`Flash auf ${board.port} (${board.mac}) vollständig löschen und MicroPython installieren?`)) return;
  const result = await call('/api/setup/flash', {port: board.port, mac: board.mac, confirm: el('confirm').value});
  el('status').textContent = result.message; el('details').textContent = result.details; el('confirm').value = '';
}));
el('deploy').addEventListener('click', () => action(async () => {
  const result = await call('/api/setup/deploy', {port: board.port, mac: board.mac, node_id: el('node').value,
    peer_id: el('peer').value, peer_mac: el('mac').value, role: el('role').value, mode: el('mode').value,
    channel: Number(el('channel').value), tx_power_dbm: el('power').value === '' ? null : Number(el('power').value),
    led_pin: Number(el('led-pin').value), led_active_low: el('active-low').checked, blink_seconds: Number(el('blink').value)});
  el('status').textContent = result.message; el('details').textContent = result.details; el('details').hidden = false;
}));
action(refresh);
