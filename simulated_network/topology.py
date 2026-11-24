"""Load and validate the two fixed 11-device topologies."""
import json
from collections import deque
from pathlib import Path

DIRECTORY = Path(__file__).parent / 'topologies'


def load_topologies():
    result = {}
    for path in sorted(DIRECTORY.glob('*.json')):
        topology = json.loads(path.read_text(encoding='utf-8'))
        validate(topology)
        result[topology['id']] = topology
    if set(result) != {'topology_a', 'topology_b'}: raise ValueError('exactly two fixed topologies required')
    return result


def adjacency(topology):
    result = {node['id']: [] for node in topology['nodes']}
    for link in topology['links']:
        result[link['a']].append(link['b'])
        result[link['b']].append(link['a'])
    return {node: sorted(peers) for node, peers in result.items()}


def routes(topology, source):
    graph = adjacency(topology)
    paths, queue = {source: [source]}, deque([source])
    while queue:
        node = queue.popleft()
        for peer in graph[node]:
            if peer not in paths:
                paths[peer] = paths[node]+[peer]
                queue.append(peer)
    return paths


def validate(topology):
    if sorted(node['id'] for node in topology['nodes']) != list(range(11)):
        raise ValueError('ten nodes plus master 0 required')
    keys = set()
    for link in topology['links']:
        a, b = link['a'], link['b']
        key = tuple(sorted((a, b)))
        if a == b or a not in range(11) or b not in range(11) or key in keys:
            raise ValueError('invalid or duplicate edge')
        if not 0 < link['distance_m'] <= 1000: raise ValueError('invalid distance')
        keys.add(key)
    if not all(2 <= len(peers) <= 3 for peers in adjacency(topology).values()):
        raise ValueError('each device, including master, needs two to three peers')
    if len(routes(topology, 0)) != 11: raise ValueError('topology is disconnected')
