"""One local HTTP origin serves frontend, API and the simulation clock.

Standard library only. The network itself lives in the sibling package.
"""
import argparse
from collections import OrderedDict
import json
import math
import mimetypes
from pathlib import Path
import threading
import time
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from simulated_network import NetworkSimulation

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / 'frontend'


class SimulationService:
    def __init__(self, seed=7):
        self.lock = threading.RLock()
        self.network = NetworkSimulation(seed)
        self.revision, self.run_number = 0, 1
        self.responses = OrderedDict()
        self.stopped = threading.Event()
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._run,daemon=True,name='simulation-clock')
        self.thread.start()

    def _run(self):
        previous, accumulated = time.monotonic(), 0.
        while not self.stopped.wait(.02):
            now = time.monotonic()
            elapsed, previous = min(now-previous,.25), now
            with self.lock:
                if not self.network.paused:
                    accumulated += elapsed*self.network.speed
                    while accumulated >= .05:
                        self.network.advance(.05)
                        accumulated -= .05
                        self.revision += 1
                else:
                    accumulated = 0.

    def close(self):
        self.stopped.set()
        if self.thread: self.thread.join(timeout=3)

    def snapshot(self):
        with self.lock:
            data = self.network.snapshot()
            data['revision'] = self.revision
            return data

    @staticmethod
    def _number(value,minimum,maximum,name):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not minimum <= value <= maximum:
            raise ValueError(f'{name}: Zahl zwischen {minimum} und {maximum} erforderlich')
        return value

    def command(self, data):
        if not isinstance(data,dict): raise ValueError('JSON-Objekt erwartet')
        request_id = data.get('request_id')
        if not isinstance(request_id,str) or not 1 <= len(request_id) <= 100:
            raise ValueError('request_id fehlt oder ist ungültig')
        signature = json.dumps(data,sort_keys=True,allow_nan=False)
        with self.lock:
            if request_id in self.responses:
                previous, result = self.responses[request_id]
                if signature != previous: raise ValueError('request_id bereits für anderen Befehl verwendet')
                return result
            network, kind = self.network, data.get('type')
            if kind == 'set_topology':
                network.request_topology(data.get('topology_id'))
            elif kind == 'set_running':
                if not isinstance(data.get('running'),bool): raise ValueError('running muss boolesch sein')
                network.paused = not data['running']
            elif kind == 'step':
                if not network.paused: raise ValueError('Einzelschritt erfordert pausierte Simulation')
                network.advance(self._number(data.get('seconds',1),.05,5,'seconds'))
            elif kind == 'set_speed':
                network.speed = self._number(data.get('speed'),.25,5,'speed')
            elif kind == 'set_load':
                network.packet_rate = self._number(data.get('packets_per_second'),1,40,'packets_per_second')
                for node in range(1,11): network._send(0,node,'TRAFFIC_CONFIG',{'packet_rate':network.packet_rate})
            elif kind == 'set_pilot':
                network.pilot_interval = self._number(data.get('interval_s'),.5,5,'interval_s')
                for node in range(11): network._send(0,node,'MEASUREMENT_CONFIG',{'pilot_interval':network.pilot_interval})
            elif kind == 'set_ack':
                if not isinstance(data.get('success'),bool): raise ValueError('success muss boolesch sein')
                network.ack_success = data['success']
            elif kind == 'set_node':
                node = data.get('node_id')
                if isinstance(node,bool) or not isinstance(node,int) or node not in range(11): raise ValueError('Knoten muss 0..10 sein')
                if 'online' in data and not isinstance(data['online'],bool): raise ValueError('online muss boolesch sein')
                power = self._number(data['tx_dbm'],2,20,'tx_dbm') if 'tx_dbm' in data else None
                jitter = self._number(data['jitter_db'],0,2,'jitter_db') if 'jitter_db' in data else None
                if 'online' in data: network.set_node(node,online=data['online'])
                if power is not None or jitter is not None:
                    network._send(0,node,'NODE_CONFIG',{'tx_dbm':power,'jitter_db':jitter})
            elif kind == 'set_link':
                a,b,blocked = data.get('a'),data.get('b'),data.get('blocked')
                if any(isinstance(v,bool) or not isinstance(v,int) or v not in range(11) for v in (a,b)) or not isinstance(blocked,bool):
                    raise ValueError('Linkparameter ungültig')
                key = network.key(a,b)
                if key not in network.links: raise ValueError('Link gehört nicht zur aktuellen Topologie')
                if blocked: network.disabled_links.add(key)
                else: network.disabled_links.discard(key)
                network._log('LINK_SETTING',f'Link {key}: {"blockiert" if blocked else "freigegeben"}.')
            elif kind == 'fallback':
                network.fallback()
            elif kind == 'reset':
                seed = data.get('seed',network.seed)
                if isinstance(seed,bool) or not isinstance(seed,int) or not 0 <= seed <= 2**31-1: raise ValueError('Seed muss 0..2147483647 sein')
                self.run_number += 1
                self.network = NetworkSimulation(seed,f'run-{self.run_number}')
                self.network.paused = network.paused
            else:
                raise ValueError('Unbekannter Befehl')
            self.revision += 1
            response = {'accepted':True,'request_id':request_id,'revision':self.revision}
            self.responses[request_id] = (signature,response)
            while len(self.responses) > 256: self.responses.popitem(last=False)
            return response


def make_server(host='127.0.0.1',port=8000,service=None):
    service = service or SimulationService()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def _respond(self,status,body,content_type='application/json; charset=utf-8'):
            if not isinstance(body,bytes): body = json.dumps(body,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type',content_type)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers()
            try: self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError): pass

        def do_GET(self):
            path = unquote(urlsplit(self.path).path)
            if path == '/api/ports' and hasattr(service, 'provisioner'):
                try:
                    return self._respond(200, {'ports': service.provisioner.ports()})
                except ImportError:
                    return self._respond(500, {'error': 'pyserial fehlt'})
            if path == '/api/state': return self._respond(200,service.snapshot())
            if path == '/api/health':
                state = service.snapshot()
                return self._respond(200,{'ok':True,'simulated':state['simulated'],'devices':len(state['nodes'])})
            if path.startswith('/api/'): return self._respond(404,{'error':'Unbekannte API'})
            homepage = 'setup.html' if hasattr(service, 'provisioner') else ('index.html' if isinstance(service, SimulationService) else 'hardware.html')
            target = (FRONTEND/(path.lstrip('/') or homepage)).resolve()
            if not target.is_relative_to(FRONTEND.resolve()) or not target.is_file(): return self._respond(404,{'error':'Datei nicht gefunden'})
            content_type = mimetypes.guess_type(str(target))[0] or 'application/octet-stream'
            if target.suffix in ('.html','.js','.css'): content_type += '; charset=utf-8'
            self._respond(200,target.read_bytes(),content_type)

        def do_POST(self):
            path = urlsplit(self.path).path
            if path != '/api/commands' and not (path.startswith('/api/setup/') and hasattr(service, 'provisioner')):
                return self._respond(404,{'error':'Unbekannte API'})
            try:
                if path.startswith('/api/setup/'):
                    origin = self.headers.get('Origin')
                    expected_host = f'127.0.0.1:{self.server.server_port}'
                    if self.headers.get('Host') != expected_host or origin != f'http://{expected_host}':
                        raise ValueError('Einrichtung nur über dieselbe lokale Oberfläche erlaubt')
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 16384: raise ValueError('Ungültige Nachrichtenlänge')
                data = json.loads(self.rfile.read(length),parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nicht endliche Zahl')))
                if path.startswith('/api/setup/'):
                    if not isinstance(data, dict): raise ValueError('JSON-Objekt erwartet')
                    action = path.removeprefix('/api/setup/')
                    if action not in ('inspect', 'flash', 'deploy'): raise ValueError('Unbekannte Aktion')
                    result = getattr(service.provisioner, action)(data)
                else:
                    result = service.command(data)
                self._respond(200,result)
            except (ValueError,TypeError,UnicodeDecodeError,OSError,subprocess.TimeoutExpired) as error:
                self._respond(400,{'accepted':False,'error':str(error)})

    server = ThreadingHTTPServer((host,port),Handler)
    server.daemon_threads = True
    server.service = service
    return server


def main():
    parser = argparse.ArgumentParser(description='ESP32-Netzsimulation V1')
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=8000)
    parser.add_argument('--seed',type=int,default=7)
    parser.add_argument('--hardware-port', help='Serieller Port des ESP-Gateways; aktiviert Hardwarebetrieb')
    parser.add_argument('--setup', action='store_true', help='Lokale Board-Einrichtung öffnen')
    parser.add_argument('--measurement-output',default='esp/measurements/backend.jsonl')
    args = parser.parse_args()
    if args.setup and (args.hardware_port or args.host != '127.0.0.1'):
        parser.error('--setup benötigt localhost und darf nicht mit --hardware-port kombiniert werden')
    if args.setup:
        from .provision import Provisioner
        service = SimulationService(args.seed)
        service.provisioner = Provisioner()
    elif args.hardware_port:
        from .hardware import HardwareService
        service = HardwareService(args.hardware_port, args.measurement_output)
    else:
        service = SimulationService(args.seed)
    server = make_server(args.host,args.port,service)
    service.start()
    print(f'ESP32-Netzlabor: http://{args.host}:{server.server_port}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        service.close()
        server.server_close()
