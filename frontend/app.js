'use strict';

// This client renders backend observations. It never generates network metrics.
const $ = id => document.getElementById(id);
const colors = ['#c6d7ee','#6765d5','#4ba2f6','#21cad0','#4de09a','#9be25e','#d9db4f','#f4ba51','#f38b49','#e95d47','#cc485d'];
let state = null, selectedNode = 10, selectedLink = null, selectedBranch = null;
let activeTab = 'total', graphSignature = '', chartSignature = '', inFlight = false;
const charts = {};
const fmt = (value, decimals = 1) => value === null || value === undefined ? 'n. v.' : Number(value).toLocaleString('de-DE',{maximumFractionDigits:decimals});
const escapeHtml = value => String(value).replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const nodeName = id => Number(id) === 0 ? 'M0' : `K${id}`;
const edgeKey = (a,b) => `${Math.min(a,b)}-${Math.max(a,b)}`;

function message(text, error = false) {
  $('status').textContent = text;
  $('status').style.color = error ? '#f1c66c' : '';
}

async function api(path, options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(),5000);
  try {
    const response = await fetch(path,{...options,signal:controller.signal,cache:'no-store'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
    return data;
  } finally { clearTimeout(timeout); }
}

async function sendCommand(type, values = {}) {
  try {
    const result = await api('/api/commands',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({type,request_id:crypto.randomUUID(),...values})});
    message(type === 'set_topology' ? 'Topologiewechsel angefordert. Bereitschaft und Aktivierung werden über das simulierte Netz bestätigt.' : 'Befehl vom Backend angenommen.');
    await pollOnce();
    return result;
  } catch (error) {
    message(error.message,true);
    if (state) syncControls();
    return null;
  }
}

async function pollOnce() {
  if (inFlight) return;
  inFlight = true;
  try {
    const next = await api('/api/state');
    if (!state || next.revision >= state.revision) {
      if (state && next.run_id !== state.run_id) { graphSignature = ''; chartSignature = ''; selectedLink = null; }
      state = next;
      render();
    }
    $('connection').textContent = 'Backend verbunden · vollständig simuliert';
    $('connection').classList.remove('warning');
  } catch (error) {
    $('connection').textContent = 'Backend nicht erreichbar';
    $('connection').classList.add('warning');
    message('Backend nicht erreichbar. „python -m backend“ starten und diese Seite über http://127.0.0.1:8000 öffnen. Vorhandene Werte sind veraltet.',true);
    $('running').disabled = $('step').disabled = true;
  } finally { inFlight = false; }
}

function syncValue(id,value) {
  if (document.activeElement !== $(id)) $(id).value = String(value);
}

function syncControls() {
  syncValue('topology',state.transaction ? state.transaction.target : state.topology_id);
  $('topology').disabled = !!state.transaction;
  $('running').disabled = false;
  $('running').textContent = state.paused ? 'Simulation fortsetzen' : 'Simulation pausieren';
  $('step').disabled = !state.paused;
  syncValue('speed',state.speed);
  syncValue('load',state.settings.packet_rate);
  syncValue('pilot',state.settings.pilot_interval);
  syncValue('seed',state.seed);
  $('ack-success').checked = state.settings.ack_success;
  const node = state.nodes.find(node => node.id === selectedNode);
  syncValue('tx',node.tx_dbm);
  syncValue('jitter',node.jitter_db);
  $('tx-value').textContent = `${fmt(node.tx_dbm)} dBm`;
  $('jitter-value').textContent = `±${fmt(node.jitter_db)} dB`;
  $('node-power').disabled = selectedNode === 0;
  $('node-power').textContent = selectedNode === 0 ? 'Software-Master bleibt aktiv' : node.online ? 'Knoten ausschalten' : 'Knoten einschalten';
  if (!$('node-select').options.length) {
    $('node-select').innerHTML = state.nodes.map(node=>`<option value="${node.id}">${node.id === 0 ? 'Master M0' : `Knoten ${node.id}`}</option>`).join('');
  }
  syncValue('node-select',selectedNode);
}

function render() {
  syncControls();
  $('time').textContent = `t = ${fmt(state.time)} s`;
  $('available').textContent = `${state.nodes.filter(node=>node.id && node.available===1).length} / 10`;
  const latest = state.history.at(-1);
  $('goodput').textContent = latest ? `${fmt(Object.values(latest.goodput).reduce((a,b)=>a+b,0))} kbit/s` : 'n. v. (Anlauf)';
  $('frames').textContent = `${fmt(state.counters.wire_frames || 0,0)} Datagramme`;
  $('wire').textContent = `${fmt((state.counters.wire_bytes || 0)/1000)} kB inkl. Kontrollverkehr`;
  $('configuration').textContent = `${state.topology_id==='topology_a'?'Topologie A':'Topologie B'} · v${state.config_version}`;
  const phases = {preparing:'Vorbereiten',scheduling:'Aktivierung zustellen',activating:'Aktivieren',verifying:'Ergebnisse prüfen'};
  $('config-stage').textContent = state.transaction ? `${phases[state.transaction.phase]} · ${state.transaction.ready.length}/11 bereit` : '2–3 direkte Partner je Gerät · Rückfallziel A';
  renderGraph();
  renderNode();
  renderBranches();
  renderCharts();
  $('retry-count').textContent = `${fmt(state.counters.retry_frames || 0,0)} Wiederholungen`;
  $('traffic-log').innerHTML = [...state.frames].reverse().slice(0,15).map(frame=>`<tr><td>${fmt(frame.time,3)} s</td><td>${nodeName(frame.from)} → ${nodeName(frame.to)}</td><td>${escapeHtml(frame.type)}</td><td>${frame.bytes}</td><td>${frame.retry+1}</td></tr>`).join('');
  $('events').innerHTML = [...state.events].reverse().map(event=>`<li><time>${fmt(event.time,2)} s</time>${escapeHtml(event.text)}</li>`).join('');
}

function renderGraph() {
  const signature = `${state.run_id}:${state.topology_id}:${state.config_version}`;
  if (signature !== graphSignature) {
    graphSignature = signature;
    const positions = new Map(state.nodes.map(node=>[node.id,{x:node.x*10,y:node.y*10}]));
    let html = '';
    for (const link of state.links) {
      const a=positions.get(link.a),b=positions.get(link.b);
      const fraction=link.distance_m>25?.28:.5;
      html += `<g data-link="${link.key}" role="button" tabindex="0" aria-label="Link ${nodeName(link.a)} zu ${nodeName(link.b)} untersuchen"><line class="link" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}"/><line class="hit" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}"/><text class="distance" x="${a.x+(b.x-a.x)*fraction}" y="${a.y+(b.y-a.y)*fraction-7}" text-anchor="middle">${fmt(link.distance_m)} m</text></g>`;
    }
    for (const node of state.nodes) {
      const pos=positions.get(node.id);
      html += `<g class="node" data-node="${node.id}" transform="translate(${pos.x},${pos.y})" role="button" tabindex="0" aria-label="${nodeName(node.id)} auswählen"><circle r="${node.id===0?29:23}" stroke="${colors[node.id]}"/><text class="node-label" y="5">${nodeName(node.id)}</text><text class="node-state" y="43"></text></g>`;
    }
    $('network').innerHTML = html;
  }
  const selected = state.nodes.find(node=>node.id===selectedNode);
  const routeEdges = new Set(selected.route.slice(1).map((node,i)=>edgeKey(selected.route[i],node)));
  for (const link of state.links) {
    const group = $('network').querySelector(`[data-link="${link.key}"]`);
    group.querySelector('.link').classList.toggle('down',!link.up);
    group.querySelector('.link').classList.toggle('route',link.up && routeEdges.has(link.key));
    group.querySelector('.distance').style.display = $('distances').checked ? '' : 'none';
  }
  for (const node of state.nodes) {
    const group=$('network').querySelector(`[data-node="${node.id}"]`);
    group.classList.toggle('selected',node.id===selectedNode);
    group.classList.toggle('offline',!node.online);
    group.querySelector('.node-state').textContent = !node.online?'AUS':`${node.degree} Nachbarn`;
  }
  $('path').textContent = selected.route.map(nodeName).join(' → ');
}

function renderNode() {
  const node = state.nodes.find(node=>node.id===selectedNode);
  const availability = node.available===null?'Noch unbekannt':node.available?'Master bestätigt':'Kein aktueller Masterpfad';
  $('node-summary').innerHTML = `<div><span>STATUS</span><strong>${node.online?availability:'Ausgeschaltet'}</strong></div><div><span>DIREKTE NACHBARN</span><strong>${node.neighbors.map(nodeName).join(', ')}</strong></div><div><span>ENDE-ZU-ENDE-RTT</span><strong>${selectedNode===0?'Referenz':fmt(node.master_rtt_ms,2)+' ms'}</strong></div><div><span>WARTENDE FRAMES</span><strong>${node.queued_frames}</strong></div>`;
  $('report-age').textContent = selectedNode===0?'Eigene Beobachtung des Software-Masters.':node.report_age===null?'Noch kein NODE_REPORT angekommen.':`Berichtsalt.: ${fmt(node.report_age)} s${node.report_age>4?' · veraltet':''}`;
  $('neighbors').innerHTML = node.measurements.length ? node.measurements.map(metric=>`<tr data-link="${edgeKey(selectedNode,metric.neighbor_id)}"><td>${nodeName(metric.neighbor_id)}</td><td>${fmt(metric.distance_m)} m</td><td>${fmt(metric.rx_rssi_dbm)} dBm</td><td>${fmt(metric.rtt_ms,2)} ms</td><td>${fmt(metric.delivery_pct)} %</td></tr>`).join('') : '<tr><td colspan="5">Warte auf Messbericht über das simulierte Netz.</td></tr>';
  const link=state.links.find(link=>link.key===selectedLink);
  $('link-inspector').hidden = !link;
  if (link) {
    $('link-name').textContent = `${nodeName(link.a)} ↔ ${nodeName(link.b)}`;
    $('link-details').textContent = `${fmt(link.distance_m)} m virtuell · RX ${nodeName(link.b)}: ${fmt(link.rssi_ab)} dBm · RX ${nodeName(link.a)}: ${fmt(link.rssi_ba)} dBm · Abbrüche: ${fmt(link.failure_rate_per_min,2)}/min`;
    $('link-toggle').textContent = link.blocked?'Link freigeben':'Linkausfall simulieren';
  }
}

function renderBranches() {
  const options=state.branches.map(branch=>({id:branch.source,label:branch.path.map(nodeName).join(' → ')}));
  const signature=JSON.stringify(options);
  if ($('branch-select').dataset.signature!==signature) {
    $('branch-select').dataset.signature=signature;
    $('branch-select').innerHTML=options.map(item=>`<option value="${item.id}">${escapeHtml(item.label)}</option>`).join('');
    if (!options.some(item=>item.id===selectedBranch)) selectedBranch=options[0]?.id ?? null;
    $('branch-select').value=String(selectedBranch);
  }
}

function makeChart(id,type,unit,{stacked=false,minimum=0,maximum,legend=false}={}) {
  const barLabels={id:'station-values',afterDatasetsDraw(chart){
    if(type!=='bar'||!chart.data.datasets.length)return;
    const context=chart.ctx,values=chart.data.datasets[0].data,meta=chart.getDatasetMeta(0);
    context.save();context.font='11px system-ui';context.textAlign='center';context.textBaseline='bottom';
    values.forEach((value,index)=>{
      const missing=value===null||value===undefined;
      const label=missing?'n. v.':unit==='BER'?(value===0?'0':Number(value).toExponential(1)):fmt(value,1);
      context.fillStyle=missing?'#92a3bb':'#e2eaf5';
      const x=chart.scales.x.getPixelForValue(index);
      const y=missing?chart.chartArea.bottom-7:Math.max(chart.chartArea.top+14,meta.data[index].y-5);
      context.fillText(label,x,y);
    });context.restore();
  }};
  return new Chart($(id),{type,data:{labels:[],datasets:[]},plugins:[barLabels],options:{responsive:true,maintainAspectRatio:false,
    animation:false,interaction:{mode:'index',intersect:false},
    plugins:{legend:{display:legend,labels:{color:'#acbbcf',boxWidth:12,font:{size:11}},onClick:()=>{}},
      tooltip:{callbacks:{label:context=>`${context.dataset.label}: ${context.raw===null?'n. v.':unit==='BER'?Number(context.raw).toExponential(2):fmt(context.raw,2)+' '+unit}`}}},
    scales:{x:{stacked,ticks:{color:'#92a3bb',maxTicksLimit:12},grid:{display:false}},y:{stacked,min:minimum,max:maximum,
      ticks:{color:'#92a3bb',callback:value=>unit==='BER'?Number(value).toExponential(0):value},grid:{color:'#ffffff0a'}}}}});
}

function initializeCharts() {
  charts.total=makeChart('chart-total','line','kbit/s');
  charts.availability=makeChart('chart-availability','line','Knoten',{stacked:true,maximum:10,legend:true});
  charts.traffic=makeChart('chart-traffic','line','kbit/s',{stacked:true,legend:true});
  charts.branchRate=makeChart('chart-branch-rate','bar','kbit/s');
  charts.branchBer=makeChart('chart-branch-ber','bar','BER');
  charts.rtt=makeChart('chart-rtt','line','ms');
  charts.rssi=makeChart('chart-rssi','line','dBm',{minimum:-105,maximum:-25});
  charts.delivery=makeChart('chart-delivery','line','%',{maximum:100});
}

function dataset(label,data,color,extra={}) {
  return {label,data,borderColor:color,backgroundColor:color+'b0',borderWidth:2,pointRadius:0,tension:0,spanGaps:false,...extra};
}

function setChart(chart,labels,datasets) {
  chart.data.labels=labels;
  chart.data.datasets=datasets;
  chart.update('none');
}

function renderCharts(force=false) {
  const history=state.history;
  const signature=`${state.run_id}:${history.at(-1)?.time}:${state.config_version}:${selectedNode}:${selectedBranch}`;
  if (!force && signature===chartSignature) return;
  chartSignature=signature;
  const labels=history.map(sample=>`${fmt(sample.time,0)} s`);
  setChart(charts.total,labels,[dataset('Gesamtgoodput',history.map(sample=>Object.values(sample.goodput).reduce((a,b)=>a+b,0)),'#5bdfb1',{fill:true})]);
  const nodeIds=state.nodes.filter(node=>node.id).map(node=>node.id);
  // Each observation describes [time-1,time); close the last bin explicitly.
  const binLabels=history.length?[...history.map(sample=>`${fmt(sample.time-1,0)} s`),`${fmt(history.at(-1).time,0)} s`]:[];
  const closeBin=values=>values.length?[...values,values.at(-1)]:[];
  setChart(charts.availability,binLabels,nodeIds.map((id,index)=>dataset(nodeName(id),closeBin(history.map(sample=>sample.availability[id])),colors[id],{fill:index===0?'origin':'-1',stepped:true})));
  setChart(charts.traffic,binLabels,nodeIds.map((id,index)=>dataset(nodeName(id),closeBin(history.map(sample=>sample.goodput[id])),colors[id],{fill:index===0?'origin':'-1',stepped:true})));
  const known=history.reduce((sum,sample)=>sum+Object.values(sample.availability).filter(value=>value!==null).length,0);
  const available=history.reduce((sum,sample)=>sum+Object.values(sample.availability).filter(value=>value===1).length,0);
  $('availability-area').textContent=`${available} bekannte Knoten·s · Datenabdeckung ${fmt(history.length?100*known/(10*history.length):0)} %`;
  const bits=history.reduce((sum,sample)=>sum+Object.values(sample.goodput).reduce((a,b)=>a+b,0),0);
  $('traffic-area').textContent=`Fläche im sichtbaren Fenster: ${fmt(bits/1000,3)} Mbit`;
  const branch=state.branches.find(item=>item.source===selectedBranch);
  const latest=history.at(-1);
  const sample=latest?.version===state.config_version && !latest.mixed_config ? latest : null;
  if (branch) {
    const names=branch.path.map((id,index)=>[nodeName(id),index===0?'TX / Start':`RX von ${nodeName(branch.path[index-1])}`]);
    const rates=branch.path.map((id,index)=>!sample?null:index===0?sample.flow_tx[branch.source]??0:sample.flow_rx[`${id}:${branch.source}`]??0);
    const bers=branch.path.map((id,index)=>index===0||!sample?null:sample.links[`${branch.path[index-1]}:${id}`]?.ber??null);
    setChart(charts.branchRate,names,[{label:'Nutzdatenstrom',data:rates,backgroundColor:branch.path.map(id=>colors[id])}]);
    charts.branchBer.options.scales.y.suggestedMax=Math.max(.0001,...bers.filter(value=>value!==null).map(value=>value*1.25));
    setChart(charts.branchBer,names,[{label:'Virtuelle BER',data:bers,backgroundColor:branch.path.map(id=>colors[id])}]);
    $('branch-note').textContent=`${branch.path.map(nodeName).join(' → ')} · ${sample?'Messfenster '+fmt(sample.time-1,0)+'–'+fmt(sample.time,0)+' s':'Warte auf ein Messfenster der neuen Konfiguration.'} · Am Start keine RX-BER. Virtueller Pilotvergleich vor CRC; keine reale Funkmessung.`;
  }
  const node=state.nodes.find(node=>node.id===selectedNode);
  const next=node.route[1];
  $('metric-title').textContent=selectedNode===0?'Master: keinen nächsten Hop zum Master':`${nodeName(selectedNode)} ↔ ${nodeName(next)} · direkter Hop`;
  const direct=history.map(sample=>sample.version===state.config_version&&!sample.mixed_config?sample.links[`${selectedNode}:${next}`]:null);
  const incoming=history.map(sample=>sample.version===state.config_version&&!sample.mixed_config?sample.links[`${next}:${selectedNode}`]:null);
  setChart(charts.rtt,labels,[dataset('Direkte RTT',direct.map(item=>item?.rtt_ms??null),'#f1c66c')]);
  setChart(charts.rssi,labels,[dataset('RX-RSSI',incoming.map(item=>item?.rssi??null),'#5bdfb1')]);
  setChart(charts.delivery,labels,[dataset('Datagrammzustellung',direct.map(item=>item?.delivery_pct??null),'#67dcff')]);
}

function selectNode(id) { selectedNode=id; chartSignature=''; if(state)render(); }

function selectTab(name) {
  if (!['total','time','branches','links'].includes(name)) return;
  activeTab=name;
  document.querySelectorAll('[role=tab]').forEach(button=>{
    const selected=button.dataset.tab===name;
    button.setAttribute('aria-selected',String(selected));button.tabIndex=selected?0:-1;
    $(button.getAttribute('aria-controls')).hidden=!selected;
  });
  requestAnimationFrame(()=>{for(const chart of Object.values(charts)) chart.resize();if(state)renderCharts(true);});
}

window.addEventListener('DOMContentLoaded',()=>{
  initializeCharts();
  $('topology').addEventListener('change',event=>sendCommand('set_topology',{topology_id:event.target.value}));
  $('running').addEventListener('click',()=>state&&sendCommand('set_running',{running:state.paused}));
  $('step').addEventListener('click',()=>sendCommand('step',{seconds:1}));
  $('fallback').addEventListener('click',()=>sendCommand('fallback'));
  $('speed').addEventListener('change',event=>sendCommand('set_speed',{speed:Number(event.target.value)}));
  $('load').addEventListener('change',event=>sendCommand('set_load',{packets_per_second:Number(event.target.value)}));
  $('pilot').addEventListener('change',event=>sendCommand('set_pilot',{interval_s:Number(event.target.value)}));
  $('ack-success').addEventListener('change',event=>sendCommand('set_ack',{success:event.target.checked}));
  $('reset').addEventListener('click',()=>sendCommand('reset',{seed:Number($('seed').value)}));
  $('node-select').addEventListener('change',event=>selectNode(Number(event.target.value)));
  $('node-power').addEventListener('click',()=>{const node=state?.nodes.find(node=>node.id===selectedNode);if(node)sendCommand('set_node',{node_id:selectedNode,online:!node.online});});
  $('tx').addEventListener('input',event=>$('tx-value').textContent=`${event.target.value} dBm`);
  $('tx').addEventListener('change',event=>sendCommand('set_node',{node_id:selectedNode,tx_dbm:Number(event.target.value)}));
  $('jitter').addEventListener('input',event=>$('jitter-value').textContent=`±${event.target.value} dB`);
  $('jitter').addEventListener('change',event=>sendCommand('set_node',{node_id:selectedNode,jitter_db:Number(event.target.value)}));
  $('distances').addEventListener('change',()=>state&&renderGraph());
  function selectFromEvent(event) {
    if(event.type==='keydown'&&!['Enter',' '].includes(event.key))return;
    const node=event.target.closest('[data-node]'),link=event.target.closest('[data-link]');
    if(node){event.preventDefault();selectNode(Number(node.dataset.node));}
    else if(link){event.preventDefault();selectedLink=link.dataset.link;renderNode();}
  }
  $('network').addEventListener('click',selectFromEvent);
  $('network').addEventListener('keydown',selectFromEvent);
  $('neighbors').addEventListener('click',selectFromEvent);
  $('link-toggle').addEventListener('click',()=>{const link=state?.links.find(item=>item.key===selectedLink);if(link)sendCommand('set_link',{a:link.a,b:link.b,blocked:!link.blocked});});
  $('branch-select').addEventListener('change',event=>{selectedBranch=Number(event.target.value);if(state)renderCharts(true);});
  document.querySelectorAll('[role=tab]').forEach(button=>{
    button.addEventListener('click',()=>selectTab(button.dataset.tab));
    button.addEventListener('keydown',event=>{
      const buttons=[...document.querySelectorAll('[role=tab]')],index=buttons.indexOf(button);
      const target=event.key==='ArrowRight'?buttons[(index+1)%buttons.length]:event.key==='ArrowLeft'?buttons[(index+buttons.length-1)%buttons.length]:event.key==='Home'?buttons[0]:event.key==='End'?buttons.at(-1):null;
      if(target){event.preventDefault();selectTab(target.dataset.tab);target.focus();}
    });
  });
  const loop=async()=>{await pollOnce();setTimeout(loop,500);};loop();
});

window.v1={get state(){return state;},charts,selectTab,selectNode,sendCommand};
