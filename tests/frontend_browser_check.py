"""Run real Chrome regression checks against the standalone concept simulation.

Install tests/requirements.txt, then run: python tests/frontend_browser_check.py
Artifacts are written under ignored .codex-tmp/. No ESP32 or backend is used.
"""
import json
import time
import traceback

from browser_support import Browser, ROOT


results = []
browser = None


def check(name, expression):
    try:
        value = browser.evaluate(expression)
        assert value is True, repr(value)
        results.append({'name': name, 'passed': True})
        print('PASS', name)
    except Exception as error:
        results.append({'name': name, 'passed': False, 'error': str(error)})
        print('FAIL', name, str(error))


def action(expression):
    return browser.evaluate(expression)


def fresh():
    browser.navigate()
    action("if (isSimulating) toggleSimulation(); true")


def value(element_id, new_value, event='change'):
    return action(f"(() => {{const el=document.getElementById({json.dumps(element_id)}); el.value={json.dumps(str(new_value))}; el.dispatchEvent(new Event({json.dumps(event)}, {{bubbles:true}})); return true;}})()")


def switch_to_mesh():
    value('max-partners-n', 5)
    value('topology-preset', 'std_net_2')
    action('new Promise(resolve => setTimeout(resolve, 550))')


try:
    browser = Browser()
    browser.call('Network.setBlockedURLs', {'urls': ['https://*']})
    fresh()
    check('startup and local dependencies', "document.querySelectorAll('.node-draggable').length===10 && typeof Chart==='function' && getComputedStyle(document.body).backgroundColor==='rgb(6, 11, 19)'")
    check('simulation explicitly marked', "document.body.innerText.includes('Backend nicht angebunden') && !document.body.innerText.includes('Alle Bugs behoben')")
    check('initial complete topology and master paths', "currentPreset==='std_net_1' && targetSollLinks.length===9 && Object.values(nodeResults).every(r=>r.reachable)")
    check('strict mode prevents topology editing and optimization', "document.getElementById('mode-connect').disabled && document.getElementById('dijkstra-criterion').disabled && document.getElementById('add-link-bar').hidden")
    check('unavailable metrics stay placeholders', "document.getElementById('val-ber').textContent.includes('Platzhalter') && document.getElementById('val-throughput').textContent.includes('Platzhalter') && document.getElementById('toggle-sim-placeholders').disabled")
    check('no synthetic chart prehistory', 'nodeHistory[9].length===roundLabels.length && globalChart.data.datasets[8].data.length===roundLabels.length')

    value('max-partners-n',3)
    action('applyTopologyPreset("std_net_2")')
    check('degree-four mesh rejected at N=3', "currentPreset==='std_net_1' && pendingConfiguration===null && targetSollLinks.length===9 && maxPartnersN===3 && document.getElementById('topology-preset').value==='std_net_1'")
    value('max-partners-n', 5)
    value('topology-preset', 'std_net_2')
    check('pending configuration leaves active topology intact', "pendingConfiguration!==null && currentPreset==='std_net_1' && targetSollLinks.length===9")
    action('new Promise(resolve => setTimeout(resolve, 550))')
    check('confirmed complete mesh activates', "pendingConfiguration===null && currentPreset==='std_net_2' && targetSollLinks.length===15 && Object.values(nodesData).every(n=>!n.onFallbackNet1)")
    check('all nodes including master respect N', 'topologyDegrees(computedEdges.filter(e=>e.isAllowedPartner)).every(d=>d<=maxPartnersN)')
    value('max-partners-n', 3)
    check('invalid lower N is rejected without partial topology', "maxPartnersN===5 && document.getElementById('max-partners-n').value==='5' && targetSollLinks.length===15")
    value('max-partners-n', '')
    check('empty N input restores valid state', "maxPartnersN===5 && document.getElementById('max-partners-n').value==='5'")

    action('toggleLinkCut(0,3); selectNode(9); advanceSimulation(1000)')
    check('failure is separate from configured topology', 'cutLinksSet.has("0-3") && targetSollLinks.length===15 && !nodeResults[9].reachable')
    action('selectNode(6)')
    check('local connectivity distinguished from master connectivity', "document.getElementById('selected-status-badge').textContent.includes('Lokal verbunden')")
    check('missing report retains old round and marks stale', "document.getElementById('node-report-round').textContent.includes('veraltet')")
    check('unreachable charts show gaps and unavailable value', "chartSelectedLatency.data.datasets[0].data.at(-1)===null && document.getElementById('graph-latency-val').textContent==='n. v.'")
    check('UI refreshes do not advance time, sample or fallback', "(() => { const before=[simulationTimeMs,roundCount,nodesData[6].leaseRemaining,nodeHistory[6].length]; for(let i=0;i<30;i++){selectNode(i%9+1);updateUI();runMeasurementAndDijkstraRound();} return JSON.stringify(before)===JSON.stringify([simulationTimeMs,roundCount,nodesData[6].leaseRemaining,nodeHistory[6].length]) && currentPreset==='std_net_2'; })()")
    action('for(let i=0;i<14;i++) advanceSimulation(1000)')
    check('fallback not early', "currentPreset==='std_net_2'")
    action('advanceSimulation(1000)')
    check('timed fallback reaches static target for all nodes', "currentPreset==='std_net_1' && Object.values(nodesData).every(n=>n.onFallbackNet1) && targetSollLinks.length===9")
    check('fallback does not heal injected failure', 'cutLinksSet.has("0-3") && !nodeResults[9].reachable')
    action('toggleLinkCut(0,3)')
    check('permitted links reconnect when failure is removed', 'Object.values(nodeResults).every(r=>r.reachable)')

    fresh()
    check('strict-mode manual edits rejected without raising N', '(() => {const before=JSON.stringify(targetSollLinks); createOrEnableSollLink(0,9); removeLinkCompletely(0,1);return before===JSON.stringify(targetSollLinks) && maxPartnersN===4;})()')
    check('fault on audible link does not grant it', '(() => {const before=JSON.stringify(targetSollLinks);toggleLinkCut(1,2);toggleLinkCut(1,2);return before===JSON.stringify(targetSollLinks) && !computedEdges.find(e=>e.key==="1-2").isAllowedPartner;})()')
    action("document.getElementById('toggle-audible').checked=true; document.getElementById('toggle-audible').dispatchEvent(new Event('change'))")
    check('audible toggle refreshes graph and neighbor table', 'document.querySelectorAll("#neighbor-table-body tr").length>1')
    check('selected path displayed towards master', 'document.querySelector("#path-visualizer span:first-child").textContent.includes("9") && document.querySelector("#path-visualizer span:last-child").textContent.includes("Master")')
    check('selecting nodes never mixes histories', '(() => {const length=nodeHistory[9].length;selectNode(1);selectNode(9);return nodeHistory[9].length===length && JSON.stringify(chartSelectedLatency.data.datasets[0].data)===JSON.stringify(nodeHistory[9].map(s=>s.rtt));})()')
    action('selectNode(0)')
    check('master controls and charts have explicit unavailable fields', "document.getElementById('tx-power-slider').disabled && document.getElementById('tx-jitter-slider').disabled && document.getElementById('graph-rssi-val').textContent==='n. v.'")

    fresh()
    action("document.getElementById('simulate-ack-success').checked=false")
    value('max-partners-n',5)
    action('applyTopologyPreset("std_net_2"); new Promise(resolve=>setTimeout(resolve,550))')
    check('failed ACK returns to static topology', "currentPreset==='std_net_1' && pendingConfiguration===null && document.getElementById('config-ack-status').textContent.includes('Bestätigung')")
    action("document.getElementById('simulate-ack-success').checked=true; selectNode(9); toggleNodePower(); applyTopologyPreset('std_net_2'); new Promise(resolve=>setTimeout(resolve,550))")
    check('offline participant cannot confirm topology change', "currentPreset==='std_net_1' && nodesData[9].offline")
    action('toggleNodePower()')
    check('restarted node restores allowed path', 'nodeResults[9].reachable')

    fresh()
    check('weak RSSI costs more than strong RSSI', 'routingCost({rssi:-80},"rssi")>routingCost({rssi:-45},"rssi")')
    check('RSSI routing uses intended penalty direction', 'JSON.stringify(dijkstraPaths([{u:0,v:9,rssi:-80},{u:0,v:1,rssi:-45},{u:1,v:9,rssi:-45}],"rssi")[9])==="[0,1,9]"')
    check('delivery routing maximizes modeled probability product', 'JSON.stringify(dijkstraPaths([{u:0,v:9,deliveryRate:85},{u:0,v:1,deliveryRate:90},{u:1,v:9,deliveryRate:90}],"delivery")[9])==="[0,9]"')
    check('RSSI measured per reception direction', '(() => {nodesData[6].txActual=2;nodesData[9].txActual=20;runMeasurementAndDijkstraRound();const e=computedEdges.find(e=>e.key==="6-9");return e.uv.rssi<e.vu.rssi && nodeResults[9].rssi===e.uv.rssi;})()')
    check('packet delivery derived from counters', 'computedEdges.every(e=>e.uv.unique<=e.uv.expected && e.vu.unique<=e.vu.expected && e.uv.deliveryRate===100*e.uv.unique/e.uv.expected)')
    action('selectNode(9); toggleNodeInterference()')
    check('severe modeled attenuation can break a link', 'computedEdges.some(e=>(e.u===9||e.v===9)&&e.signalLost)')

    fresh()
    value('pilot-interval', .5)
    action('advanceSimulation(1000)')
    check('pilot interval drives independent modeled schedule', 'pilotRoundCount===2')
    value('pilot-interval', 2.0)
    action('advanceSimulation(1000)')
    check('changing pilot interval does not emit early pilot', 'pilotRoundCount===2')
    action('advanceSimulation(1000)')
    check('updated pilot interval takes effect', 'pilotRoundCount===3')
    check('pause holds time and sampling', '(() => {const before=[simulationTimeMs,roundCount,pilotRoundCount];return new Promise(resolve=>setTimeout(()=>resolve(JSON.stringify(before)===JSON.stringify([simulationTimeMs,roundCount,pilotRoundCount])),450));})()')
    action('toggleSimulation(); new Promise(resolve=>setTimeout(resolve,1200))')
    action('toggleSimulation()')
    check('resume advances sampling', 'roundCount>=5')

    fresh()
    value('operation-stage', 'v2_optimize')
    check('future mode explicitly experimental', "!document.getElementById('dijkstra-criterion').disabled && document.getElementById('app-status').textContent.includes('Backend-Optimierer')")
    action('createOrEnableSollLink(0,9); new Promise(resolve=>setTimeout(resolve,550))')
    check('experimental edit follows confirmed transaction', "currentPreset==='custom' && targetSollLinks.some(e=>e.u===0&&e.v===9) && maxPartnersN===4")
    action('removeLinkCompletely(0,9); new Promise(resolve=>setTimeout(resolve,550))')
    check('experimental deletion preserves valid connected topology', "currentPreset==='custom' && targetSollLinks.length===9 && Object.values(nodeResults).every(r=>r.reachable)")
    action('removeLinkCompletely(0,1)')
    check('disconnected requested topology is rejected', 'pendingConfiguration===null && targetSollLinks.length===9')
    value('operation-stage', 'v1_strict')
    check('returning to strict mode restores fixed topology', "currentPreset==='std_net_1' && targetSollLinks.length===9")
    value('operation-stage', 'v2_optimize')
    value('max-partners-n',3)
    check('experimental edit cannot increase N automatically', 'createOrEnableSollLink(0,9)===false && maxPartnersN===3 && !targetSollLinks.some(e=>e.u===0&&e.v===9)')
    check('strict limit holds across changing measurements', '(() => {for(let i=0;i<40;i++){runMeasurementAndDijkstraRound({record:true});if(topologyDegrees(computedEdges.filter(e=>e.isAllowedPartner)).some(d=>d>maxPartnersN))return false;}return true;})()')
    check('history size bounded', 'Object.values(nodeHistory).every(history=>history.length<=25) && roundLabels.length<=25')
    value('operation-stage','v1_strict')

    browser.viewport(1440,1000)
    fresh()
    check('live refresh preserves connection controls', '(() => {const button=document.querySelector("#neighbor-table-body button");runMeasurementAndDijkstraRound({record:true});updateUI();return button===document.querySelector("#neighbor-table-body button");})()')
    check('live refresh preserves neighbor dropdown', '(() => {const option=document.querySelector("#select-new-neighbor option");runMeasurementAndDijkstraRound({record:true});updateUI();return option===document.querySelector("#select-new-neighbor option");})()')
    position = action("(() => {const r=document.querySelector('#edge-hitareas-layer [data-key=\"6-9\"]').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()")
    browser.call('Input.dispatchMouseEvent', {'type':'mousePressed','button':'left','clickCount':1,**position})
    action('runMeasurementAndDijkstraRound({record:true}); updateUI()')
    browser.call('Input.dispatchMouseEvent', {'type':'mouseReleased','button':'left','clickCount':1,**position})
    check('edge click survives a measurement between press and release', 'activePopoverEdge!==null && linkKey(activePopoverEdge.u,activePopoverEdge.v)==="6-9" && !document.getElementById("edge-action-popover").classList.contains("hidden")')
    action('closeEdgePopover()')
    browser.screenshot('frontend-desktop.png')
    check('desktop does not overflow horizontally', 'document.documentElement.scrollWidth<=window.innerWidth')
    browser.viewport(390,844,True)
    action('new Promise(resolve=>setTimeout(resolve,400))')
    check('mobile does not overflow horizontally', 'document.documentElement.scrollWidth<=window.innerWidth')
    browser.screenshot('frontend-mobile.png')

    # Exercise touch-pointer movement in SVG coordinates through real browser input.
    action("setDragMode('move'); document.getElementById('node-9').scrollIntoView({block:'center'})")
    before = action('({...nodeCoords[9]})')
    position = action("(() => {const p=document.getElementById('network-svg').createSVGPoint();p.x=nodeCoords[9].x;p.y=nodeCoords[9].y;const screen=p.matrixTransform(document.getElementById('network-svg').getScreenCTM());return {x:screen.x,y:screen.y};})()")
    for event_type, offset in [('touchStart',0),('touchMove',-15),('touchEnd',-15)]:
        browser.call('Input.dispatchTouchEvent', {'type':event_type,'touchPoints':[] if event_type=='touchEnd' else [{'x':position['x']+offset,'y':position['y']+offset}]})
    check('touch drag changes node position', f'nodeCoords[9].x!=={before["x"]} || nodeCoords[9].y!=={before["y"]}')

    browser.call('Page.navigate', {'url':(ROOT/'docs/frontend/esp32_netz_frontend_v8.html').as_uri()})
    time.sleep(.6)
    check('direct file launch loads local assets', "typeof Chart==='function' && document.querySelectorAll('.node-draggable').length===10")

    action('true')  # Drain protocol events emitted by the final scenario.
    errors = [event for event in browser.events if event.get('method')=='Runtime.exceptionThrown']
    failures = [event for event in browser.events if event.get('method')=='Network.loadingFailed']
    check('no uncaught browser exceptions', f'{len(errors)}===0')
    check('no failed network requests with external HTTPS blocked', f'{len(failures)}===0')
    if errors or failures:
        print(json.dumps({'exceptions':errors,'network_failures':failures},ensure_ascii=True))
except Exception:
    results.append({'name':'test runner','passed':False,'error':traceback.format_exc()})
    print(traceback.format_exc())
finally:
    if browser:
        browser.close()
    artifact = ROOT/'.codex-tmp/frontend-check-results.json'
    artifact.parent.mkdir(exist_ok=True)
    artifact.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')

passed = sum(result['passed'] for result in results)
print(f'{passed}/{len(results)} checks passed')
raise SystemExit(0 if passed==len(results) else 1)
