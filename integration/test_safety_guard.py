import unittest

from integration.safety_guard import SafetyGuard

FAN_50 = [{"name": "set_fan", "arguments": {"speed": 50}}]
HELMET = {"person": True, "helmet": True}
SAFE = {"distance_cm": 80.0, "pir": True, "stopped": False}


def alert(calls):
    return next(c["arguments"]["level"] for c in calls if c["name"] == "set_alert")


class SafetyGuardTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.guard = SafetyGuard(clock=lambda: self.now)

    def test_starts_held_until_approved(self):
        calls = self.guard.check(FAN_50, HELMET, SAFE)
        self.assertEqual(alert(calls), "yellow")
        self.guard.approve()
        self.assertEqual(self.guard.check(FAN_50, HELMET, SAFE), FAN_50)

    def test_no_helmet_stops_then_holds(self):
        self.guard.approve()
        no_helmet = {"person": True, "helmet": False}
        self.assertEqual(alert(self.guard.check(FAN_50, no_helmet, SAFE)), "yellow")  # first sight: warn only
        self.now = 1.0
        self.assertEqual(alert(self.guard.check(FAN_50, no_helmet, SAFE)), "red")
        held = self.guard.check(FAN_50, HELMET, SAFE)
        self.assertEqual(alert(held), "yellow")
        self.assertIn({"name": "set_fan", "arguments": {"speed": 0}}, held)

    def test_arduino_latch_wins_over_approval(self):
        self.guard.approve()
        calls = self.guard.check(FAN_50, HELMET, dict(SAFE, stopped=True))
        self.assertEqual(alert(calls), "yellow")
        self.assertEqual(alert(self.guard.check(FAN_50, HELMET, SAFE)), "yellow")

    def test_close_or_no_echo_is_red(self):
        self.guard.approve()
        self.assertEqual(alert(self.guard.check(FAN_50, HELMET, dict(SAFE, distance_cm=10.0))), "red")
        self.guard.approve()
        self.guard.check(FAN_50, HELMET, dict(SAFE, distance_cm=None))
        self.now = 1.0
        self.assertEqual(alert(self.guard.check(FAN_50, HELMET, dict(SAFE, distance_cm=None))), "red")

    def test_one_frame_blip_does_not_latch(self):
        self.guard.approve()
        calls = self.guard.check(FAN_50, {"person": False, "helmet": False}, SAFE)  # PIR blip
        self.assertEqual(alert(calls), "yellow")
        self.assertIn({"name": "set_fan", "arguments": {"speed": 0}}, calls)
        self.now = 0.5
        self.assertEqual(self.guard.check(FAN_50, HELMET, SAFE), FAN_50)  # cleared, still running

    def test_unseen_object_near_stops(self):
        self.guard.approve()
        nobody = {"person": False, "helmet": False}
        near = dict(SAFE, distance_cm=44.0, pir=False)
        self.assertEqual(alert(self.guard.check(FAN_50, nobody, near)), "yellow")
        self.now = 1.0
        self.assertEqual(alert(self.guard.check(FAN_50, nobody, near)), "red")

    def test_near_worker_caps_fast_green(self):
        self.guard.approve()
        fast = [{"name": "set_fan", "arguments": {"speed": 70}}, {"name": "set_alert", "arguments": {"level": "green"}}]
        calls = self.guard.check(fast, HELMET, dict(SAFE, distance_cm=20.0))
        self.assertEqual(calls, [{"name": "set_fan", "arguments": {"speed": 30}}, {"name": "set_alert", "arguments": {"level": "yellow"}}])


if __name__ == "__main__":
    unittest.main()
