const nodeColors = {
    0: '#38bdf8',
    1: '#10b981', 2: '#059669', 3: '#14b8a6',
    4: '#f59e0b', 5: '#d97706', 6: '#eab308',
    7: '#6366f1', 8: '#a855f7', 9: '#ef4444'
};

const defaultCoords = {
    0: { x: 450, y: 48 },
    1: { x: 180, y: 165 }, 2: { x: 450, y: 165 }, 3: { x: 720, y: 165 },
    4: { x: 150, y: 300 }, 5: { x: 450, y: 300 }, 6: { x: 750, y: 300 },
    7: { x: 200, y: 430 }, 8: { x: 450, y: 430 }, 9: { x: 700, y: 430 }
};

let nodeCoords = JSON.parse(JSON.stringify(defaultCoords));

// STANDARDNETZ 1: Festes Startnetz & eindeutiges Rückfallziel (Baum-Struktur)
const standardNet1Links = [
    { u: 0, v: 1 }, { u: 0, v: 2 }, { u: 0, v: 3 },
    { u: 1, v: 4 }, { u: 2, v: 5 }, { u: 3, v: 6 },
    { u: 4, v: 7 }, { u: 5, v: 8 }, { u: 6, v: 9 }
];

// STANDARDNETZ 2: Zweite vollständige Solltopologie (Redundantes Mesh mit Querverbindungen)
const standardNet2Links = [
    { u: 0, v: 1 }, { u: 0, v: 2 }, { u: 0, v: 3 },
    { u: 1, v: 2 }, { u: 2, v: 3 },
    { u: 1, v: 4 }, { u: 2, v: 5 }, { u: 3, v: 6 },
    { u: 4, v: 5 }, { u: 5, v: 6 },
    { u: 4, v: 7 }, { u: 5, v: 8 }, { u: 6, v: 9 },
    { u: 7, v: 8 }, { u: 8, v: 9 }
];

// Physisch hörbare Funkumgebung (Basis-Scan)
const physicalAudiblePairs = [
    [0,1], [0,2], [0,3],
    [1,2], [2,3],
    [1,4], [1,5], [2,4], [2,5], [2,6], [3,5], [3,6],
    [4,5], [5,6],
    [4,7], [4,8], [5,7], [5,8], [5,9], [6,8], [6,9],
    [7,8], [8,9]
];

// Solltopologie (vom Backend vorgegeben / per Drag & Drop erstellt) & Ausgeschaltete Leitungen
let targetSollLinks = [];
let cutLinksSet = new Set(); // "u-v" mit u < v
let nodesData = {};
let currentPreset = 'std_net_1';
let operationStage = 'v1_strict';
let configVersion = 'v1.0 (Standardnetz 1 • Startnetz)';

// Globale Simulations-Parameter
let selectedNodeId = 9;
let isSimulating = true;
let stressFactor = 15;
let maxPartnersN = 4;
let pilotIntervalSec = 1.0;
let dijkstraCriterion = 'latency';
let showAudible = false;
let roundCount = 0;
let currentLoopStep = 2;

// Drag & Drop State
let dragMode = 'move';
let draggingNodeId = null;
let isDragging = false;

// Popover State (Untersuchung einer angeklickten Verbindung)
let activePopoverEdge = null;

// Berechnete Netzdaten
let computedEdges = [];
let nodeResults = {};
let rssiSelection = null;

let globalChart, chartSelectedLatency, chartSelectedRssi, chartSelectedDelivery;
let simulationTimeMs = 0;
let nextMeasurementMs = 1000;
let nextPilotMs = 1000;
let pilotRoundCount = 0;
let disconnectedSinceMs = null;
let configRevision = 1;
let pendingConfiguration = null;
let activationTimer = null;
let fixedRoutes = {};
let nodeHistory = {};
let roundLabels = [];
const FALLBACK_DELAY_MS = 15000;
const HISTORY_LIMIT = 25;

function statusMessage(message, error = false) {
    const status = document.getElementById('app-status');
    status.textContent = message;
    status.dataset.error = String(error);
    status.style.color = error ? '#fbbf24' : '#94a3b8';
}

function topologyDegrees(links) {
    const degrees = Array(10).fill(0);
    for (const {u, v} of links) { degrees[u]++; degrees[v]++; }
    return degrees;
}

function topologyFits(links, limit = maxPartnersN) {
    return topologyDegrees(links).every(degree => degree <= limit);
}

function pathsFromMaster(edges) {
    const paths = {0: [0]};
    const queue = [0];
    for (let q = 0; q < queue.length; q++) {
        const u = queue[q];
        for (const edge of edges) {
            const v = edge.u === u ? edge.v : edge.v === u ? edge.u : null;
            if (v !== null && !paths[v]) {
                paths[v] = paths[u].concat(v);
                queue.push(v);
            }
        }
    }
    return paths;
}

function routingCost(edge, criterion = dijkstraCriterion) {
    if (criterion === 'latency') return edge.rtt;
    if (criterion === 'rssi') return Math.max(0, -35 - edge.rssi);
    if (criterion === 'delivery') return -Math.log(Math.max(0.000001, edge.deliveryRate / 100));
    return edge.rtt / 20 + Math.max(0, -35 - edge.rssi) / 55 + (100 - edge.deliveryRate) / 100;
}

function dijkstraPaths(edges, criterion = dijkstraCriterion) {
    const distance = Array(10).fill(Infinity);
    const previous = {};
    const unvisited = new Set(Array.from({length: 10}, (_, i) => i));
    distance[0] = 0;
    while (unvisited.size) {
        const u = [...unvisited].reduce((a, b) => distance[a] <= distance[b] ? a : b);
        if (!Number.isFinite(distance[u])) break;
        unvisited.delete(u);
        for (const edge of edges) {
            const v = edge.u === u ? edge.v : edge.v === u ? edge.u : null;
            if (v === null || !unvisited.has(v)) continue;
            const candidate = distance[u] + routingCost(edge, criterion);
            if (candidate < distance[v]) { distance[v] = candidate; previous[v] = u; }
        }
    }
    const paths = {0: [0]};
    for (let i = 1; i <= 9; i++) {
        if (!Number.isFinite(distance[i])) continue;
        const path = [i];
        while (path[0] !== 0) path.unshift(previous[path[0]]);
        paths[i] = path;
    }
    return paths;
}

function recordRound() {
    roundLabels.push(String(roundCount));
    if (roundLabels.length > HISTORY_LIMIT) roundLabels.shift();
    for (let i = 0; i <= 9; i++) {
        const result = nodeResults[i];
        if (!nodeHistory[i]) nodeHistory[i] = [];
        nodeHistory[i].push(result && result.reachable ? {
            rtt: result.rtt, rssi: i === 0 ? null : result.rssi,
            deliveryRate: i === 0 ? null : result.deliveryRate,
        } : {rtt: null, rssi: null, deliveryRate: null});
        if (nodeHistory[i].length > HISTORY_LIMIT) nodeHistory[i].shift();
    }
}

function advanceSimulation(elapsedMs) {
    if (!Number.isFinite(elapsedMs) || elapsedMs <= 0) return;
    simulationTimeMs += elapsedMs;
    while (nextPilotMs <= simulationTimeMs) {
        pilotRoundCount++;
        nextPilotMs += pilotIntervalSec * 1000;
    }
    const measured = nextMeasurementMs <= simulationTimeMs;
    if (measured) {
        nextMeasurementMs = simulationTimeMs + 1000;
        runMeasurementAndDijkstraRound({record: true});
    }
    if (operationStage !== 'rssi_neighbors' && currentPreset !== 'std_net_1' && !pendingConfiguration) {
        const allReachable = Object.values(nodeResults).every(result => result.reachable);
        if (allReachable) disconnectedSinceMs = null;
        else if (disconnectedSinceMs === null) disconnectedSinceMs = simulationTimeMs;
        if (disconnectedSinceMs !== null && simulationTimeMs - disconnectedSinceMs >= FALLBACK_DELAY_MS) {
            fallbackAllToStartConfig('Simulation: Masterpfad dauerhaft ausgefallen; statischer Rückfall auf Netz 1.');
        }
    }
    const remaining = disconnectedSinceMs === null ? 15 : Math.max(0, (FALLBACK_DELAY_MS - simulationTimeMs + disconnectedSinceMs) / 1000);
    for (const node of Object.values(nodesData)) node.leaseRemaining = remaining;
    document.getElementById('lease-timer-val').textContent = `${remaining.toFixed(1)}s`;
    document.getElementById('pilot-status').textContent = `Pilot-Runden: ${pilotRoundCount} (Modell)`;
    if (measured) updateUI();
}

function syncStageControls() {
    const strict = operationStage === 'v1_strict';
    const automatic = operationStage === 'rssi_neighbors';
    document.getElementById('dijkstra-criterion').disabled = strict;
    document.getElementById('topology-preset').disabled = automatic;
    document.getElementById('mode-connect').disabled = strict || automatic;
    document.querySelector('#topology-preset option[value="custom"]').disabled = strict;
    document.getElementById('add-link-bar').hidden = strict || automatic;
    if (strict || automatic) setDragMode('move');
}


function linkKey(u, v) {
    return `${Math.min(u, v)}-${Math.max(u, v)}`;
}

function initializeNetworkOnce() {
    nodeCoords = JSON.parse(JSON.stringify(defaultCoords));
    currentPreset = 'std_net_1';
    targetSollLinks = JSON.parse(JSON.stringify(standardNet1Links));
    cutLinksSet.clear();
    configVersion = 'v1.0 (Standardnetz 1 • Startnetz)';
    document.getElementById('topology-preset').value = 'std_net_1';

    nodesData = {
        0: { id: 0, num: 0, name: 'Master / Zentralrechner (0)', ip: '192.168.1.1', mac: '00:1A:2B:3C:4D:00', txBase: 20, txJitter: 0, txActual: 20, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        1: { id: 1, num: 1, name: 'ESP32 Knoten 1', ip: '192.168.1.101', mac: '24:6F:28:AB:7C:01', txBase: 15, txJitter: 1, txActual: 15, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        2: { id: 2, num: 2, name: 'ESP32 Knoten 2', ip: '192.168.1.102', mac: '24:6F:28:AB:7C:02', txBase: 17, txJitter: 1, txActual: 17, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        3: { id: 3, num: 3, name: 'ESP32 Knoten 3', ip: '192.168.1.103', mac: '24:6F:28:AB:7C:03', txBase: 15, txJitter: 2, txActual: 15, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        4: { id: 4, num: 4, name: 'ESP32 Knoten 4', ip: '192.168.1.104', mac: '24:6F:28:AB:7C:04', txBase: 14, txJitter: 2, txActual: 14, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        5: { id: 5, num: 5, name: 'ESP32 Knoten 5', ip: '192.168.1.105', mac: '24:6F:28:AB:7C:05', txBase: 18, txJitter: 1, txActual: 18, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        6: { id: 6, num: 6, name: 'ESP32 Knoten 6', ip: '192.168.1.106', mac: '24:6F:28:AB:7C:06', txBase: 15, txJitter: 2, txActual: 15, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        7: { id: 7, num: 7, name: 'ESP32 Knoten 7', ip: '192.168.1.107', mac: '24:6F:28:AB:7C:07', txBase: 16, txJitter: 2, txActual: 16, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        8: { id: 8, num: 8, name: 'ESP32 Knoten 8', ip: '192.168.1.108', mac: '24:6F:28:AB:7C:08', txBase: 15, txJitter: 1, txActual: 15, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 },
        9: { id: 9, num: 9, name: 'ESP32 Knoten 9', ip: '192.168.1.109', mac: '24:6F:28:AB:7C:09', txBase: 19, txJitter: 2, txActual: 19, offline: false, interferenceDb: 0, onFallbackNet1: true, leaseRemaining: 15, lastReportRound: 0 }
    };
    roundCount = 0;
    currentLoopStep = 2;
    simulationTimeMs = 0;
    nextMeasurementMs = 1000;
    nextPilotMs = pilotIntervalSec * 1000;
    pilotRoundCount = 0;
    disconnectedSinceMs = null;
    fixedRoutes = pathsFromMaster(targetSollLinks);
    nodeHistory = {};
    roundLabels = [];
    for (const node of Object.values(nodesData)) node.lastReportRound = null;
    syncStageControls();
    closeEdgePopover();
    updateConfigBanner('v1.0 (Standardnetz 1 • Startnetz)', 'emerald', 'Startnetz aktiv (eindeutiges Rückfallziel)', false);
}

function fallbackAllToStartConfig(reasonText = 'Simulation: statischer Rückfall auf Standardnetz 1.') {
    clearTimeout(activationTimer);
    pendingConfiguration = null;
    currentPreset = 'std_net_1';
    targetSollLinks = standardNet1Links.map(link => ({...link}));
    fixedRoutes = pathsFromMaster(targetSollLinks);
    disconnectedSinceMs = null;
    for (const node of Object.values(nodesData)) {
        node.onFallbackNet1 = true;
        node.leaseRemaining = 15;
    }
    document.getElementById('topology-preset').value = currentPreset;
    configVersion = `v${++configRevision} (Rückfall: Netz 1)`;
    closeEdgePopover();
    updateConfigBanner(configVersion, 'amber', reasonText, false);
    statusMessage(reasonText, true);
    // Fault injections survive fallback: loading a topology does not repair a failed radio link.
    runMeasurementAndDijkstraRound();
    updateUI();
}

function applyTopologyPreset(preset, customLinks = null) {
    if (operationStage === 'rssi_neighbors') {
        statusMessage('RSSI-Modus: Partner werden automatisch aus den hörbaren Kandidaten gewählt.', true);
        return false;
    }
    if (!['std_net_1', 'std_net_2', 'custom'].includes(preset)) return false;
    if (pendingConfiguration) {
        document.getElementById('topology-preset').value = pendingConfiguration.preset;
        statusMessage('Ein Topologiewechsel läuft bereits.', true);
        return false;
    }
    if (preset === 'custom' && operationStage === 'v1_strict') {
        document.getElementById('topology-preset').value = currentPreset;
        statusMessage('Version 1 erlaubt ausschließlich die beiden gespeicherten Topologien.', true);
        return false;
    }
    const links = (preset === 'std_net_1' ? standardNet1Links : preset === 'std_net_2' ? standardNet2Links : customLinks || targetSollLinks).map(link => ({...link}));
    if (!topologyFits(links)) {
        document.getElementById('topology-preset').value = currentPreset;
        statusMessage(`Nicht übernommen: Diese vollständige Topologie benötigt N ≥ ${Math.max(...topologyDegrees(links))}.`, true);
        return false;
    }
    if (Object.keys(pathsFromMaster(links)).length !== 10) {
        document.getElementById('topology-preset').value = currentPreset;
        statusMessage('Nicht übernommen: Die Solltopologie muss alle Knoten mit dem Master verbinden.', true);
        return false;
    }
    closeEdgePopover();
    pendingConfiguration = {preset, links};
    document.getElementById('topology-preset').value = preset;
    updateConfigBanner(configVersion, 'cyan', 'Simulation: Konfiguration vorbereitet; Bestätigung steht aus.', currentPreset !== 'std_net_1');
    activationTimer = setTimeout(() => {
        const candidate = pendingConfiguration;
        if (!candidate) return;
        pendingConfiguration = null;
        if (!document.getElementById('simulate-ack-success').checked || Object.values(nodesData).some(node => node.offline) || Object.values(nodeResults).some(result => !result.reachable)) {
            fallbackAllToStartConfig('Simulation: Bestätigung fehlt oder Knoten nicht erreichbar; Rückfall auf Netz 1.');
            return;
        }
        currentPreset = candidate.preset;
        targetSollLinks = candidate.links;
        fixedRoutes = pathsFromMaster(targetSollLinks);
        disconnectedSinceMs = null;
        for (const node of Object.values(nodesData)) { node.onFallbackNet1 = currentPreset === 'std_net_1'; node.leaseRemaining = 15; }
        configVersion = `v${++configRevision} (${currentPreset === 'std_net_1' ? 'Netz 1' : currentPreset === 'std_net_2' ? 'Netz 2' : 'Experiment'})`;
        runMeasurementAndDijkstraRound();
        if (Object.values(nodeResults).some(result => !result.reachable)) {
            fallbackAllToStartConfig('Simulation: Prüfung der neuen Masterpfade fehlgeschlagen; Rückfall auf Netz 1.');
            return;
        }
        updateConfigBanner(configVersion, 'emerald', 'Im Modell bestätigt und aktiviert.', currentPreset !== 'std_net_1');
        statusMessage('Topologie im Modell aktiviert. Keine Übertragung an Backend oder ESP32.');
        updateUI();
    }, 400);
    return true;
}

function changeOperationStage(stage) {
    if (!['v1_strict', 'v2_optimize', 'rssi_neighbors'].includes(stage)) return;
    if (pendingConfiguration) {
        document.getElementById('operation-stage').value = operationStage;
        statusMessage('Stufenwechsel erst nach Abschluss des Topologiewechsels möglich.', true);
        return;
    }
    if (stage !== 'rssi_neighbors' && (!topologyFits(targetSollLinks) || !topologyFits(standardNet1Links))) {
        document.getElementById('operation-stage').value = operationStage;
        statusMessage('Stufenwechsel nicht möglich: N reicht für die festen Test- und Rückfalltopologien nicht aus.', true);
        return;
    }
    operationStage = stage;
    disconnectedSinceMs = null;
    if (stage === 'v1_strict' && currentPreset === 'custom') fallbackAllToStartConfig('Simulation: Rückkehr zu Version 1 und Starttopologie.');
    syncStageControls();
    runMeasurementAndDijkstraRound();
    updateUI();
    if (stage === 'rssi_neighbors') {
        updateConfigBanner('RSSI-Netz (lokales Modell)', 'cyan', 'Automatische Partnerwahl; keine verteilte Konfigurationsaktivierung.', false);
        updateRssiSelectionStatus();
    } else {
        updateConfigBanner(configVersion, 'emerald', 'Feste Testkonfiguration bzw. lokale Experimentvorschau.', currentPreset !== 'std_net_1');
        statusMessage(stage === 'v1_strict' ? 'Version 1: feste Topologien und vorgegebene Modellpfade.' : 'Experiment: lokale Heuristik und Dijkstra-Vorschau; ersetzt keinen Backend-Optimierer.');
    }
}

function updateRssiSelectionStatus() {
    if (operationStage !== 'rssi_neighbors' || !rssiSelection) return;
    const missing = Object.values(nodeResults).filter(result => !result.reachable).length;
    const isolated = rssiSelection.isolatedIds;
    const detail = isolated.length ? ` Ohne direkten Partner: ${isolated.join(', ')} (Funklage/N-Konflikt).` : '';
    statusMessage(`RSSI-Modell: direkte Partner ≤ ${maxPartnersN}; zuerst Anbindung, dann stärkere Links. ${missing} Knoten ohne Masterpfad.${detail}`, Boolean(missing || isolated.length));
}

function updatePilotInterval(value) {
    const seconds = Number(value);
    if (![0.5, 1, 2, 5].includes(seconds)) return;
    pilotIntervalSec = seconds;
    nextPilotMs = simulationTimeMs + seconds * 1000;
    document.getElementById('ber-pilot-label').textContent = `${seconds.toFixed(1)}s`;
    runMeasurementAndDijkstraRound();
    updateUI();
}

function updateConfigBanner(versionText, color, statusMsg, showLease) {
    const badge = document.getElementById('config-version-badge');
    const status = document.getElementById('config-ack-status');
    const leaseBadge = document.getElementById('lease-status-badge');
    badge.innerText = versionText;
    status.innerText = statusMsg;

    if (showLease) {
        leaseBadge.classList.remove('hidden');
    } else {
        leaseBadge.classList.add('hidden');
    }

    if (color === 'amber') {
        badge.className = 'px-2 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-600 font-bold';
        status.className = 'text-amber-300 font-bold';
    } else if (color === 'cyan') {
        badge.className = 'px-2 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-700 font-bold';
        status.className = 'text-slate-300';
    } else {
        badge.className = 'px-2 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-700/60 font-bold';
        status.className = 'text-slate-400';
    }
}

window.addEventListener('DOMContentLoaded', () => {
    initializeNetworkOnce();
    buildSvgNodes();
    setupSvgDragAndDrop();
    initGlobalLatencyChart();
    initSelectedNodeCharts();
    runMeasurementAndDijkstraRound({record: true});
    selectNode(9);
    startRealtimeControlLoop();

    document.getElementById('btn-toggle-sim').addEventListener('click', toggleSimulation);

    document.getElementById('stress-slider').addEventListener('input', (e) => {
        stressFactor = parseInt(e.target.value);
        document.getElementById('stress-val').innerText = `${stressFactor} Pkts/s`;
        runMeasurementAndDijkstraRound();
        updateUI();
    });

    document.getElementById('dijkstra-criterion').addEventListener('change', (e) => {
        dijkstraCriterion = e.target.value;
        runMeasurementAndDijkstraRound();
        updateUI();
    });

    document.getElementById('max-partners-n').addEventListener('change', (e) => {
        const requested = Number(e.target.value);
        if (pendingConfiguration || !Number.isInteger(requested) || requested < 1 || requested > 9 ||
            (operationStage !== 'rssi_neighbors' && (!topologyFits(targetSollLinks, requested) || !topologyFits(standardNet1Links, requested)))) {
            e.target.value = maxPartnersN;
            statusMessage('N nicht übernommen: aktive und statische Rückfalltopologie müssen die Grenze für alle Knoten einhalten.', true);
            return;
        }
        maxPartnersN = requested;
        e.target.value = maxPartnersN;
        statusMessage(`Nachbargrenze N=${maxPartnersN} für alle Knoten einschließlich Master.`);
        runMeasurementAndDijkstraRound();
        updateUI();
    });

    document.getElementById('toggle-audible').addEventListener('change', (e) => {
        showAudible = e.target.checked;
        updateUI();
    });

    document.getElementById('tx-power-slider').addEventListener('input', (e) => {
        if (selectedNodeId === 0) return;
        nodesData[selectedNodeId].txBase = parseInt(e.target.value);
        nodesData[selectedNodeId].txActual = nodesData[selectedNodeId].txBase;
        document.getElementById('tx-base-val').innerText = `${e.target.value} dBm`;
        runMeasurementAndDijkstraRound();
        updateUI();
    });

    document.getElementById('tx-jitter-slider').addEventListener('input', (e) => {
        if (selectedNodeId === 0) return;
        nodesData[selectedNodeId].txJitter = parseInt(e.target.value);
        document.getElementById('tx-jitter-val').innerText = `± ${e.target.value} dBm`;
        runMeasurementAndDijkstraRound();
        updateUI();
    });

    document.getElementById('jam-db-slider').addEventListener('input', (e) => {
        const val = parseInt(e.target.value);
        nodesData[selectedNodeId].interferenceDb = val;
        document.getElementById('jam-db-val').innerText = `-${val} dB`;
        runMeasurementAndDijkstraRound();
        updateUI();
    });

    document.getElementById('network-svg').addEventListener('click', (e) => {
        if (!e.target.closest('.edge-hitarea')) {
            closeEdgePopover();
        }
    });
});

function setDragMode(mode) {
    if (mode === 'connect' && operationStage !== 'v2_optimize') return;
    dragMode = mode;
    closeEdgePopover();
    const btnConnect = document.getElementById('mode-connect');
    const btnMove = document.getElementById('mode-move');
    const hint = document.getElementById('drag-hint-text');

    if (mode === 'connect') {
        btnConnect.className = 'px-2 py-0.5 rounded bg-blue-600 text-white font-bold transition flex items-center gap-1';
        btnMove.className = 'px-2 py-0.5 rounded text-slate-400 hover:text-slate-200 transition flex items-center gap-1';
        hint.innerHTML = `<b>Experiment:</b> Ziehen schlägt eine bestätigungspflichtige Topologieänderung vor • <b>Klick auf Verbindung</b> öffnet Untersuchung & Steuerung`;
    } else {
        btnMove.className = 'px-2 py-0.5 rounded bg-blue-600 text-white font-bold transition flex items-center gap-1';
        btnConnect.className = 'px-2 py-0.5 rounded text-slate-400 hover:text-slate-200 transition flex items-center gap-1';
        hint.innerHTML = `<b>Ziehe einen Knoten</b>, um seine Position im Simulationsmodell zu verschieben (ändert modellierte Distanz und RSSI)`;
    }
}

function buildSvgNodes() {
    const nodesLayer = document.getElementById('nodes-layer');
    nodesLayer.innerHTML = '';

    for (let id = 0; id <= 9; id++) {
        const pos = nodeCoords[id];
        const color = nodeColors[id];
        const isMaster = id === 0;

        const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        g.setAttribute('id', `node-${id}`);
        g.setAttribute('transform', `translate(${pos.x}, ${pos.y})`);
        g.setAttribute('class', 'node-draggable');
        g.setAttribute('data-id', id);

        const jamRing = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        jamRing.setAttribute('class', 'node-jam-ring hidden');
        jamRing.setAttribute('cx', '0');
        jamRing.setAttribute('cy', '0');
        jamRing.setAttribute('r', isMaster ? '34' : '30');
        jamRing.setAttribute('fill', 'rgba(245, 158, 11, 0.15)');
        jamRing.setAttribute('stroke', '#f59e0b');
        jamRing.setAttribute('stroke-width', '2');
        jamRing.setAttribute('stroke-dasharray', '4,3');
        g.appendChild(jamRing);

        const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        circle.setAttribute('class', 'node-halo');
        circle.setAttribute('cx', '0');
        circle.setAttribute('cy', '0');
        circle.setAttribute('r', isMaster ? '26' : '22');
        circle.setAttribute('fill', '#0f172a');
        circle.setAttribute('stroke', color);
        circle.setAttribute('stroke-width', '3');
        if (isMaster) circle.setAttribute('filter', 'url(#glow-gateway)');
        g.appendChild(circle);

        const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        text.setAttribute('x', '0');
        text.setAttribute('y', '6');
        text.setAttribute('text-anchor', 'middle');
        text.setAttribute('fill', color);
        text.setAttribute('font-size', isMaster ? '18' : '16');
        text.setAttribute('font-family', 'JetBrains Mono');
        text.setAttribute('font-weight', 'bold');
        text.textContent = id;
        g.appendChild(text);

        const badge = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        badge.setAttribute('class', 'node-tx-badge');
        badge.setAttribute('x', '0');
        badge.setAttribute('y', isMaster ? '-32' : '34');
        badge.setAttribute('text-anchor', 'middle');
        badge.setAttribute('fill', isMaster ? '#38bdf8' : '#94a3b8');
        badge.setAttribute('font-size', isMaster ? '10' : '9');
        badge.setAttribute('font-family', 'JetBrains Mono');
        badge.textContent = isMaster ? 'MASTER (0)' : `${nodesData[id].txBase} dBm`;
        g.appendChild(badge);

        nodesLayer.appendChild(g);
    }
}

function setupSvgDragAndDrop() {
    const svg = document.getElementById('network-svg');
    const tempLine = document.getElementById('temp-drag-line');

    function getSvgCoords(evt) {
        const pt = svg.createSVGPoint();
        pt.x = evt.clientX;
        pt.y = evt.clientY;
        return pt.matrixTransform(svg.getScreenCTM().inverse());
    }

    function findNodeAtSvgCoords(coords) {
        let closestId = null;
        let minDist = 30; // großzügiger Fangradius für einfaches Drag & Drop
        for (let id = 0; id <= 9; id++) {
            const pos = nodeCoords[id];
            const d = Math.hypot(pos.x - coords.x, pos.y - coords.y);
            if (d <= minDist) {
                minDist = d;
                closestId = id;
            }
        }
        return closestId;
    }

    svg.addEventListener('pointerdown', (e) => {
        const nodeGroup = e.target.closest('.node-draggable');
        if (!nodeGroup) return;
        if (e.button !== 0) return;
        e.preventDefault();
        svg.setPointerCapture(e.pointerId);
        closeEdgePopover();

        const id = parseInt(nodeGroup.getAttribute('data-id'));
        draggingNodeId = id;
        isDragging = false;

        if (dragMode === 'connect') {
            const startPos = nodeCoords[id];
            tempLine.setAttribute('x1', startPos.x);
            tempLine.setAttribute('y1', startPos.y);
            tempLine.setAttribute('x2', startPos.x);
            tempLine.setAttribute('y2', startPos.y);
            tempLine.classList.remove('hidden');
        }
    });

    window.addEventListener('pointermove', (e) => {
        if (draggingNodeId === null) return;
        const coords = getSvgCoords(e);
        if (Math.hypot(nodeCoords[draggingNodeId].x - coords.x, nodeCoords[draggingNodeId].y - coords.y) > 3) isDragging = true;

        if (dragMode === 'connect') {
            const hoverTarget = findNodeAtSvgCoords(coords);
            if (hoverTarget !== null && hoverTarget !== draggingNodeId) {
                tempLine.setAttribute('x2', nodeCoords[hoverTarget].x);
                tempLine.setAttribute('y2', nodeCoords[hoverTarget].y);
                tempLine.setAttribute('stroke', '#10b981');
                tempLine.setAttribute('stroke-width', '4');
            } else {
                tempLine.setAttribute('x2', coords.x);
                tempLine.setAttribute('y2', coords.y);
                tempLine.setAttribute('stroke', '#38bdf8');
                tempLine.setAttribute('stroke-width', '2.5');
            }
        } else if (dragMode === 'move') {
            const clampedX = Math.max(40, Math.min(860, coords.x));
            const clampedY = Math.max(35, Math.min(435, coords.y));
            nodeCoords[draggingNodeId] = { x: clampedX, y: clampedY };
            const g = document.getElementById(`node-${draggingNodeId}`);
            if (g) g.setAttribute('transform', `translate(${clampedX}, ${clampedY})`);
            runMeasurementAndDijkstraRound();
            renderTopologySVG();
        }
    });

    svg.addEventListener('pointercancel', () => { draggingNodeId = null; isDragging = false; tempLine.classList.add('hidden'); });

    window.addEventListener('pointerup', (e) => {
        if (draggingNodeId === null) return;

        if (dragMode === 'connect') {
            tempLine.classList.add('hidden');
            const coords = getSvgCoords(e);
            const targetId = findNodeAtSvgCoords(coords);

            if (isDragging && targetId !== null && targetId !== draggingNodeId) {
                // Verbindung zwischen beliebigen zwei Knoten aufbauen!
                createOrEnableSollLink(draggingNodeId, targetId);
            } else if (!isDragging) {
                selectNode(draggingNodeId);
            }
        } else if (dragMode === 'move') {
            if (!isDragging) {
                selectNode(draggingNodeId);
            } else {
                updateUI();
            }
        }

        draggingNodeId = null;
        isDragging = false;
    });
}

// Experimental edits follow the same validation and confirmation process as presets.
function createOrEnableSollLink(u, v) {
    if (operationStage === 'rssi_neighbors') return applyTopologyPreset('custom');
    if (operationStage === 'v1_strict') {
        statusMessage('Nicht freigegeben: In Version 1 wird die vollständige Topologie über die Auswahl gewechselt.', true);
        return false;
    }
    if (!Number.isInteger(u) || !Number.isInteger(v) || !nodesData[u] || !nodesData[v] || u === v) return false;
    const key = linkKey(u, v);
    const links = targetSollLinks.map(link => ({...link}));
    if (!links.some(link => linkKey(link.u, link.v) === key)) links.push({u: Math.min(u, v), v: Math.max(u, v)});
    // N is a user-defined limit and is never silently increased.
    return applyTopologyPreset('custom', links);
}

function openEdgePopover(evt, edgeObj) {
    evt.stopPropagation();
    activePopoverEdge = { u: edgeObj.u, v: edgeObj.v };
    updateEdgeInspectorPanels(edgeObj);

    const wrapper = document.getElementById('canvas-wrapper');
    const rect = wrapper.getBoundingClientRect();
    const popover = document.getElementById('edge-action-popover');

    let left = evt.clientX - rect.left + 12;
    let top = evt.clientY - rect.top + 12;
    if (left + 295 > rect.width) left = rect.width - 300;
    if (top + 190 > rect.height) top = rect.height - 195;

    popover.style.left = `${Math.max(10, left)}px`;
    popover.style.top = `${Math.max(10, top)}px`;
    popover.classList.remove('hidden');
    renderTopologySVG();
}

function updateEdgeInspectorPanels(edgeObj) {
    const labelU = edgeObj.u === 0 ? 'Master (0)' : 'Knoten ' + edgeObj.u;
    const labelV = edgeObj.v === 0 ? 'Master (0)' : 'Knoten ' + edgeObj.v;
    const titleText = `${labelU} ↔ ${labelV}`;

    document.getElementById('popover-edge-title').innerText = titleText;
    document.getElementById('side-edge-title').innerHTML = `<i class="fa-solid fa-magnifying-glass-chart mr-1.5"></i>${titleText}`;

    let statusLabel = 'Hörbar (nicht verbunden)';
    let statusColor = 'text-slate-400';
    if (edgeObj.cut) {
        statusLabel = 'Ausgeschaltet (rot gestrichelt)';
        statusColor = 'text-rose-400 font-bold';
    } else if (edgeObj.nodeOffline) {
        statusLabel = 'Knoten abgeschaltet';
        statusColor = 'text-rose-400';
    } else if (edgeObj.isRoutingActive) {
        statusLabel = 'Bestätigter Routingpartner (Modell)';
        statusColor = 'text-blue-400 font-bold';
    } else if (edgeObj.isAllowedPartner) {
        statusLabel = 'Verbunden (Grün)';
        statusColor = 'text-emerald-400 font-bold';
    } else if (edgeObj.signalLost) {
        statusLabel = 'Signal im Modell nicht nutzbar';
        statusColor = 'text-rose-400';
    } else if (edgeObj.inSoll) {
        statusLabel = `Blockiert durch N=${maxPartnersN}`;
        statusColor = 'text-amber-400';
    }

    document.getElementById('popover-edge-details').innerHTML = `
        <div class="flex justify-between"><span>Zustand:</span><span class="${statusColor}">${statusLabel}</span></div>
        <div class="flex justify-between"><span>RSSI (Pegel):</span><span class="text-slate-100">${edgeObj.isBroken ? '--' : `${edgeObj.u} → ${edgeObj.v}: ${edgeObj.uv.rssi} / ${edgeObj.v} → ${edgeObj.u}: ${edgeObj.vu.rssi} dBm`}</span></div>
        <div class="flex justify-between"><span>Direkte Link-RTT:</span><span class="text-amber-300">${edgeObj.isBroken ? '--' : edgeObj.rtt + ' ms'}</span></div>
        <div class="flex justify-between"><span>Zustellquote:</span><span class="text-cyan-300">${edgeObj.isBroken ? '--' : `${edgeObj.u} → ${edgeObj.v}: ${edgeObj.uv.unique}/${edgeObj.uv.expected}; ${edgeObj.v} → ${edgeObj.u}: ${edgeObj.vu.unique}/${edgeObj.vu.expected}`}</span></div>
        <div class="flex justify-between"><span>Distanz (Karte):</span><span class="text-slate-300">${edgeObj.distanceMeters} m</span></div>
    `;

    // Auch im rechten Seitenpanel anzeigen!
    const sideBox = document.getElementById('sidebar-edge-inspector');
    sideBox.classList.remove('hidden');
    document.getElementById('side-edge-metrics').innerHTML = `
        <div class="bg-slate-950/80 p-1.5 rounded border border-slate-800">
            <div class="text-[8px] text-slate-400">RSSI</div>
            <div class="font-bold text-emerald-400">${edgeObj.isBroken ? '--' : edgeObj.rssi + ' dBm'}</div>
        </div>
        <div class="bg-slate-950/80 p-1.5 rounded border border-slate-800">
            <div class="text-[8px] text-slate-400">Link-RTT</div>
            <div class="font-bold text-amber-400">${edgeObj.isBroken ? '--' : edgeObj.rtt + ' ms'}</div>
        </div>
        <div class="bg-slate-950/80 p-1.5 rounded border border-slate-800">
            <div class="text-[8px] text-slate-400">Zustellung</div>
            <div class="font-bold text-cyan-400">${edgeObj.isBroken ? '--' : edgeObj.deliveryRate + '%'}</div>
        </div>
    `;

    const btnToggle = document.getElementById('popover-btn-toggle');
    const txtToggle = document.getElementById('popover-toggle-text');
    const sideBtnToggle = document.getElementById('side-btn-toggle');
    document.getElementById('popover-btn-delete').disabled = operationStage !== 'v2_optimize';
    document.getElementById('side-btn-delete').disabled = operationStage !== 'v2_optimize';

    if (edgeObj.cut) {
        btnToggle.className = 'w-full px-2.5 py-1.5 rounded-lg bg-emerald-950/80 border border-emerald-600/70 text-emerald-200 hover:bg-emerald-900 transition font-bold flex items-center justify-center gap-1.5';
        txtToggle.innerText = 'Verbindung einschalten';
        sideBtnToggle.innerText = 'Einschalten';
    } else {
        btnToggle.className = 'w-full px-2.5 py-1.5 rounded-lg bg-amber-950/80 border border-amber-600/70 text-amber-200 hover:bg-amber-900 transition font-bold flex items-center justify-center gap-1.5';
        txtToggle.innerText = 'Verbindung ausschalten';
        sideBtnToggle.innerText = 'Ausschalten';
    }
}

function closeEdgePopover() {
    activePopoverEdge = null;
    document.getElementById('edge-action-popover').classList.add('hidden');
    document.getElementById('sidebar-edge-inspector').classList.add('hidden');
    renderTopologySVG();
}

function popoverToggleCut() {
    if (!activePopoverEdge) return;
    toggleLinkCut(activePopoverEdge.u, activePopoverEdge.v);
    const updatedEdge = activePopoverEdge && computedEdges.find(e => linkKey(e.u, e.v) === linkKey(activePopoverEdge.u, activePopoverEdge.v));
    if (updatedEdge) updateEdgeInspectorPanels(updatedEdge);
}

function popoverDeleteEdge() {
    if (!activePopoverEdge) return;
    removeLinkCompletely(activePopoverEdge.u, activePopoverEdge.v);
    closeEdgePopover();
}

// Fault injection does not grant new neighbors or rewrite the selected topology.
function toggleLinkCut(u, v) {
    if (!nodesData[u] || !nodesData[v] || u === v) return;
    const key = linkKey(u, v);
    if (cutLinksSet.has(key)) cutLinksSet.delete(key);
    else cutLinksSet.add(key);
    statusMessage('Simulierter Linkausfall geändert; die freigegebene Solltopologie bleibt erhalten.');
    runMeasurementAndDijkstraRound();
    updateUI();
}

function removeLinkCompletely(u, v) {
    if (operationStage === 'rssi_neighbors') return applyTopologyPreset('custom');
    if (operationStage === 'v1_strict') {
        statusMessage('Version 1: Löschen würde die gespeicherte Topologie verändern und ist gesperrt.', true);
        return false;
    }
    return applyTopologyPreset('custom', targetSollLinks.filter(link => linkKey(link.u, link.v) !== linkKey(u, v)));
}

function addConnectionFromDropdown() {
    const select = document.getElementById('select-new-neighbor');
    const targetId = parseInt(select.value);
    if (!isNaN(targetId) && targetId !== selectedNodeId) {
        createOrEnableSollLink(selectedNodeId, targetId);
    }
}

function toggleNodePower() {
    if (selectedNodeId === 0) return;
    nodesData[selectedNodeId].offline = !nodesData[selectedNodeId].offline;
    runMeasurementAndDijkstraRound();
    updateUI();
}

function toggleNodeInterference() {
    const n = nodesData[selectedNodeId];
    if (n.interferenceDb > 0) {
        n.interferenceDb = 0;
    } else {
        n.interferenceDb = parseInt(document.getElementById('jam-db-slider').value) || 20;
    }
    runMeasurementAndDijkstraRound();
    updateUI();
}

// ECHTZEIT-MESSUNG, SOLL/IST-ABGLEICH & DIJKSTRA BERECHNUNG
function runMeasurementAndDijkstraRound({record = false} = {}) {
    if (record) {
        roundCount++;
        for (let i = 1; i <= 9; i++) {
            const node = nodesData[i];
            node.txActual = Math.max(2, Math.min(20, node.txBase + (Math.random() * 2 - 1) * node.txJitter));
        }
    }
    document.getElementById('round-counter').textContent = roundCount;
    document.getElementById('chart-round-id').textContent = roundCount;
    for (let i = 1; i <= 9; i++) {
        const node = nodesData[i];
        const badge = document.querySelector(`#node-${i} .node-tx-badge`);
        if (badge) {
            badge.textContent = node.offline ? 'OFFLINE' : `${node.txActual.toFixed(1)} dBm`;
            badge.setAttribute('fill', node.offline ? '#ef4444' : node.interferenceDb ? '#f59e0b' : '#94a3b8');
        }
    }
    const pairs = new Map();
    [...physicalAudiblePairs.map(([u, v]) => ({u, v})), ...targetSollLinks, ...standardNet1Links].forEach(({u, v}) => pairs.set(linkKey(u, v), {u: Math.min(u, v), v: Math.max(u, v)}));
    const allowed = new Set(targetSollLinks.map(link => linkKey(link.u, link.v)));
    const stressPenalty = Math.max(0, stressFactor - 10) * 0.35;
    computedEdges = [...pairs].map(([key, {u, v}]) => {
        const distance = Math.hypot(nodeCoords[u].x - nodeCoords[v].x, nodeCoords[u].y - nodeCoords[v].y);
        const factor = Math.max(0.6, distance / 260);
        function direction(sender, receiver) {
            const rssi = Math.round(-44 - factor * 16 + (nodesData[sender].txActual - 15) * 1.4 - nodesData[receiver].interferenceDb);
            const probability = Math.max(0, Math.min(1, 1 - Math.max(0, -65 - rssi) * 0.018 - stressFactor * 0.0006));
            const expected = stressFactor;
            const unique = Math.round(expected * probability);
            return {rssi, expected, unique, deliveryRate: 100 * unique / expected};
        }
        const uv = direction(u, v), vu = direction(v, u);
        const nodeOffline = nodesData[u].offline || nodesData[v].offline;
        const signalLost = uv.rssi < -90 || vu.rssi < -90 || !uv.unique || !vu.unique;
        const cut = cutLinksSet.has(key);
        const isBroken = cut || nodeOffline || signalLost;
        const rssi = Math.min(uv.rssi, vu.rssi);
        const rtt = Math.max(3, Math.round(factor * 8 + Math.max(0, -65 - rssi) * 0.65 + stressPenalty + 0.3 / pilotIntervalSec));
        return {u, v, key, uv, vu, distanceMeters: Math.round(distance * 0.12), cut, nodeOffline, signalLost, isBroken,
            inSoll: operationStage !== 'rssi_neighbors' && allowed.has(key), rssi, rtt, deliveryRate: Math.min(uv.deliveryRate, vu.deliveryRate),
            simThroughput: null, simBer: null, isAllowedPartner: false, isRoutingActive: false};
    });
    if (operationStage === 'rssi_neighbors') {
        // Central topology calculation in the browser's backend model.
        // Simulated ESP32 nodes report all observations; they do not select peers.
        rssiSelection = selectRssiNeighbors(computedEdges, Object.values(nodesData).filter(node => !node.offline).map(node => node.id), maxPartnersN);
        for (const edge of rssiSelection.edges) edge.isAllowedPartner = true;
    } else {
        rssiSelection = null;
        const degrees = Array(10).fill(0);
        const candidates = computedEdges.filter(edge => !edge.isBroken && (edge.inSoll || operationStage === 'v2_optimize'));
        candidates.sort((a, b) => Number(b.inSoll) - Number(a.inSoll) || b.rssi - a.rssi || a.key.localeCompare(b.key));
        for (const edge of candidates) {
            if (degrees[edge.u] < maxPartnersN && degrees[edge.v] < maxPartnersN) {
                edge.isAllowedPartner = true;
                degrees[edge.u]++; degrees[edge.v]++;
            }
        }
    }
    const active = computedEdges.filter(edge => edge.isAllowedPartner);
    const paths = operationStage === 'v1_strict' ? fixedRoutes : dijkstraPaths(active);
    nodeResults = {0: {reachable: true, bestPath: [0], hopCount: 0, rtt: 0}};
    for (let i = 1; i <= 9; i++) {
        const path = paths[i] || [];
        const pathEdges = path.slice(1).map((v, index) => active.find(edge => edge.key === linkKey(path[index], v)));
        const reachable = !nodesData[i].offline && path.length > 1 && pathEdges.every(Boolean);
        const firstEdge = reachable ? pathEdges[pathEdges.length - 1] : null;
        const rx = firstEdge ? (firstEdge.u === i ? firstEdge.vu : firstEdge.uv) : null;
        const tx = firstEdge ? (firstEdge.u === i ? firstEdge.uv : firstEdge.vu) : null;
        if (reachable) for (const edge of pathEdges) edge.isRoutingActive = true;
        if (record && reachable) {
            nodesData[i].lastReportRound = roundCount;
            nodesData[i].lastReportAtMs = simulationTimeMs;
        }
        nodeResults[i] = {reachable, bestPath: reachable ? path : [i], hopCount: reachable ? path.length - 1 : 0,
            rtt: reachable ? pathEdges.reduce((sum, edge) => sum + edge.rtt, 0) : null,
            firstHopRtt: firstEdge ? firstEdge.rtt : null, rssi: rx ? rx.rssi : null,
            deliveryRate: tx ? Number(tx.deliveryRate.toFixed(1)) : null, simThroughput: null, simBer: null};
    }
    if (record) { nodesData[0].lastReportRound = roundCount; recordRound(); }
    for (let i = 0; i <= 9; i++) {
        const result = nodeResults[i];
        // Internal observed topology for the UI, not a locally chosen candidate list
        // and not a required field in the node's measurement report.
        result.activeNeighbors = active.filter(edge => edge.u === i || edge.v === i).map(edge => edge.u === i ? edge.v : edge.u);
        result.linkMeasurements = computedEdges.filter(edge => (edge.u === i || edge.v === i) && !edge.cut && !edge.nodeOffline)
            .map(edge => {
                const rx = edge.u === i ? edge.vu : edge.uv;
                return {neighbor_id: edge.u === i ? edge.v : edge.u,
                    rx_rssi_mean_dbm: rx.rssi, rx_expected: rx.expected, rx_unique: rx.unique,
                    rx_delivery_ratio: rx.expected > 0 ? rx.unique / rx.expected : null,
                    model_rtt_us: edge.isBroken ? null : edge.rtt * 1000,
                    rtt_median_us: null, rtt_p95_us: null, rtt_samples: null,
                    rtt_status: edge.isBroken ? 'no_return_path' : 'modeled',
                    goodput_bps: null, ber: null, data_origin: 'simulated_model'};
            })
            .filter(link => link.rx_rssi_mean_dbm >= -90 && link.rx_unique > 0)
            .sort((a, b) => b.rx_rssi_mean_dbm - a.rx_rssi_mean_dbm || a.neighbor_id - b.neighbor_id);
        result.nextHopToMaster = i !== 0 && result.reachable ? result.bestPath.at(-2) : null;
    }
    updateRssiSelectionStatus();
    if (activePopoverEdge) {
        const edge = computedEdges.find(edge => edge.key === linkKey(activePopoverEdge.u, activePopoverEdge.v));
        if (edge) updateEdgeInspectorPanels(edge);
    }
    if (globalChart) {
        globalChart.data.labels = roundLabels.slice();
        globalChart.data.datasets.forEach((dataset, index) => dataset.data = (nodeHistory[index + 1] || []).map(sample => sample.rtt));
        globalChart.update('none');
    }
}

function renderTopologySVG() {
    const edgesLayer = document.getElementById('edges-layer');
    const hitAreasLayer = document.getElementById('edge-hitareas-layer');
    const visibleKeys = new Set();
    edgesLayer.innerHTML = '';

    const selectedPath = (selectedNodeId !== 0 && nodeResults[selectedNodeId]) ? nodeResults[selectedNodeId].bestPath : [];
    const selectedEdges = new Set(selectedPath.slice(1).map((v, i) => linkKey(selectedPath[i], v)));

    computedEdges.forEach(e => {
        // Nur relevante Verbindungen zeichnen (aktive, Soll-Links, ausgeschaltete, oder optional hörbare)
        if (!e.isRoutingActive && !e.isAllowedPartner && !e.inSoll && !e.cut && !showAudible) return;

        const p1 = nodeCoords[e.u];
        const p2 = nodeCoords[e.v];
        const isPopoverTarget = activePopoverEdge && ((activePopoverEdge.u === e.u && activePopoverEdge.v === e.v) || (activePopoverEdge.u === e.v && activePopoverEdge.v === e.u));

        if (e.cut) {
            // AUSGESCHALTET -> ROT GESTRICHELT
            const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            line.setAttribute('x1', p1.x);
            line.setAttribute('y1', p1.y);
            line.setAttribute('x2', p2.x);
            line.setAttribute('y2', p2.y);
            line.setAttribute('stroke', '#ef4444');
            line.setAttribute('stroke-width', isPopoverTarget ? '3.5' : '2');
            line.setAttribute('stroke-dasharray', '6,5');
            line.setAttribute('opacity', '0.9');
            edgesLayer.appendChild(line);

            const midX = (p1.x + p2.x) / 2;
            const midY = (p1.y + p2.y) / 2;
            const xMark = document.createElementNS('http://www.w3.org/2000/svg', 'text');
            xMark.setAttribute('x', midX);
            xMark.setAttribute('y', midY + 4);
            xMark.setAttribute('text-anchor', 'middle');
            xMark.setAttribute('fill', '#ef4444');
            xMark.setAttribute('font-size', '12');
            xMark.setAttribute('font-family', 'JetBrains Mono');
            xMark.setAttribute('font-weight', 'bold');
            xMark.textContent = '✕';
            edgesLayer.appendChild(xMark);
        } else if (e.nodeOffline) {
            const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            line.setAttribute('x1', p1.x);
            line.setAttribute('y1', p1.y);
            line.setAttribute('x2', p2.x);
            line.setAttribute('y2', p2.y);
            line.setAttribute('stroke', '#334155');
            line.setAttribute('stroke-width', '1.2');
            line.setAttribute('stroke-dasharray', '2,4');
            line.setAttribute('opacity', '0.25');
            edgesLayer.appendChild(line);
        } else if (e.isRoutingActive && selectedEdges.has(e.key)) {
            // DIJKSTRA-VERBINDUNG -> BLAU LEUCHTEND
            let isSelectedEdge = false;
            for (let i = 0; i < selectedPath.length - 1; i++) {
                if ((selectedPath[i] === e.u && selectedPath[i+1] === e.v) || (selectedPath[i] === e.v && selectedPath[i+1] === e.u)) {
                    isSelectedEdge = true;
                    break;
                }
            }

            // 1. Äußerer blauer Leucht-Halo
            const haloLine = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            haloLine.setAttribute('x1', p1.x);
            haloLine.setAttribute('y1', p1.y);
            haloLine.setAttribute('x2', p2.x);
            haloLine.setAttribute('y2', p2.y);
            haloLine.setAttribute('stroke', isSelectedEdge ? '#3b82f6' : '#2563eb');
            haloLine.setAttribute('stroke-width', isSelectedEdge ? '11' : '8');
            haloLine.setAttribute('stroke-linecap', 'round');
            haloLine.setAttribute('opacity', isSelectedEdge ? '0.5' : '0.32');
            haloLine.setAttribute('filter', 'url(#glow-dijkstra-blue)');
            edgesLayer.appendChild(haloLine);

            // 2. Kräftig leuchtende blaue Hauptlinie
            const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            line.setAttribute('x1', p1.x);
            line.setAttribute('y1', p1.y);
            line.setAttribute('x2', p2.x);
            line.setAttribute('y2', p2.y);
            line.setAttribute('stroke', isSelectedEdge ? '#60a5fa' : '#3b82f6');
            line.setAttribute('stroke-width', isSelectedEdge ? '4.5' : '3');
            line.setAttribute('stroke-linecap', 'round');
            line.setAttribute('opacity', '1.0');
            edgesLayer.appendChild(line);
        } else if (e.isAllowedPartner) {
            // BESTEHENDE VERBINDUNG -> GRÜN UND DÜNN (durchgezogen, klar erkennbar)
            const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            line.setAttribute('x1', p1.x);
            line.setAttribute('y1', p1.y);
            line.setAttribute('x2', p2.x);
            line.setAttribute('y2', p2.y);
            line.setAttribute('stroke', isPopoverTarget ? '#fbbf24' : '#34d399');
            line.setAttribute('stroke-width', isPopoverTarget ? '3' : '1.5');
            line.setAttribute('opacity', '0.85');
            edgesLayer.appendChild(line);
        } else {
            // Hörbarer Hintergrund-Nachbar (oder > N)
            const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            line.setAttribute('x1', p1.x);
            line.setAttribute('y1', p1.y);
            line.setAttribute('x2', p2.x);
            line.setAttribute('y2', p2.y);
            line.setAttribute('stroke', isPopoverTarget ? '#fbbf24' : '#475569');
            line.setAttribute('stroke-width', isPopoverTarget ? '2.5' : '1');
            line.setAttribute('stroke-dasharray', '2,4');
            line.setAttribute('opacity', '0.35');
            edgesLayer.appendChild(line);
        }

        // Klickbare Hit-Area für jede Verbindung
        visibleKeys.add(e.key);
        let hitLine = hitAreasLayer.querySelector(`[data-key="${e.key}"]`);
        if (!hitLine) {
            hitLine = document.createElementNS('http://www.w3.org/2000/svg', 'line');
            hitLine.dataset.key = e.key;
            hitLine.addEventListener('click', (evt) => {
                const edge = computedEdges.find(edge => edge.key === hitLine.dataset.key);
                if (edge) openEdgePopover(evt, edge);
            });
            hitAreasLayer.appendChild(hitLine);
        }
        hitLine.setAttribute('x1', p1.x);
        hitLine.setAttribute('y1', p1.y);
        hitLine.setAttribute('x2', p2.x);
        hitLine.setAttribute('y2', p2.y);
        hitLine.setAttribute('stroke', 'transparent');
        hitLine.setAttribute('stroke-width', '16');
        hitLine.setAttribute('class', 'edge-hitarea');
        hitLine.innerHTML = `<title>Klicken zum Untersuchen / Ausschalten / Löschen (${e.u} ↔ ${e.v})</title>`;
    });
    for (const hitArea of hitAreasLayer.children) {
        if (!visibleKeys.has(hitArea.dataset.key)) hitArea.setAttribute('display', 'none');
        else hitArea.removeAttribute('display');
    }

    // Knoten-Darstellung aktualisieren
    for (let i = 0; i <= 9; i++) {
        const group = document.getElementById(`node-${i}`);
        if (!group) continue;
        const circle = group.querySelector('.node-halo');
        const jamRing = group.querySelector('.node-jam-ring');
        const n = nodesData[i];

        if (n.offline) {
            group.style.opacity = '0.35';
            circle.setAttribute('stroke', '#ef4444');
        } else {
            group.style.opacity = '1.0';
            circle.setAttribute('stroke', nodeColors[i]);
        }

        if (n.interferenceDb > 0 && !n.offline) {
            jamRing.classList.remove('hidden');
        } else {
            jamRing.classList.add('hidden');
        }

        circle.setAttribute('stroke-width', selectedNodeId === i ? '6' : '3');
    }
}

function selectNode(id) {
    selectedNodeId = id;
    updateUI();
}

function updateUI() {
    renderTopologySVG();
    const nData = nodesData[selectedNodeId];
    const nColor = nodeColors[selectedNodeId];

    document.getElementById('selected-node-title').innerText = nData.name;
    document.getElementById('selected-node-num').innerText = nData.num;
    document.getElementById('ctrl-node-num').innerText = nData.num;
    document.getElementById('conn-node-num').innerText = nData.num;
    document.getElementById('selected-node-sub').innerText = `Simulierte MAC: ${nData.mac}`;
    document.getElementById('node-report-round').innerText = nData.lastReportRound === null ? 'keiner' : `${nData.lastReportRound}${nodeResults[selectedNodeId]?.reachable ? '' : ' • veraltet'}`;

    const cfgTag = document.getElementById('selected-node-config-tag');
    if (nData.onFallbackNet1) {
        cfgTag.innerText = currentPreset === 'std_net_1' ? 'Standardnetz 1' : 'Rückfall: Standardnetz 1';
        cfgTag.className = currentPreset === 'std_net_1' ? 'text-[9px] text-emerald-400 mt-0.5 block' : 'text-[9px] text-amber-400 font-bold mt-0.5 block';
    } else {
        cfgTag.innerText = `Sollnetz aktiv (Lease: ${nData.leaseRemaining}s)`;
        cfgTag.className = 'text-[9px] text-cyan-400 mt-0.5 block';
    }

    const iconContainer = document.getElementById('selected-icon');
    iconContainer.innerText = nData.num;
    iconContainer.style.color = nColor;
    iconContainer.style.borderColor = nColor;
    iconContainer.style.backgroundColor = `${nColor}15`;

    const btnPower = document.getElementById('btn-toggle-node-power');
    const txtPower = document.getElementById('txt-node-power');
    if (selectedNodeId === 0) {
        btnPower.disabled = true;
        btnPower.className = 'px-2.5 py-2 rounded-lg border text-xs font-bold opacity-40 cursor-not-allowed flex items-center justify-center gap-1.5 bg-slate-800 border-slate-700 text-slate-400';
        txtPower.innerText = 'Master (Immer AN)';
    } else {
        btnPower.disabled = false;
        if (nData.offline) {
            btnPower.className = 'px-2.5 py-2 rounded-lg border text-xs font-bold transition flex items-center justify-center gap-1.5 bg-rose-950/80 border-rose-600 text-rose-300 hover:bg-rose-900/80';
            txtPower.innerText = 'Knoten AUS (Starten)';
        } else {
            btnPower.className = 'px-2.5 py-2 rounded-lg border text-xs font-bold transition flex items-center justify-center gap-1.5 bg-emerald-950/60 border-emerald-700/60 text-emerald-300 hover:bg-emerald-900/60';
            txtPower.innerText = 'Knoten AN';
        }
    }

    const btnJam = document.getElementById('btn-toggle-node-jam');
    const txtJam = document.getElementById('txt-node-jam');
    const jamBox = document.getElementById('jam-strength-box');
    if (nData.interferenceDb > 0) {
        btnJam.className = 'px-2.5 py-2 rounded-lg border text-xs font-bold transition flex items-center justify-center gap-1.5 bg-amber-950/80 border-amber-500 text-amber-300 hover:bg-amber-900/80';
        txtJam.innerText = `Störung: AN (-${nData.interferenceDb}dB)`;
        jamBox.classList.remove('hidden');
        document.getElementById('jam-db-slider').value = nData.interferenceDb;
        document.getElementById('jam-db-val').innerText = `-${nData.interferenceDb} dB`;
    } else {
        btnJam.className = 'px-2.5 py-2 rounded-lg border text-xs font-bold transition flex items-center justify-center gap-1.5 bg-slate-800/80 border-slate-700 text-slate-300 hover:bg-slate-700';
        txtJam.innerText = 'Funkstörung: AUS';
        jamBox.classList.add('hidden');
    }

    const txBox = document.getElementById('node-tx-settings-box');
    document.getElementById('tx-power-slider').disabled = selectedNodeId === 0;
    document.getElementById('tx-jitter-slider').disabled = selectedNodeId === 0;
    if (selectedNodeId === 0) {
        txBox.style.opacity = '0.5';
        document.getElementById('tx-current-display').innerText = '20.0 dBm (Master)';
    } else {
        txBox.style.opacity = '1.0';
        document.getElementById('tx-power-slider').value = nData.txBase;
        document.getElementById('tx-base-val').innerText = `${nData.txBase} dBm`;
        document.getElementById('tx-jitter-slider').value = nData.txJitter;
        document.getElementById('tx-jitter-val').innerText = `± ${nData.txJitter} dBm`;
        document.getElementById('tx-current-display').innerText = `${nData.txActual.toFixed(1)} dBm`;
    }

    // Dropdown für neue Verbindungen (alle Knoten 0..9 wählbar!)
    const selectNeighbor = document.getElementById('select-new-neighbor');
    const currentVal = selectNeighbor.value;
    const sollConnectedIds = new Set(targetSollLinks.filter(l => l.u === selectedNodeId || l.v === selectedNodeId).map(l => l.u === selectedNodeId ? l.v : l.u));
    const optionIds = Array.from({length: 10}, (_, id) => id).filter(id => id !== selectedNodeId && !sollConnectedIds.has(id));
    if (JSON.stringify([...selectNeighbor.options].map(option => Number(option.value))) !== JSON.stringify(optionIds)) {
        selectNeighbor.innerHTML = '';
        for (const id of optionIds) {
            const opt = document.createElement('option');
            opt.value = id;
            opt.textContent = id === 0 ? 'Master (Knoten 0)' : `ESP32 Knoten ${id}`;
            selectNeighbor.appendChild(opt);
        }
    }
    if (currentVal && [...selectNeighbor.options].some(o => o.value === currentVal)) {
        selectNeighbor.value = currentVal;
    }

    // Verbindungstabelle (zeigt Soll-Verbindungen + hörbare Scan-Nachbarn, klickbar zum Untersuchen!)
    const tbody = document.getElementById('neighbor-table-body');
    const myLinks = computedEdges.filter(e => (e.u === selectedNodeId || e.v === selectedNodeId) && (e.inSoll || e.isAllowedPartner || e.cut || showAudible));
    const allowedCount = myLinks.filter(e => !e.isBroken && e.isAllowedPartner).length;
    const limitMax = maxPartnersN;
    document.getElementById('partner-limit-status').innerText = `Aktiv: ${allowedCount} / ${limitMax}`;

    myLinks.forEach(e => {
        const other = e.u === selectedNodeId ? e.v : e.u;
        let tr = tbody.querySelector(`tr[data-key="${e.key}"]`);
        if (!tr) {
            tr = document.createElement('tr');
            tr.dataset.key = e.key;
            for (let column = 0; column < 4; column++) tr.appendChild(document.createElement('td'));
            tbody.appendChild(tr);
        }
        tr.className = 'hover:bg-slate-800/60 cursor-pointer';
        tr.onclick = (evt) => {
            if (!evt.target.closest('button')) {
                activePopoverEdge = { u: e.u, v: e.v };
                updateEdgeInspectorPanels(e);
                renderTopologySVG();
            }
        };

        let statusTag = `<span class="px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">Hörbar</span>`;
        if (e.cut) {
            statusTag = `<span class="px-1.5 py-0.5 rounded bg-rose-950 text-rose-400 border border-rose-700/50 font-bold">Ausgeschaltet</span>`;
        } else if (e.nodeOffline) {
            statusTag = `<span class="px-1.5 py-0.5 rounded bg-slate-900 text-slate-500">Knoten AUS</span>`;
        } else if (e.isRoutingActive) {
            statusTag = `<span class="px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-600/60 font-bold">Routingpartner</span>`;
        } else if (e.isAllowedPartner) {
            statusTag = `<span class="px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-700/50">Verbunden (Grün)</span>`;
        } else if (e.inSoll) {
            statusTag = `<span class="px-1.5 py-0.5 rounded bg-amber-950 text-amber-400 border border-amber-700/50">Blockiert (>N)</span>`;
        }

        const received = e.u === selectedNodeId ? e.vu : e.uv;
        const sent = e.u === selectedNodeId ? e.uv : e.vu;
        const rowHtml = `
            <td class="p-1.5 font-bold text-slate-200">${other === 0 ? 'Master (0)' : 'Knoten ' + other}</td>
            <td class="p-1.5">${statusTag}</td>
            <td class="p-1.5 text-slate-300">${e.isBroken ? '--' : `${received.rssi} dBm / ${e.rtt}ms / ${sent.unique}/${sent.expected}`}</td>
            <td class="p-1.5 text-right space-x-1">
                <button onclick="toggleLinkCut(${e.u}, ${e.v})" class="px-1.5 py-0.5 rounded border ${e.cut ? 'bg-emerald-950/70 border-emerald-700 text-emerald-300' : 'bg-amber-950/70 border-amber-700 text-amber-300'}" title="${e.cut ? 'Verbindung einschalten' : 'Verbindung ausschalten'}">
                    <i class="fa-solid ${e.cut ? 'fa-power-off' : 'fa-link-slash'}"></i>
                </button>
                ${operationStage !== 'v2_optimize' ? '' : e.inSoll ? `<button onclick="removeLinkCompletely(${e.u}, ${e.v})" class="px-1.5 py-0.5 rounded bg-rose-950/60 border border-rose-800/60 text-rose-300 hover:bg-rose-900" title="Verbindung löschen"><i class="fa-solid fa-trash-can"></i></button>` : `<button onclick="createOrEnableSollLink(${e.u}, ${e.v})" class="px-1.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-800/60 text-emerald-300 hover:bg-emerald-900" title="Verbindung aufbauen"><i class="fa-solid fa-plus"></i></button>`}
            </td>
        `;
        const template = document.createElement('template');
        template.innerHTML = `<table><tbody><tr>${rowHtml}</tr></tbody></table>`;
        const cells = template.content.querySelector('tr').children;
        for (let column = 0; column < 4; column++) {
            const cell = tr.children[column];
            cell.className = cells[column].className;
            if (cell.innerHTML !== cells[column].innerHTML) cell.innerHTML = cells[column].innerHTML;
        }
    });
    const rowKeys = new Set(myLinks.map(edge => edge.key));
    for (const row of [...tbody.children]) if (!rowKeys.has(row.dataset.key)) row.remove();

    updateSelectedCharts();
    if (selectedNodeId === 0) {
        document.getElementById('selected-status-badge').innerText = 'Master (Seriell)';
        document.getElementById('val-latency').innerText = '0 ms';
        document.getElementById('val-direct-rtt').innerText = 'Backend nicht angebunden';
        document.getElementById('val-rssi').innerText = 'Master';
        document.getElementById('val-delivery').innerText = 'n. v.';
        document.getElementById('val-throughput').innerText = 'n. v. (Platzhalter)';
        document.getElementById('val-ber').innerText = 'n. v. (Platzhalter)';
        document.getElementById('val-hop-count').innerText = '0';
        document.getElementById('path-visualizer').innerHTML = `<span class="text-blue-400">Zentraler Master-Knoten (Serielle Schnittstelle zum Backend)</span>`;
        return;
    }

    const res = nodeResults[selectedNodeId];
    if (!res) return;

    document.getElementById('selected-status-badge').innerText = nData.offline ? 'ABGESCHALTET' : (res.reachable ? `Online (${res.hopCount} Hops)` : computedEdges.some(e => e.isAllowedPartner && (e.u === selectedNodeId || e.v === selectedNodeId)) ? 'Lokal verbunden • kein Masterpfad' : 'Isoliert • Wiederverbindung im Modell');
    document.getElementById('val-latency').innerText = res.reachable ? `${res.rtt} ms` : 'n. v. (kein Pfad)';
    document.getElementById('val-direct-rtt').innerText = res.reachable ? `1. Hop: ${res.firstHopRtt} ms` : '1. Hop: --';
    document.getElementById('val-rssi').innerText = res.reachable ? `${res.rssi} dBm` : '--';
    document.getElementById('val-delivery').innerText = res.reachable ? `${res.deliveryRate}%` : 'n. v.';
    document.getElementById('val-hop-count').innerText = res.hopCount;

    const elThru = document.getElementById('val-throughput');
    const elBer = document.getElementById('val-ber');
    elThru.innerText = 'n. v. (Platzhalter)';
    elThru.className = 'text-[11px] font-bold text-slate-400 mt-0.5';
    elBer.innerText = 'n. v. (Platzhalter)';
    elBer.className = 'text-[11px] font-bold text-slate-400 mt-0.5';

    const pathContainer = document.getElementById('path-visualizer');
    pathContainer.innerHTML = '';
    if (nData.offline) {
        pathContainer.innerHTML = `<span class="text-rose-400"><i class="fa-solid fa-power-off mr-1"></i>Knoten ist abgeschaltet.</span>`;
    } else if (res.reachable) {
        [...res.bestPath].reverse().forEach((stepNum, idx) => {
            const stepColor = nodeColors[stepNum] || '#38bdf8';
            const badge = document.createElement('span');
            badge.className = 'px-2 py-0.5 rounded border font-mono font-bold text-xs';
            badge.style.backgroundColor = `${stepColor}20`;
            badge.style.borderColor = `${stepColor}80`;
            badge.style.color = stepColor;
            badge.innerText = stepNum === 0 ? 'Master (0)' : `Knoten ${stepNum}`;
            pathContainer.appendChild(badge);

            if (idx < res.bestPath.length - 1) {
                const arrow = document.createElement('i');
                arrow.className = 'fa-solid fa-arrow-right text-blue-400 text-[10px]';
                pathContainer.appendChild(arrow);
            }
        });
    } else {
        pathContainer.innerHTML = `<span class="text-amber-400"><i class="fa-solid fa-triangle-exclamation mr-1"></i>Kein Masterpfad im Modell. Erlaubte Kontakte werden erneut geprüft; Fehlerursache beseitigen oder Rückfall abwarten.</span>`;
    }

}

function startRealtimeControlLoop() {
    let last = performance.now();
    setInterval(() => {
        const now = performance.now();
        const elapsed = Math.min(250, now - last);
        last = now;
        if (!isSimulating) return;
        advanceSimulation(elapsed);
        currentLoopStep = 2 + Math.floor((simulationTimeMs % 1000) / 200);
        document.querySelectorAll('.loop-step').forEach(element => {
            const active = Number(element.dataset.step) === currentLoopStep;
            element.className = 'loop-step px-1.5 py-0.5 rounded ' + (active ? 'bg-blue-500/25 text-blue-300' : 'text-slate-500');
        });
    }, 100);
}

function toggleSimulation() {
    isSimulating = !isSimulating;
    const icon = document.getElementById('sim-icon');
    const text = document.getElementById('sim-text');
    if (isSimulating) {
        icon.className = 'fa-solid fa-pause text-cyan-400';
        text.innerText = 'Simulation läuft';
    } else {
        icon.className = 'fa-solid fa-play text-amber-400';
        text.innerText = 'Simulation pausiert';
    }
}

function initGlobalLatencyChart() {
    const ctx = document.getElementById('allNodesLatencyChart').getContext('2d');
    const datasets = Array.from({length: 9}, (_, i) => {
        const nId = i + 1;
        return {
            label: `K${nId}`,
            data: [],
            borderColor: nodeColors[nId],
            backgroundColor: 'transparent',
            tension: 0.3,
            borderWidth: 2,
            pointRadius: 0
        };
    });

    globalChart = new Chart(ctx, {
        type: 'line',
        data: { labels: [], datasets },
        options: {
            responsive: true, maintainAspectRatio: false, animation: false,
            plugins: { legend: { display: true, position: 'top', labels: { color: '#94a3b8', font: { family: 'JetBrains Mono', size: 9 }, boxWidth: 8 } } },
            scales: {
                x: { grid: { color: 'rgba(255, 255, 255, 0.04)' }, ticks: { color: '#64748b', font: { size: 9 } } },
                y: { grid: { color: 'rgba(255, 255, 255, 0.04)' }, ticks: { color: '#64748b', font: { size: 9 } }, min: 0, suggestedMax: 80 }
            }
        }
    });
}

function initSelectedNodeCharts() {
    chartSelectedLatency = new Chart(document.getElementById('chartSelectedLatency').getContext('2d'), {
        type: 'line',
        data: { labels: [], datasets: [{ data: [], borderColor: nodeColors[9], backgroundColor: 'rgba(239, 68, 68, 0.1)', fill: true, tension: 0.3, borderWidth: 2, pointRadius: 0 }] },
        options: { responsive: true, maintainAspectRatio: false, animation: false, plugins: { legend: { display: false } }, scales: { x: { display: false }, y: { ticks: { color: '#64748b', font: { size: 8 } }, min: 0, suggestedMax: 60 } } }
    });

    chartSelectedRssi = new Chart(document.getElementById('chartSelectedRssi').getContext('2d'), {
        type: 'line',
        data: { labels: [], datasets: [{ data: [], borderColor: '#10b981', backgroundColor: 'rgba(16, 185, 129, 0.1)', fill: true, tension: 0.3, borderWidth: 2, pointRadius: 0 }] },
        options: { responsive: true, maintainAspectRatio: false, animation: false, plugins: { legend: { display: false } }, scales: { x: { display: false }, y: { ticks: { color: '#64748b', font: { size: 8 } }, min: -105, max: -30 } } }
    });

    chartSelectedDelivery = new Chart(document.getElementById('chartSelectedDelivery').getContext('2d'), {
        type: 'line',
        data: { labels: [], datasets: [{ data: [], borderColor: '#38bdf8', backgroundColor: 'rgba(56, 189, 248, 0.1)', fill: true, tension: 0.3, borderWidth: 2, pointRadius: 0 }] },
        options: { responsive: true, maintainAspectRatio: false, animation: false, plugins: { legend: { display: false } }, scales: { x: { display: false }, y: { ticks: { color: '#64748b', font: { size: 8 } }, min: 0, max: 100 } } }
    });
}

function updateSelectedCharts() {
    const samples = nodeHistory[selectedNodeId] || [];
    const result = nodeResults[selectedNodeId];
    const available = result && result.reachable;
    const fields = [
        [chartSelectedLatency, 'rtt', 'graph-latency-val', ' ms'],
        [chartSelectedRssi, 'rssi', 'graph-rssi-val', ' dBm'],
        [chartSelectedDelivery, 'deliveryRate', 'graph-delivery-val', '%'],
    ];
    for (const [chart, field, label, unit] of fields) {
        const value = available && (selectedNodeId !== 0 || field === 'rtt') ? result[field] : null;
        document.getElementById(label).textContent = value === null || value === undefined ? 'n. v.' : `${value}${unit}`;
        if (!chart) continue;
        chart.data.labels = roundLabels.slice();
        chart.data.datasets[0].data = samples.map(sample => sample[field]);
        if (field === 'rtt') chart.data.datasets[0].borderColor = nodeColors[selectedNodeId];
        chart.update('none');
    }
}
