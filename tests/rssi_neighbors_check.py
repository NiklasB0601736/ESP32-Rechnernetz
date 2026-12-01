"""Check RSSI selection against exhaustive small graphs and real browser behavior."""
from browser_support import Browser


browser = Browser()
passed = 0


def check(name, expression):
    global passed
    result = browser.evaluate(expression)
    assert result is True, (name, result)
    passed += 1
    print('PASS', name)


try:
    browser.navigate()
    browser.evaluate('if (isSimulating) toggleSimulation(); true')
    check('RSSI mode available', "!!document.querySelector('#operation-stage option[value=rssi_neighbors]')")
    # A greedy choice of 0--1 strands 2 and 3 at N=1. The valid matching
    # 0--2,1--3 must take precedence over that stronger link.
    check('minimum coverage beats a greedy strong link', """(() => {
        const result=selectRssiNeighbors([
            {u:0,v:1,key:'0-1',rssi:-40},
            {u:0,v:2,key:'0-2',rssi:-60},
            {u:1,v:3,key:'1-3',rssi:-65}
        ],[0,1,2,3],1);
        return result.isolatedIds.length===0 && result.edges.length===2 && !result.edges.some(e=>e.key==='0-1');
    })()""")
    check('N limits neighbors rather than chain length', """(() => {
        const result=selectRssiNeighbors([0,1,2,3].map(u=>({u,v:u+1,key:`${u}-${u+1}`,rssi:-60})),[0,1,2,3,4],2);
        return result.edges.length===4 && result.masterReachableCount===5 && result.isolatedIds.length===0;
    })()""")
    check('impossible star reports isolation and preserves N', """(() => {
        const result=selectRssiNeighbors([1,2,3].map(v=>({u:0,v,key:`0-${v}`,rssi:-40-v})),[0,1,2,3],2);
        return result.edges.length===2 && result.isolatedIds.length===1 && result.edges.every(e=>e.v!==3);
    })()""")
    check('stronger RSSI wins when coverage and reachability tie', """(() => {
        const result=selectRssiNeighbors([{u:0,v:1,key:'0-1',rssi:-80},{u:0,v:2,key:'0-2',rssi:-50}], [0,1,2],1);
        return result.edges.length===1 && result.edges[0].v===2;
    })()""")
    check('broken links and isolated master stay unavailable', """(() => {
        const result=selectRssiNeighbors([{u:0,v:1,key:'0-1',rssi:-40,isBroken:true},{u:1,v:2,key:'1-2',rssi:-60}], [0,1,2],2);
        return result.masterReachableCount===1 && result.isolatedIds.includes(0) && result.edges.length===1;
    })()""")
    check('selector agrees with independent exhaustive oracle', """(() => {
        let seed=92173;
        const random=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
        for(let trial=0;trial<100;trial++) {
            const ids=[0,1,2,3,4], limit=1+Math.floor(random()*3), edges=[];
            for(let u=0;u<5;u++) for(let v=u+1;v<5;v++) if(random()<0.65) edges.push({u,v,key:`${u}-${v}`,rssi:-40-Math.floor(random()*45)});
            edges.sort((a,b)=>b.rssi-a.rssi||a.key.localeCompare(b.key));
            let best=null;
            for(let mask=0;mask<2**edges.length;mask++) {
                const selected=edges.filter((_,i)=>mask&(1<<i)), degree=Array(5).fill(0);
                for(const e of selected){degree[e.u]++;degree[e.v]++;}
                if(degree.some(d=>d>limit)) continue;
                const reached=new Set([0]);
                for(let repeat=0;repeat<5;repeat++) for(const e of selected) if(reached.has(e.u)||reached.has(e.v)){reached.add(e.u);reached.add(e.v);}
                const score=[degree.filter(d=>d>0).length,reached.size,edges.map((_,i)=>mask&(1<<i)?'1':'0').join('')];
                if(!best||score[0]>best[0]||score[0]===best[0]&&(score[1]>best[1]||score[1]===best[1]&&score[2]>best[2]))best=score;
            }
            const actual=selectRssiNeighbors(edges,ids,limit), selected=new Set(actual.edges);
            const score=[actual.coveredCount,actual.masterReachableCount,edges.map(e=>selected.has(e)?'1':'0').join('')];
            if(JSON.stringify(best)!==JSON.stringify(score))return {trial,best,score};
        }
        return true;
    })()""")
    browser.evaluate("document.getElementById('operation-stage').value='rssi_neighbors';changeOperationStage('rssi_neighbors');true")
    check('automatic mode locks fixed topology editing', "document.getElementById('topology-preset').disabled && document.getElementById('mode-connect').disabled && document.getElementById('add-link-bar').hidden")
    browser.evaluate("document.getElementById('max-partners-n').value='2';document.getElementById('max-partners-n').dispatchEvent(new Event('change'));true")
    check('RSSI mode accepts N=2 independently of fixed topology', 'maxPartnersN===2 && topologyDegrees(computedEdges.filter(e=>e.isAllowedPartner)).every(d=>d>=1&&d<=2) && Object.values(nodeResults).every(r=>r.reachable)')
    check('complete measurements are independent of selected partners', 'Object.values(nodeResults).some(r=>r.linkMeasurements.length>maxPartnersN) && Object.values(nodeResults).every(r=>r.activeNeighbors.length<=maxPartnersN && r.activeNeighbors.every(id=>r.linkMeasurements.some(link=>link.neighbor_id===id)))')
    check('unselected candidates retain RTT and delivery metrics', 'Object.values(nodeResults).some(r=>r.linkMeasurements.some(link=>!r.activeNeighbors.includes(link.neighbor_id)&&link.model_rtt_us>0&&link.rx_expected>0&&link.rx_unique<=link.rx_expected&&link.rx_delivery_ratio===link.rx_unique/link.rx_expected))')
    check('model RTT is not presented as measured RTT statistics', "Object.values(nodeResults).every(r=>r.linkMeasurements.every(link=>link.data_origin==='simulated_model'&&link.rtt_median_us===null&&link.rtt_p95_us===null&&link.rtt_samples===null&&link.goodput_bps===null&&link.ber===null))")
    check('nodes know next hop towards master', 'nodeResults[0].nextHopToMaster===null && Object.entries(nodeResults).every(([id,r])=>Number(id)===0||r.activeNeighbors.includes(r.nextHopToMaster))')
    check('fixed topologies cannot bypass too-small N', "(() => {changeOperationStage('v1_strict');return operationStage==='rssi_neighbors'&&maxPartnersN===2;})()")
    browser.evaluate("document.getElementById('max-partners-n').value='1';document.getElementById('max-partners-n').dispatchEvent(new Event('change'));true")
    check('capacity conflict visible without raising N', "maxPartnersN===1 && topologyDegrees(computedEdges.filter(e=>e.isAllowedPartner)).every(d=>d<=1) && document.getElementById('app-status').textContent.includes('ohne Masterpfad')")
    browser.evaluate("document.getElementById('max-partners-n').value='4';document.getElementById('max-partners-n').dispatchEvent(new Event('change'));selectNode(9);toggleNodePower();true")
    check('offline node neither selected nor given fresh report', 'nodeResults[9].activeNeighbors.length===0 && nodeResults[9].nextHopToMaster===null && !nodeResults[9].reachable')
    browser.evaluate("toggleNodePower();changeOperationStage('v1_strict');true")
    check('fixed test mode remains available', "operationStage==='v1_strict' && !document.getElementById('topology-preset').disabled && Object.values(nodeResults).every(r=>r.reachable)")
    check('no uncaught browser errors', "true" if not any(event.get('method') == 'Runtime.exceptionThrown' for event in browser.events) else 'false')
finally:
    browser.close()

print(f'{passed} RSSI checks passed')
