"""Checks for guarded board provisioning."""

import unittest
from unittest.mock import patch
from backend.provision import Provisioner


class ProvisionTests(unittest.TestCase):
    def setUp(self):
        self.provisioner = Provisioner()
        self.ports = patch.object(self.provisioner, 'ports', return_value=[{'port': '/dev/test'}])
        self.ports.start()
        self.addCleanup(self.ports.stop)

    def test_flash_requires_confirmation_before_inspection(self):
        with patch.object(self.provisioner, '_inspect') as inspect:
            with self.assertRaises(ValueError):
                self.provisioner.flash({'port': '/dev/test'})
            inspect.assert_not_called()

    def test_flash_refuses_changed_board(self):
        with patch.object(self.provisioner, '_inspect', return_value={'mac': 'aa:bb:cc:dd:ee:ff', 'flash_mb': 4}), \
             patch('backend.provision.subprocess.run') as run:
            with self.assertRaises(ValueError):
                self.provisioner.flash({'port': '/dev/test', 'mac': '00:11:22:33:44:55', 'confirm': 'FLASH'})
            run.assert_not_called()

    def test_invalid_configuration_rejected_before_hardware(self):
        with patch.object(self.provisioner, '_inspect') as inspect:
            with self.assertRaises(ValueError):
                self.provisioner.deploy({'node_id': 'same', 'peer_id': 'same'})
            inspect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
