"""Real-browser integration against the new backend; requires websocket-client."""
import json
from pathlib import Path
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.server import SimulationService, make_server
from browser_support import Browser


service=SimulationService()
service.network.paused=True
service.network.advance(5)
service.revision=1
server=make_server(port=0,service=service)
thread=threading.Thread(target=server.serve_forever,daemon=True)
thread.start();service.start()
browser=None
results=[]


def check(name,expression):
    try:
        value=browser.evaluate(expression)
        if value is not True: raise AssertionError(repr(value))
        results.append({'name':name,'passed':True})
        print('PASS',name,flush=True)
    except Exception as error:
        results.append({'name':name,'passed':False,'error':str(error)})
        print('FAIL',name,str(error),flush=True)


def wait(expression,timeout=8):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if browser.evaluate(expression): return
        time.sleep(.1)
    raise AssertionError('Timed out: '+expression)


def command(kind,**kwargs):
    expression='window.v1.sendCommand('+json.dumps(kind)+','+json.dumps(kwargs)+')'
    result=browser.evaluate(expression)
    if not result or not result.get('accepted'): raise AssertionError('Command rejected: '+expression)
    time.sleep(.1)


try:
    browser=Browser(1440,1000)
    browser.call('Network.setBlockedURLs',{'urls':['https://*']})
    browser.call('Page.navigate',{'url':f'http://127.0.0.1:{server.server_port}/'})
    wait('window.v1?.state?.nodes.length===11')
    check('actual backend connected',"document.getElementById('connection').textContent.includes('Backend verbunden')")
    check('ten nodes plus master drawn',"document.querySelectorAll('#network [data-node]').length===11 && window.v1.state.nodes.filter(n=>n.id!==0).length===10")
    check('exactly two fixed topology options',"document.getElementById('topology').options.length===2")
    check('every node has two to three peers', 'window.v1.state.nodes.every(n=>n.degree>=2&&n.degree<=3)')
    check('actual transported reports available', 'window.v1.state.nodes.filter(n=>n.id).every(n=>n.measurements.length>=2&&n.report_age!==null)')
    check('payload goodput and wire traffic distinguished','window.v1.state.counters.wire_bytes>window.v1.state.counters.delivered_payload_bytes')
    check('fragment MTU enforced','window.v1.state.counters.max_frame_bytes<=250')
    check('route includes source and master','window.v1.state.nodes.filter(n=>n.id).every(n=>n.route[0]===n.id&&n.route.at(-1)===0)')
    before=service.network.time
    browser.evaluate("window.v1.selectTab('time')")
    check('only selected panel visible',"document.querySelectorAll('[role=tabpanel]:not([hidden])').length===1&&!document.getElementById('panel-time').hidden")
    check('availability has ten binary contributions','window.v1.charts.availability.data.datasets.length===10&&window.v1.charts.availability.data.datasets.every(d=>d.data.every(v=>v===0||v===1||v===null))')
    check('availability and traffic preserve colors','window.v1.charts.availability.data.datasets.every((d,i)=>d.borderColor===window.v1.charts.traffic.data.datasets[i].borderColor)')
    check('stacked time bins cover the complete counted interval',"window.v1.charts.traffic.data.labels[0]==='0 s'&&window.v1.charts.traffic.data.labels.length===window.v1.state.history.length+1")
    check('tab changes leave simulated time unchanged',f'window.v1.state.time==={before}')
    browser.evaluate("window.v1.selectTab('branches')")
    check('complete branch includes master and all stations',"window.v1.charts.branchRate.data.labels.at(-1)[0]==='M0'&&window.v1.charts.branchRate.data.labels.length>=2")
    check('source BER is unavailable, not fabricated zero','window.v1.charts.branchBer.data.datasets[0].data[0]===null')
    check('zero BER stays distinguishable from unavailable sample','window.v1.charts.branchBer.options.scales.y.suggestedMax>0&&window.v1.charts.branchBer.config.plugins.some(plugin=>plugin.id===\'station-values\')')
    browser.evaluate('window.v1.selectNode(0)')
    check('master remains identifiable and on',"document.getElementById('node-power').disabled")
    browser.evaluate('window.v1.selectNode(10)')
    command('set_node',node_id=10,online=False)
    wait('window.v1.state.nodes[10].online===false')
    check('node power command affects backend','window.v1.state.nodes[10].available===0')
    command('step',seconds=3)
    command('set_node',node_id=10,online=True)
    command('step',seconds=3)
    wait('window.v1.state.nodes[10].available===1')
    check('allowed route recovers after restart','window.v1.state.nodes[10].available===1')
    command('set_topology',topology_id='topology_b')
    wait('window.v1.state.transaction!==null')
    check('selection does not claim immediate activation',"window.v1.state.topology_id==='topology_a'&&document.getElementById('topology').disabled")
    command('step',seconds=3)
    wait("window.v1.state.topology_id==='topology_b'&&window.v1.state.transaction===null")
    check('confirmed new topology shown','document.querySelectorAll("#network [data-node]").length===11&&window.v1.state.nodes.every(n=>n.degree<=3)')
    command('step',seconds=2)
    link=service.network.topology['links'][0]
    command('set_link',a=link['a'],b=link['b'],blocked=True)
    wait('window.v1.state.links.some(l=>l.blocked)')
    check('injected link failure shown',"document.querySelectorAll('#network .link.down').length>=1")
    command('fallback')
    wait("window.v1.state.topology_id==='topology_a'")
    check('fallback preserves injected fault',f'window.v1.state.disabled_links.includes({json.dumps(service.network.key(link["a"],link["b"]))})')
    command('reset',seed=19)
    wait('window.v1.state.seed===19&&window.v1.state.time===0')
    check('reset has new run and clears histories','window.v1.state.history.length===0&&window.v1.charts.total.data.labels.length===0')
    command('step',seconds=3)
    command('set_running',running=True)
    time.sleep(1)
    command('set_running',running=False)
    check('real simulation clock resumes','window.v1.state.time>3')
    browser.evaluate("window.v1.selectTab('time')")
    browser.screenshot('v1-desktop.png')
    check('desktop layout fits','document.documentElement.scrollWidth<=innerWidth')
    browser.evaluate("document.getElementById('panel-time').scrollIntoView({block:'start'})")
    browser.screenshot('v1-time-plots.png')
    browser.evaluate("window.v1.selectTab('branches');document.getElementById('panel-branches').scrollIntoView({block:'start'})")
    browser.screenshot('v1-branch-plots.png')
    browser.evaluate('window.scrollTo(0,0)')
    browser.viewport(390,844,True)
    browser.evaluate("window.v1.selectTab('branches')")
    browser.screenshot('v1-mobile.png')
    check('mobile layout fits','document.documentElement.scrollWidth<=innerWidth')
    check('keyboard tabs declare active state',"document.querySelectorAll('[role=tab][aria-selected=true]').length===1")
    browser.evaluate('true')
    errors=[item for item in browser.events if item.get('method')=='Runtime.exceptionThrown']
    failures=[item for item in browser.events if item.get('method')=='Network.loadingFailed']
    check('no uncaught browser exception',f'{len(errors)}===0')
    check('no remote resources required',f'{len(failures)}===0')
    if errors or failures: print(json.dumps({'errors':errors,'requests':failures}),flush=True)
finally:
    if browser: browser.close()
    server.shutdown();server.server_close();service.close()
    (ROOT/'.codex-tmp/v1-browser-results.json').write_text(json.dumps(results,indent=2),encoding='utf-8')

print(f"{sum(item['passed'] for item in results)}/{len(results)} checks passed",flush=True)
raise SystemExit(0 if all(item['passed'] for item in results) else 1)
