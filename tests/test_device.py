import json
from pathlib import Path
import tempfile
import unittest

import raven_tv as raven


class FakeTV:
    def __init__(self, installed, disabled=()):
        self.installed, self.disabled, self.operations = set(installed), set(disabled), []

    def packages(self, disabled=False):
        return set(self.disabled if disabled else self.installed)

    def set_disabled(self, package, disabled):
        self.operations.append((package, disabled))
        if disabled:
            self.disabled.add(package)
        else:
            self.disabled.discard(package)


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.profile = raven.load_profile()
        self.identity = {'model': self.profile['model'], 'sdk': self.profile['sdk'], 'identity': 'test-device'}

    def test_other_models_and_sdk_are_blocked(self):
        for extra in ({'model': 'Other TV'}, {'sdk': 26}):
            with self.assertRaises(ValueError):
                raven.supported(dict(self.identity, **extra), self.profile)

    def test_profile_never_disables_protected_services(self):
        chosen = set(self.profile['packages']) | set(self.profile['optional']['alexa'])
        self.assertFalse(chosen & raven.PROTECTED)
        self.assertNotIn('com.amazon.storm.lightning.tutorial', chosen)

    def test_preview_preserves_existing_disabled_packages(self):
        a, b = self.profile['packages'][:2]
        device = FakeTV((a, b, 'com.android.settings'), (b,))
        self.assertEqual(raven.plan(device, self.profile), [a])
        self.assertEqual(device.operations, [])

    def test_journal_restores_only_tool_changes(self):
        a, b = self.profile['packages'][:2]
        device = FakeTV((a, b), (b,))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'recovery.json')
            targets = raven.plan(device, self.profile)
            raven.apply(device, self.identity, self.profile, targets, path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(raven.restore(device, self.identity, self.profile, path), [a])
            self.assertTrue(a in device.disabled and b in device.disabled)
            raven.restore(device, self.identity, self.profile, path, True)
            self.assertNotIn(a, device.disabled)
            self.assertIn(b, device.disabled)

    def test_malicious_and_other_device_journals_are_rejected(self):
        a = self.profile['packages'][0]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'recovery.json')
            device = FakeTV((a,))
            raven.apply(device, self.identity, self.profile, (a,), path)
            with self.assertRaises(ValueError):
                raven.restore(device, dict(self.identity, identity='other-tv'), self.profile, path, True)
            journal = json.loads(path.read_text())
            journal['changes'][0]['package'] = 'com.android.settings'
            path.write_text(json.dumps(journal))
            device.operations.clear()
            with self.assertRaises(ValueError):
                raven.restore(device, self.identity, self.profile, path, True)
            self.assertEqual(device.operations, [])

    def test_pending_intent_can_be_restored_after_interruption(self):
        a = self.profile['packages'][0]
        device = FakeTV((a,), (a,))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'recovery.json')
            raven.save_journal(path, {'version': 1, 'profile': self.profile['id'], 'device': self.identity,
                               'changes': [{'package': a, 'previously_enabled': True, 'state': 'pending'}]})
            raven.restore(device, self.identity, self.profile, path, True)
            self.assertNotIn(a, device.disabled)


if __name__ == '__main__':
    unittest.main()
