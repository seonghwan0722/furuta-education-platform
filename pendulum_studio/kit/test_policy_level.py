"""No hardware: verify the trained-policy level-measurement lifecycle."""
import unittest
from types import SimpleNamespace
from kit_server import Server, Stop


class PolicyLevelTest(unittest.TestCase):
    def setUp(self):
        self.server = Server.__new__(Server)
        self.server.raw = b"trained-policy"
        self.server.link = SimpleNamespace(reply_session=object())
        self.server.trained_level = None
        self.messages = []
        self.server.msg = lambda *args: self.messages.append(args)
        self.calls = 0
        self.fit = dict(C=2048, A=1, phi_deg=12, tilt_deg=.4, resid=.2, seconds=3)

        def measure(*args):
            self.calls += 1
            return dict(self.fit)
        self.server.level = measure

    def run_level(self, note="trained-level-once", C=2048):
        return self.server.policy_level(None, None, C, note)

    def test_same_trained_policy_measures_once(self):
        first = self.run_level()
        second = self.run_level()
        self.assertEqual(self.calls, 1)
        self.assertEqual(first["A"], second["A"])
        self.assertTrue(second["reused"])
        self.assertIn(("level", "cached"), self.messages)

    def test_preset_measures_every_run_and_discards_trained_cache(self):
        self.run_level()
        self.run_level("")
        self.run_level("")
        self.run_level()
        self.assertEqual(self.calls, 4)

    def test_policy_connection_and_zero_changes_require_measurement(self):
        self.run_level()
        self.server.raw = b"next-policy"
        self.run_level()
        self.server.link.reply_session = object()
        self.run_level()
        self.run_level(C=2050)
        self.assertEqual(self.calls, 4)

    def test_failed_measurement_never_cached(self):
        for field, value in [("resid", 9), ("tilt_deg", 6), ("A", float("nan"))]:
            with self.subTest(field=field):
                old = self.fit[field]
                self.fit[field] = value
                with self.assertRaises(Stop):
                    self.run_level()
                self.assertIsNone(self.server.trained_level)
                self.fit[field] = old
        self.run_level()
        self.assertEqual(self.calls, 4)


if __name__ == "__main__":
    unittest.main()
