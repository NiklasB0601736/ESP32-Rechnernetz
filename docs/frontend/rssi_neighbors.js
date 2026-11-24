// Exact selection for the small browser demonstration (10 nodes), not a scalable
// mesh optimizer. Prefer coverage, then master reachability, then stronger links.
// Both endpoints reserve a partner slot. RSSI is the weaker reception direction.
function selectRssiNeighbors(edges, nodeIds, maxNeighbors, masterId = 0) {
    if (!Number.isInteger(maxNeighbors) || maxNeighbors < 1) throw new Error('Invalid neighbor limit');
    const ids = [...new Set(nodeIds)];
    const index = new Map(ids.map((id, i) => [id, i]));
    const sorted = edges.filter(edge => !edge.isBroken && edge.u !== edge.v &&
        index.has(edge.u) && index.has(edge.v) && Number.isFinite(edge.rssi))
        .slice().sort((a, b) => b.rssi - a.rssi || String(a.key).localeCompare(String(b.key)));
    const seen = new Set();
    const candidates = sorted.filter(edge => {
        const key = [index.get(edge.u), index.get(edge.v)].sort((a, b) => a - b).join('-');
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
    });
    const ends = candidates.map(edge => [index.get(edge.u), index.get(edge.v)]);
    const degree = Array(ids.length).fill(0);
    const chosen = [];
    const master = index.get(masterId);
    let best = {covered: -1, reachable: -1, chosen: []};

    // Optimistic bounds use all remaining edges whose endpoints still have room.
    function bounds(position) {
        const parent = ids.map((_, i) => i);
        function root(i) {
            while (parent[i] !== i) { parent[i] = parent[parent[i]]; i = parent[i]; }
            return i;
        }
        function join(a, b) { parent[root(a)] = root(b); }
        const covered = degree.map(value => value > 0);
        for (const selected of chosen) join(...ends[selected]);
        for (let i = position; i < ends.length; i++) {
            const [u, v] = ends[i];
            if (degree[u] < maxNeighbors && degree[v] < maxNeighbors) {
                covered[u] = covered[v] = true;
                join(u, v);
            }
        }
        return {
            covered: covered.filter(Boolean).length,
            reachable: master === undefined ? 0 : ids.filter((_, i) => root(i) === root(master)).length,
        };
    }
    const target = bounds(0);
    function visit(position) {
        const upper = bounds(position);
        // Include-first traversal has already examined all lexicographically
        // stronger choices. Equal coverage/reachability cannot improve the best.
        if (upper.covered < best.covered ||
            (upper.covered === best.covered && upper.reachable <= best.reachable)) return false;
        if (position === candidates.length) {
            best = {...upper, chosen: chosen.slice()};
            return best.covered === target.covered && best.reachable === target.reachable;
        }
        const [u, v] = ends[position];
        if (degree[u] < maxNeighbors && degree[v] < maxNeighbors) {
            degree[u]++; degree[v]++; chosen.push(position);
            const optimal = visit(position + 1);
            chosen.pop(); degree[u]--; degree[v]--;
            if (optimal) return true;
        }
        return visit(position + 1);
    }
    visit(0);
    const selected = best.chosen.map(i => candidates[i]);
    const degrees = new Map(ids.map(id => [id, 0]));
    for (const edge of selected) {
        degrees.set(edge.u, degrees.get(edge.u) + 1);
        degrees.set(edge.v, degrees.get(edge.v) + 1);
    }
    return {
        edges: selected,
        isolatedIds: ids.filter(id => degrees.get(id) === 0),
        coveredCount: best.covered,
        masterReachableCount: best.reachable,
        physicalMasterReachableCount: target.reachable,
    };
}
