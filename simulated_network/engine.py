"""Packet-level discrete-event simulation. No wall clock, UI or hardware access."""
from collections import Counter, defaultdict, deque
from copy import deepcopy
import heapq
import json
import math
import random
import statistics

from .codec import encode, decode
from .topology import adjacency, load_topologies, routes


class NetworkSimulation:
    MTU = 250
    CHUNK = 130
    RETRIES = 2
    QUEUE_LIMIT = 64
    ACK_TIMEOUT = .12

    def __init__(self, seed=7, run_id='run-1'):
        self.seed, self.run_id = seed, run_id
        self.rng = random.Random(seed)
        self.topologies = load_topologies()
        self.topology_id, self.version = 'topology_a', 1
        self.time, self.revision = 0., 0
        self.paused, self.speed = False, 1.
        self.packet_rate, self.pilot_interval = 5., 1.
        self.ack_success = True
        self._events, self._order, self._message, self._attempt = [], 0, 0, 0
        self.nodes = {i: {'id': i, 'online': True, 'tx_dbm': 15., 'jitter_db': 1.,
                          'busy': [0.,0.] if i == 0 else [0.], 'queued': 0, 'boot': 1,
                          'packet_rate':5.,'pilot_interval':1.,'master_rtt': deque(maxlen=30),
                          'peer_rtt': defaultdict(lambda: deque(maxlen=30)), 'last_pong': None}
                      for i in range(11)}
        self.disabled_links = set()
        self.pending_ack, self.received_fragments, self.assemblies = {}, {}, {}
        self.stats = defaultdict(self._empty_link_stats)
        self.counters, self.message_counts = Counter(), Counter()
        self.reported, self.last_report = {}, {}
        self.tx_flow, self.rx_flow = Counter(), Counter()
        self.previous_tx, self.previous_rx = Counter(), Counter()
        self.history = deque(maxlen=120)
        self.log, self.frames = deque(maxlen=60), deque(maxlen=45)
        self.serial_log = deque(maxlen=20)
        self.transaction, self.transaction_number = None, 0
        self.fallback_since = None
        self.link_epoch_time = 0.
        self._window_versions = {1}
        self._build_routes()
        self.confirmed_links = set(self.links)
        self._log('START', 'Zehn Netzknoten und Software-Master gestartet; Topologie A aktiv.')
        for node in range(1, 11):
            self._schedule(.02*node, self._hello, node)
            self._schedule(.03*node, self._generate, node)
        for node in range(11):
            self._schedule(.4+node*.045,self._measure,node)
            self._schedule(.65+node*.07,self._report_round,node)
            self._schedule(.8+node*.025,self._pilot_round,node)
        self._schedule(1., self._sample)

    @staticmethod
    def _empty_link_stats():
        return {'attempts': 0, 'unique': 0, 'rx_frames': 0, 'wire_tx': 0, 'wire_rx': 0,
                'rssi': deque(maxlen=80), 'pilot_bits': 0, 'pilot_errors': 0,
                'window_bits': 0, 'window_errors': 0, 'last_ber': None,
                'up': True, 'failures': 0, 'down_since': None, 'downtime': 0.}

    @property
    def topology(self):
        return self.topologies[self.topology_id]

    @staticmethod
    def key(a, b):
        return f'{min(a,b)}-{max(a,b)}'

    def _build_routes(self):
        self.graph = adjacency(self.topology)
        self.paths = {node: routes(self.topology, node) for node in range(11)}
        self.links = {self.key(link['a'], link['b']): link for link in self.topology['links']}

    def _schedule(self, at, callback, *args):
        self._order += 1
        heapq.heappush(self._events, (at, self._order, callback, args))

    def advance(self, seconds):
        if not math.isfinite(seconds) or seconds < 0 or seconds > 60:
            raise ValueError('advance must be between 0 and 60 seconds')
        target = self.time+seconds
        while self._events and self._events[0][0] <= target+1e-10:
            at, _, callback, args = heapq.heappop(self._events)
            self.time = at
            callback(*args)
        self.time = target
        self.revision += 1

    def _log(self, kind, text):
        self.log.append({'time': round(self.time, 3), 'type': kind, 'text': text})

    def _profile(self, a, b):
        distance = self.links.get(self.key(a, b), {}).get('distance_m', 1000)
        tx = self.nodes[a]['tx_dbm']
        rssi = -38 - 20*math.log10(max(distance, 1)/5) + tx-15
        ber = min(.08, (2e-6 + 2e-5*(distance/35)**2) * 10**((15-tx)/15))
        return distance, rssi, ber

    def _live(self, a, b, version=None):
        return (self.nodes[a]['online'] and self.nodes[b]['online']
                and self.key(a, b) in self.links and self.key(a, b) not in self.disabled_links
                and (version is None or version == self.version) and self._profile(a, b)[1] > -90)

    def _send(self, source, destination, kind, payload, path=None):
        if not self.nodes[source]['online']: return None
        self._message += 1
        ident = self._message
        message = {'id': ident, 'type': kind, 'source_id': source, 'destination_id': destination,
                   'boot_id': self.nodes[source]['boot'], 'config_version': self.version,
                   'sent_at': self.time, 'payload': payload}
        raw = encode(message)
        if len(raw) > 16384: raise ValueError('message exceeds simulator profile')
        self.message_counts[kind] += 1
        if source == destination:
            self._on_message(message, source)
            return ident
        path = path or self.paths[source].get(destination)
        if not path:
            self.counters['no_route'] += 1
            return ident
        count = math.ceil(len(raw)/self.CHUNK)
        for part in range(count):
            frame = {'id': ident, 's': source, 'd': destination, 'v': self.version,
                     'i': part, 'n': count, 'ttl': 16, 'k': kind,
                     'p': raw[part*self.CHUNK:(part+1)*self.CHUNK]}
            self._hop(frame, tuple(path), 0)
        return ident

    def _hop(self, frame, path, index, retry=0):
        a, b = path[index:index+2]
        raw = encode(frame)
        if len(raw) > self.MTU: raise ValueError('frame exceeds MTU')
        if frame['ttl'] <= 0:
            self.counters['hop_limit_drop'] += 1
            return
        if self.nodes[a]['queued'] >= self.QUEUE_LIMIT:
            self.counters['queue_drop'] += 1
            return
        distance, _, _ = self._profile(a, b)
        capacity = min(2e6 if a == 0 else 1e6, 2e6 if b == 0 else 1e6)
        duration = len(raw)*8/capacity + .0002
        a_slots,b_slots = self.nodes[a]['busy'],self.nodes[b]['busy']
        a_slot,b_slot = min(range(len(a_slots)),key=a_slots.__getitem__),min(range(len(b_slots)),key=b_slots.__getitem__)
        start = max(self.time,a_slots[a_slot],b_slots[b_slot])
        a_slots[a_slot] = b_slots[b_slot] = start+duration
        self.nodes[a]['queued'] += 1
        self._attempt += 1
        token = self._attempt
        self._schedule(start, self._begin_frame, a, b, raw, path, index, retry, token, duration, distance)

    def _begin_frame(self, a, b, raw, path, index, retry, token, duration, distance):
        self.nodes[a]['queued'] -= 1
        frame = decode(raw)
        kind = frame['k']
        if not self.nodes[a]['online'] or frame['v'] != self.version:
            self.counters['cancelled_before_tx'] += 1
            return
        self.counters['wire_frames'] += 1
        self.counters['wire_bytes'] += len(raw)
        self.counters['ack_frames'] += int(kind == 'ACK')
        self.counters['max_frame_bytes'] = max(self.counters['max_frame_bytes'],len(raw))
        self.counters['retry_frames'] += int(retry > 0)
        stats = self.stats[(a,b)]
        stats['wire_tx'] += len(raw)
        if kind not in ('ACK', 'PILOT') and retry == 0: stats['attempts'] += 1
        self.frames.append({'time': round(self.time, 3), 'from': a, 'to': b, 'type': kind,
                            'bytes': len(raw), 'retry': retry, 'message_id': frame['id']})
        if kind not in ('ACK', 'PILOT'):
            self.pending_ack[token] = True
            self._schedule(self.time+duration+self.ACK_TIMEOUT, self._ack_timeout, token, frame, path, index, retry)
        _, rssi, ber = self._profile(a,b)
        live = self._live(a,b,frame['v'])
        corrupt = self.rng.random() < -math.expm1(len(raw)*8*math.log1p(-ber))
        if not live or (corrupt and kind != 'PILOT'):
            self.counters['link_drop'] += 1
            return
        jitter = self.rng.uniform(-self.nodes[a]['jitter_db'], self.nodes[a]['jitter_db'])
        stats['rssi'].append(rssi+jitter)
        stats['wire_rx'] += len(raw)
        stats['rx_frames'] += 1
        latency = (.002 + distance*.00012) * self.rng.uniform(.96,1.04)
        self._schedule(self.time+duration+latency, self._receive_frame, a,b,raw,path,index,token,ber)

    def _ack_timeout(self, token, frame, path, index, retry):
        if not self.pending_ack.pop(token, False): return
        self.counters['ack_timeouts'] += 1
        if retry < self.RETRIES: self._hop(frame, path, index, retry+1)
        else: self.counters['retry_exhausted'] += 1

    def _receive_frame(self, a,b,raw,path,index,token,ber):
        frame = decode(raw)
        if not self._live(a,b,frame['v']): return
        if frame['k'] == 'ACK':
            self.pending_ack.pop(frame['p'], None)
            return
        if frame['k'] == 'PILOT':
            reference = frame['p']
            received = bytearray(reference)
            for bit in range(len(reference)*8):
                if self.rng.random() < ber: received[bit//8] ^= 1 << (bit%8)
            errors = sum((x^y).bit_count() for x,y in zip(reference,received))
            stats = self.stats[(a,b)]
            stats['pilot_bits'] += len(reference)*8
            stats['pilot_errors'] += errors
            stats['window_bits'] += len(reference)*8
            stats['window_errors'] += errors
            return
        ack = {'id': frame['id'], 's': b, 'd': a, 'v': self.version, 'ttl': 1, 'k': 'ACK', 'p': token}
        self._hop(ack,(b,a),0)
        seen = (b, frame['s'], frame['id'], frame['i'])
        if seen in self.received_fragments:
            self.counters['duplicate_frames'] += 1
            return
        self.received_fragments[seen] = self.time
        self.stats[(a,b)]['unique'] += 1
        assembly_key = (b,frame['s'],frame['id'])
        assembly = self.assemblies.setdefault(assembly_key, {'at': self.time, 'count': frame['n'], 'parts': {}})
        assembly['parts'][frame['i']] = frame['p']
        if len(assembly['parts']) == assembly['count']:
            message = decode(b''.join(assembly['parts'][i] for i in range(assembly['count'])))
            del self.assemblies[assembly_key]
            if message['type'] == 'APP_DATA':
                self.rx_flow[(b,message['source_id'])] += len(message['payload']['data'])
            if b == frame['d']: self._on_message(message,a)
        if b != frame['d']:
            forwarded = dict(frame, ttl=frame['ttl']-1)
            self.counters['forwarded_frames'] += 1
            self._hop(forwarded,path,index+1)

    def _gateway(self, message, last_hop):
        # Real JSON line encode/decode at the PC master/backend boundary.
        def safe(value):
            if isinstance(value,bytes): return {'hex': value.hex()}
            if isinstance(value,dict): return {str(k):safe(v) for k,v in value.items()}
            if isinstance(value,list): return [safe(v) for v in value]
            return value
        data = safe(message)
        data['gateway'] = {'master_id':0,'last_hop':last_hop,'received_at':self.time,'simulated':True}
        line = json.dumps(data,separators=(',',':'),allow_nan=False)+'\n'
        self.counters['gateway_json_bytes'] += len(line.encode())
        self.serial_log.append({'source':message['source_id'],'type':message['type'], 'bytes':len(line.encode())})
        return json.loads(line)

    def _on_message(self, message, last_hop):
        kind, source, destination, payload = message['type'], message['source_id'], message['destination_id'], message['payload']
        if destination == 0: self._gateway(message,last_hop)
        if kind == 'APP_DATA':
            self.counters['delivered_payload_bytes'] += len(payload['data'])
        elif kind == 'PING':
            self._send(destination,source,'PONG',{'ping_id':message['id'],'started':payload['started'], 'target':destination})
        elif kind == 'PONG':
            rtt = (self.time-payload['started'])*1000
            self.nodes[destination]['peer_rtt'][source].append(rtt)
            if source == 0:
                self.nodes[destination]['master_rtt'].append(rtt)
                self.nodes[destination]['last_pong'] = self.time
        elif kind == 'NODE_REPORT':
            previous=self.reported.get(source,{})
            if payload['measurement_at'] >= previous.get('measurement_at',-1):
                self.reported[source] = payload
                self.last_report[source] = self.time
        elif kind in ('NODE_CONFIG','TRAFFIC_CONFIG','MEASUREMENT_CONFIG'):
            if kind == 'NODE_CONFIG': self.set_node(destination,tx_dbm=payload.get('tx_dbm'),jitter_db=payload.get('jitter_db'))
            if kind == 'TRAFFIC_CONFIG': self.nodes[destination]['packet_rate']=payload['packet_rate']
            if kind == 'MEASUREMENT_CONFIG': self.nodes[destination]['pilot_interval']=payload['pilot_interval']
            self._send(destination,0,'COMMAND_RESULT',{'command_id':message['id'],'status':'applied'})
        elif kind == 'NODE_HELLO':
            self._send(0,source,'TRAFFIC_CONFIG',{'packet_rate':self.packet_rate})
            self._send(0,source,'MEASUREMENT_CONFIG',{'pilot_interval':self.pilot_interval})
        elif kind == 'CONFIG_PREPARE':
            if not self.ack_success: return
            self._send(destination,0,'CONFIG_READY',{'transaction':payload['transaction']})
        elif kind == 'CONFIG_READY':
            if not self.transaction or payload['transaction'] != self.transaction['id']: return
            self.transaction['ready'].add(source)
            if len(self.transaction['ready']) == 11 and self.transaction['phase'] == 'preparing':
                self.transaction['phase'] = 'scheduling'
                for node in range(1,11):
                    self._send(0,node,'CONFIG_ACTIVATE',{'transaction':self.transaction['id']})
        elif kind == 'CONFIG_ACTIVATE':
            self._send(destination,0,'CONFIG_SCHEDULED',{'transaction':payload['transaction']})
        elif kind == 'CONFIG_SCHEDULED':
            if not self.transaction or payload['transaction'] != self.transaction['id']: return
            self.transaction['scheduled'].add(source)
            if len(self.transaction['scheduled']) == 11 and self.transaction['phase'] == 'scheduling':
                self.transaction['phase'] = 'activating'
                self._schedule(self.time+.1,self._activate_candidate,self.transaction['id'])
        elif kind == 'CONFIG_RESULT':
            if not self.transaction or payload['transaction'] != self.transaction['id']: return
            self.transaction['results'].add(source)
            self._finish_transaction()
        elif kind == 'LINK_REQUEST':
            self._send(destination,source,'LINK_CONFIRM',{'request':message['id']},path=[destination,source])
        elif kind == 'LINK_CONFIRM':
            self.confirmed_links.add(self.key(source,destination))
            self._finish_transaction()

    def _finish_transaction(self):
        if (self.transaction and self.transaction['phase']=='verifying'
                and len(self.transaction['results'])==11 and set(self.links)<=self.confirmed_links):
            self._log('CONFIG_COMMITTED',f'{self.topology_id} und alle Nachbarschaften bestätigt (v{self.version}).')
            self.transaction = None
            self.fallback_since = None

    def _hello(self,node):
        self._send(node,0,'NODE_HELLO',{'boot_id':self.nodes[node]['boot'],'simulated':True})

    def _generate(self,node):
        probing = self.transaction and self.transaction['phase'] in ('activating','verifying')
        if self.nodes[node]['online'] and not probing:
            data = bytes(self.rng.getrandbits(8) for _ in range(256))
            self.tx_flow[node] += len(data)
            self._send(node,0,'APP_DATA',{'data':data})
        self._schedule(self.time+1/self.nodes[node]['packet_rate'],self._generate,node)

    def _measure(self,node):
        peers=self.graph[node]
        for peer in peers: self._send(node,peer,'PING',{'started':self.time},path=[node,peer])
        if node and 0 not in peers: self._send(node,0,'PING',{'started':self.time})
        self._schedule(self.time+1,self._measure,node)

    def _pilot_round(self,a):
        for b in self.graph[a]:
            if not self.nodes[a]['online']: continue
            self._message += 1
            reference = bytes(((i*29+self._message)%256) for i in range(64))
            frame = {'id':self._message,'s':a,'d':b,'v':self.version,'ttl':1,'k':'PILOT','p':reference}
            self.message_counts['PILOT'] += 1
            self._hop(frame,(a,b),0)
        self._schedule(self.time+self.nodes[a]['pilot_interval'],self._pilot_round,a)

    def _local_measurements(self,node):
        measurements = []
        for peer in self.graph[node]:
            incoming, outgoing = self.stats[(peer,node)], self.stats[(node,peer)]
            rtt = self.nodes[node]['peer_rtt'][peer]
            measurements.append({'neighbor_id':peer,
                'rx_rssi_dbm':round(statistics.mean(incoming['rssi']),1) if incoming['rssi'] else None,
                'rtt_ms':round(statistics.median(rtt),2) if rtt else None,
                'tx_frames':outgoing['attempts'],'rx_unique':outgoing['unique'],
                'delivery_pct':round(100*outgoing['unique']/outgoing['attempts'],1) if outgoing['attempts'] else None,
                'ber_simulated':incoming['pilot_errors']/incoming['pilot_bits'] if incoming['pilot_bits'] else None,
                'compared_bits':incoming['pilot_bits'],'error_bits':incoming['pilot_errors'],
                'distance_m':self.links[self.key(node,peer)]['distance_m']})
        return measurements

    def _report_round(self,node):
        if node:
            self._send(node,0,'NODE_REPORT',{'measurement_at':self.time, 'simulated':True,
                'link_measurements':self._local_measurements(node),
                'master_rtt_ms':round(statistics.median(self.nodes[node]['master_rtt']),2) if self.nodes[node]['master_rtt'] else None})
        self._schedule(self.time+2,self._report_round,node)

    def _available(self,node):
        if not self.nodes[node]['online']: return 0
        last = self.nodes[node]['last_pong']
        if last is None: return None if self.time < 3 else 0
        return int(self.time-last < 3)

    def _sample(self):
        sample = {'time':round(self.time,3),'topology_id':self.topology_id,'version':self.version,
                  'mixed_config':len(self._window_versions)>1,'availability':{},'goodput':{},'flow_rx':{},'flow_tx':{},'links':{}}
        for node in range(1,11):
            sample['availability'][node] = self._available(node)
            received = self.rx_flow[(0,node)]-self.previous_rx[(0,node)]
            sample['goodput'][node] = received*8/1000
            sample['flow_tx'][node] = (self.tx_flow[node]-self.previous_tx[node])*8/1000
        for (station,source),count in self.rx_flow.items():
            sample['flow_rx'][f'{station}:{source}'] = (count-self.previous_rx[(station,source)])*8/1000
        self.previous_tx, self.previous_rx = self.tx_flow.copy(), self.rx_flow.copy()
        for a,peers in self.graph.items():
            for b in peers:
                stats = self.stats[(a,b)]
                stats['last_ber'] = stats['window_errors']/stats['window_bits'] if stats['window_bits'] else None
                sample['links'][f'{a}:{b}'] = {'ber':stats['last_ber'], 'bits':stats['window_bits'],
                    'rssi':round(statistics.mean(stats['rssi']),1) if stats['rssi'] else None,
                    'rtt_ms':round(statistics.median(self.nodes[a]['peer_rtt'][b]),2) if self.nodes[a]['peer_rtt'][b] else None,
                    'delivery_pct':100*stats['unique']/stats['attempts'] if stats['attempts'] else None}
                stats['window_bits'] = stats['window_errors'] = 0
                up = self._live(a,b)
                if stats['up'] and not up:
                    stats['failures'] += 1
                    stats['down_since'] = self.time
                elif not stats['up'] and up:
                    stats['downtime'] += self.time-stats['down_since']
                    stats['down_since'] = None
                stats['up'] = up
        self.history.append(sample)
        self._window_versions = {self.version}
        # Bound duplicate and incomplete-fragment memory independently of traffic volume.
        self.received_fragments = {key:at for key,at in self.received_fragments.items() if self.time-at < 8}
        expired = [key for key,item in self.assemblies.items() if self.time-item['at'] > 5]
        for key in expired:
            del self.assemblies[key]
            self.counters['reassembly_timeout'] += 1
        if self.topology_id != 'topology_a' and self.transaction is None:
            if all(self._available(node) == 1 for node in range(1,11)): self.fallback_since = None
            elif self.fallback_since is None: self.fallback_since = self.time
            elif self.time-self.fallback_since >= 10: self.fallback('Masterpfad länger als zehn Sekunden unbestätigt')
        self._schedule(self.time+1,self._sample)

    def request_topology(self,topology_id):
        if topology_id not in self.topologies: raise ValueError('unknown topology')
        if self.transaction: raise ValueError('configuration change already pending')
        if topology_id == self.topology_id: return
        self.transaction_number += 1
        tx = self.transaction_number
        self.transaction = {'id':tx,'target':topology_id,'phase':'preparing',
                            'ready':{0},'scheduled':{0},'results':{0},'started':self.time}
        graph = adjacency(self.topologies[topology_id])
        self._log('CONFIG_PREPARE',f'Topologie vorbereiten: {topology_id}; alte Konfiguration bleibt aktiv.')
        for node in range(1,11):
            self._send(0,node,'CONFIG_PREPARE',{'transaction':tx,'topology_id':topology_id,'neighbors':graph[node]})
        self._schedule(self.time+8,self._configuration_timeout,tx)

    def _activate_candidate(self,tx):
        if not self.transaction or self.transaction['id'] != tx: return
        self._activate(self.transaction['target'])
        self.confirmed_links = set()
        self.transaction['phase'] = 'verifying'
        self._log('CONFIG_ACTIVATE',f'Gemeinsamer virtueller Aktivierungszeitpunkt: {self.topology_id}.')
        for node in range(1,11): self._send(node,0,'CONFIG_RESULT',{'transaction':tx,'active_version':self.version})
        for node,peers in self.graph.items():
            for peer in peers: self._send(node,peer,'LINK_REQUEST',{'version':self.version},path=[node,peer])

    def _activate(self,topology_id):
        self.topology_id = topology_id
        self.version += 1
        self._window_versions.add(self.version)
        self._build_routes()
        self.stats = defaultdict(self._empty_link_stats)
        self.link_epoch_time = self.time
        self.reported.clear()
        self.last_report.clear()
        for node in self.nodes.values():
            node['peer_rtt'].clear()
            node['master_rtt'].clear()
            node['last_pong'] = None

    def _configuration_timeout(self,tx):
        if self.transaction and self.transaction['id'] == tx: self.fallback('Konfigurationsbestätigung nicht vollständig')

    def fallback(self,reason='Manueller Rückfall'):
        self.transaction = None
        self.fallback_since = None
        self._activate('topology_a')
        self.confirmed_links = set(self.links)
        self._log('FALLBACK',f'{reason}; gespeicherte Topologie A geladen. Fehlerquellen bleiben bestehen.')
        for node in range(1,11): self._send(node,0,'FALLBACK_EVENT',{'reason':reason,'version':self.version})

    def set_node(self,node_id,online=None,tx_dbm=None,jitter_db=None):
        if node_id not in range(11): raise ValueError('unknown node')
        node = self.nodes[node_id]
        if node_id == 0 and online is False: raise ValueError('software master stays online in v1')
        if tx_dbm is not None and not 2 <= tx_dbm <= 20: raise ValueError('TX must be 2..20 dBm')
        if jitter_db is not None and not 0 <= jitter_db <= 2: raise ValueError('jitter must be 0..2 dB')
        if online is not None:
            restarted = online and not node['online']
            node['online'] = online
            if restarted:
                node['boot'] += 1
                node['last_pong'] = None
                self._hello(node_id)
        if tx_dbm is not None: node['tx_dbm'] = tx_dbm
        if jitter_db is not None: node['jitter_db'] = jitter_db
        self._log('NODE_SETTING',f'Knoten {node_id}: Zustand / Sendeleistung im Simulator geändert.')

    def snapshot(self):
        nodes = []
        for spec in self.topology['nodes']:
            i = spec['id']
            rtt = self.nodes[i]['master_rtt']
            nodes.append({**spec,'name':'Master' if i == 0 else f'K{i}',
                'online':self.nodes[i]['online'],'degree':len(self.graph[i]),'neighbors':self.graph[i],
                'available':1 if i == 0 else self._available(i), 'route':self.paths[i][0],
                'tx_dbm':self.nodes[i]['tx_dbm'],'jitter_db':self.nodes[i]['jitter_db'],
                'report_age':round(self.time-self.last_report[i],2) if i in self.last_report else None,
                'master_rtt_ms':round(statistics.median(rtt),2) if rtt else None,
                'measurements':deepcopy(self.reported.get(i,{}).get('link_measurements',[])) if i else self._local_measurements(0),
                'queued_frames':self.nodes[i]['queued']})
        links = []
        for spec in self.topology['links']:
            a,b = spec['a'],spec['b']
            stats = self.stats[(a,b)]
            links.append({**spec,'key':self.key(a,b),'up':self._live(a,b) and self.key(a,b) in self.confirmed_links,
                          'confirmed':self.key(a,b) in self.confirmed_links,
                          'blocked':self.key(a,b) in self.disabled_links,
                          'rssi_ab':round(statistics.mean(stats['rssi']),1) if stats['rssi'] else None,
                          'rssi_ba':round(statistics.mean(self.stats[(b,a)]['rssi']),1) if self.stats[(b,a)]['rssi'] else None,
                          'failure_rate_per_min':stats['failures']/max((self.time-self.link_epoch_time)/60,1/60),
                          'downtime_s':stats['downtime']+(self.time-stats['down_since'] if stats['down_since'] is not None else 0)})
        root_paths = self.paths[0]
        parents = {path[-2] for node,path in root_paths.items() if node}
        branches = [{'source':node,'path':list(reversed(path))} for node,path in root_paths.items() if node and node not in parents]
        transaction = {key:(sorted(value) if isinstance(value,set) else value) for key,value in self.transaction.items()} if self.transaction else None
        return {'schema_version':1,'simulated':True,'run_id':self.run_id,'revision':self.revision,
                'time':round(self.time,3),'seed':self.seed,'paused':self.paused,'speed':self.speed,
                'topology_id':self.topology_id,'config_version':self.version,'fallback_topology_id':'topology_a',
                'topologies':[{'id':item['id'],'name':item['name']} for item in self.topologies.values()],
                'settings':{'packet_rate':self.packet_rate,'payload_bytes':256,'pilot_interval':self.pilot_interval,'ack_success':self.ack_success},
                'nodes':nodes,'links':links,'disabled_links':sorted(self.disabled_links),'branches':branches,'transaction':transaction,
                'history':deepcopy(list(self.history)),'counters':dict(self.counters),'message_counts':dict(self.message_counts),
                'events':list(self.log),'frames':list(self.frames),'gateway':list(self.serial_log)}
