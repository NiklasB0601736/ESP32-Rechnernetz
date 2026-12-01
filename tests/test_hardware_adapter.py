"""Contract checks for the two-node hardware adapter without attached boards."""

import json
from pathlib import Path
import tempfile
import unittest
from backend.hardware import HardwareService


class HardwareAdapterTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.output = Path(self.directory.name) / 'rounds.jsonl'
        self.service = HardwareService('unused', self.output, serial_factory=lambda **kwargs: None)
        self.service.connected = True

    def test_result_direction_and_persistence(self):
        self.service._accept({'type': 'measurement', 'status': 'ok', 'run_id': 'r1',
                              'sent': 100, 'received': 98, 'rssi_avg_dbm': -54,
                              'rtt_avg_ms': 21})
        state = self.service.snapshot()
        self.assertFalse(state['simulated'])
        self.assertIsNone(state['nodes'][0]['measurements'][0]['rx_rssi_dbm'])
        self.assertEqual(state['nodes'][1]['measurements'][0]['rx_rssi_dbm'], -54)
        self.assertEqual(state['nodes'][0]['measurements'][0]['delivery_pct'], 98)
        self.assertEqual(json.loads(self.output.read_text())['run_id'], 'r1')

    def test_timeout_remains_unknown_and_commands_are_idempotent(self):
        self.service._accept({'type': 'measurement', 'status': 'report_timeout', 'run_id': 'r2',
                              'sent': 100, 'received': None})
        metric = self.service.snapshot()['nodes'][0]['measurements'][0]
        self.assertIsNone(metric['delivery_pct'])
        command = {'type': 'set_running', 'running': True, 'request_id': 'one'}
        self.assertEqual(self.service.command(command), self.service.command(command))
        with self.assertRaises(ValueError):
            self.service.command(dict(command, running=False))
        with self.assertRaises(ValueError):
            self.service.command({'type': 'set_node', 'request_id': 'two'})


if __name__ == '__main__':
    unittest.main()
