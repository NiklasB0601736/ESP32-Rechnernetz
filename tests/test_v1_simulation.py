import json
import math
from pathlib import Path
import threading
import unittest
import urllib.error
import urllib.request

from backend.server import SimulationService, make_server
from simulated_network import NetworkSimulation
from simulated_network.codec import encode, decode
from simulated_network.topology import load_topologies, adjacency, routes


class CodecTests(unittest.TestCase):
    def test_standard_vectors(self):
        vectors=[(0,'00'),(23,'17'),(24,'1818'),(1000,'1903e8'),(-1,'20'),(-1000,'3903e7'),
                 (False,'f4'),(True,'f5'),(None,'f6'),(b'\x01\x02','420102'),('a','6161'),([1,2],'820102')]
        for value,hex_value in vectors:
            self.assertEqual(encode(value).hex(),hex_value)
            self.assertEqual(decode(bytes.fromhex(hex_value)),value)

    def test_nested_roundtrip_and_reject_invalid(self):
        value={'type':'REPORT','source':10,'sample':[-67.5,None,False],'bytes':b'payload'}
        self.assertEqual(decode(encode(value)),value)
        for raw in (b'',b'\x18',b'\x01\x02',b'\x9f\xff',bytes.fromhex('a2616101616102')):
            with self.assertRaises(ValueError): decode(raw)
        with self.assertRaises(ValueError): encode(float('nan'))


class TopologyTests(unittest.TestCase):
    def test_two_distinct_complete_eleven_device_topologies(self):
        topologies=load_topologies()
        self.assertEqual(len(topologies),2)
        edge_sets=[]
        for topology in topologies.values():
            graph=adjacency(topology)
            self.assertEqual(set(graph),set(range(11)))
            self.assertTrue(all(2<=len(peers)<=3 for peers in graph.values()))
            self.assertEqual(len(routes(topology,0)),11)
            positions={node['id']:node for node in topology['nodes']}
            for link in topology['links']:
                a,b=positions[link['a']],positions[link['b']]
                self.assertAlmostEqual(link['distance_m'],math.hypot(a['x']-b['x'],a['y']-b['y']),places=2)
            edge_sets.append({tuple(sorted((link['a'],link['b']))) for link in topology['links']})
        self.assertNotEqual(*edge_sets)


class SimulationTests(unittest.TestCase):
    def test_packet_delivery_reports_fragmentation_and_byte_accounting(self):
        network=NetworkSimulation()
        network.advance(5)
        self.assertEqual(len(network.reported),10)
        self.assertTrue(all(network._available(node)==1 for node in range(1,11)))
        self.assertGreater(network.counters['forwarded_frames'],0)
        self.assertGreater(network.counters['ack_frames'],0)
        self.assertLessEqual(network.counters['max_frame_bytes'],250)
        self.assertEqual(network.counters['delivered_payload_bytes'],sum(count for (station,_),count in network.rx_flow.items() if station==0))
        for node in range(1,11): self.assertLessEqual(network.rx_flow[(0,node)],network.tx_flow[node])
        self.assertGreater(network.counters['wire_bytes'],network.counters['delivered_payload_bytes'])
        self.assertTrue(network.serial_log)
        json.dumps(network.snapshot(),allow_nan=False)

    def test_reproducible_seed_and_observation_does_not_advance_simulation(self):
        left,right=NetworkSimulation(13),NetworkSimulation(13)
        left.advance(4)
        for _ in range(8): right.advance(.5)
        self.assertEqual(list(left.history),list(right.history))
        self.assertEqual(left.counters,right.counters)
        before=(left.time,left.rng.getstate(),len(left._events))
        left.snapshot();left.snapshot()
        self.assertEqual(before,(left.time,left.rng.getstate(),len(left._events)))

    def test_distance_correlates_with_rssi_and_simulated_ber(self):
        network=NetworkSimulation()
        links=sorted(network.topology['links'],key=lambda item:item['distance_m'])
        near,far=links[0],links[-1]
        near_profile=network._profile(near['a'],near['b'])
        far_profile=network._profile(far['a'],far['b'])
        self.assertGreater(near_profile[1],far_profile[1])
        self.assertLess(near_profile[2],far_profile[2])
        network.advance(3)
        for (a,b),stats in network.stats.items():
            reference=network._profile(a,b)[1]
            self.assertTrue(all(abs(value-reference)<=1.00001 for value in stats['rssi']))

    def test_pilot_uses_comparison_bits_not_packet_loss(self):
        network=NetworkSimulation()
        network.advance(4)
        self.assertGreater(sum(stats['pilot_bits'] for stats in network.stats.values()),0)
        for stats in network.stats.values(): self.assertTrue(0<=stats['pilot_errors']<=stats['pilot_bits'])
        before=sum(stats['pilot_bits'] for stats in network.stats.values())
        for key in network.links: network.disabled_links.add(key)
        network.advance(2)
        self.assertEqual(sum(stats['pilot_bits'] for stats in network.stats.values()),before)
        self.assertTrue(all(item['ber'] is None for item in network.history[-1]['links'].values()))

    def test_confirmed_topology_transition(self):
        network=NetworkSimulation();network.advance(3)
        network.request_topology('topology_b')
        self.assertEqual(network.topology_id,'topology_a')
        self.assertEqual(network.transaction['phase'],'preparing')
        network.advance(5)
        self.assertEqual(network.topology_id,'topology_b')
        self.assertIsNone(network.transaction)
        for kind in ('CONFIG_PREPARE','CONFIG_READY','CONFIG_ACTIVATE','CONFIG_RESULT','LINK_REQUEST','LINK_CONFIRM'):
            self.assertGreater(network.message_counts[kind],0)
        self.assertTrue(any(sample['mixed_config'] for sample in network.history))

    def test_missing_confirmation_static_fallback_preserves_fault(self):
        network=NetworkSimulation();network.advance(2)
        key=next(iter(network.links));network.disabled_links.add(key)
        network.ack_success=False
        network.request_topology('topology_b');network.advance(9)
        self.assertEqual(network.topology_id,'topology_a')
        self.assertIsNone(network.transaction)
        self.assertIn(key,network.disabled_links)
        self.assertTrue(any(event['type']=='FALLBACK' for event in network.log))

    def test_neighbor_confirmation_is_required_before_application_resumes(self):
        network=NetworkSimulation();network.advance(3)
        original=network._send
        def lose_confirmation(source,destination,kind,payload,path=None):
            if kind=='LINK_CONFIRM': return None
            return original(source,destination,kind,payload,path)
        network._send=lose_confirmation
        network.request_topology('topology_b');network.advance(3)
        self.assertEqual(network.transaction['phase'],'verifying')
        self.assertEqual(len(network.transaction['results']),11)
        self.assertFalse(network.confirmed_links)
        before=network.tx_flow.copy();network.advance(1)
        self.assertEqual(network.tx_flow,before)
        network.advance(5)
        self.assertEqual(network.topology_id,'topology_a')
        self.assertIsNone(network.transaction)

    def test_offline_stops_application_traffic_and_rejoins(self):
        network=NetworkSimulation();network.advance(3)
        network.set_node(10,online=False)
        before=network.tx_flow[10];network.advance(4)
        self.assertEqual(network.tx_flow[10],before)
        self.assertEqual(network._available(10),0)
        network.set_node(10,online=True);network.advance(4)
        self.assertEqual(network.nodes[10]['boot'],2)
        self.assertEqual(network._available(10),1)
        self.assertGreater(network.tx_flow[10],before)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.service=SimulationService()
        self.server=make_server(port=0,service=self.service)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.base=f'http://127.0.0.1:{self.server.server_port}'

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.service.close()

    def post(self,data):
        request=urllib.request.Request(self.base+'/api/commands',data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(request) as response: return json.load(response)

    def test_api_connected_state_static_assets_and_errors(self):
        with urllib.request.urlopen(self.base+'/api/state') as response:
            self.assertEqual(len(json.load(response)['nodes']),11)
        for path in ('/','/app.js','/styles.css','/vendor/chart.umd.min.js'):
            with urllib.request.urlopen(self.base+path) as response: self.assertEqual(response.status,200)
        for payload in ({'request_id':'x','type':'set_node','node_id':10,'online':'false'},
                        {'request_id':'y','type':'set_speed','speed':0},
                        {'request_id':'z','type':'set_topology','topology_id':'custom'},
                        {'request_id':'q','type':'set_node','node_id':0,'online':False}):
            with self.assertRaises(urllib.error.HTTPError) as error: self.post(payload)
            self.assertEqual(error.exception.code,400)
        with self.assertRaises(urllib.error.HTTPError) as error: urllib.request.urlopen(self.base+'/%2e%2e/.git/config')
        self.assertEqual(error.exception.code,404)

    def test_pause_step_reset_and_idempotence(self):
        self.post({'request_id':'pause','type':'set_running','running':False})
        command={'request_id':'step','type':'step','seconds':1}
        self.assertEqual(self.post(command),self.post(command))
        self.assertEqual(self.service.network.time,1)
        with self.assertRaises(urllib.error.HTTPError): self.post(dict(command,seconds=2))
        self.post({'request_id':'reset','type':'reset','seed':23})
        self.assertTrue(self.service.network.paused)
        self.assertEqual(self.service.network.seed,23)
        self.assertEqual(self.service.network.time,0)

    def test_node_settings_travel_through_master_as_datagrams(self):
        self.post({'request_id':'tx','type':'set_node','node_id':10,'tx_dbm':10})
        self.assertEqual(self.service.network.nodes[10]['tx_dbm'],15)
        self.service.network.advance(1)
        self.assertEqual(self.service.network.nodes[10]['tx_dbm'],10)
        self.assertGreater(self.service.network.message_counts['NODE_CONFIG'],0)
        self.assertGreater(self.service.network.message_counts['COMMAND_RESULT'],0)


if __name__=='__main__': unittest.main(verbosity=2)
