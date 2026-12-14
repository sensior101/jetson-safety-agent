"""Run: python3 -m unittest integration.test_serial_bridge"""

import unittest

from integration.serial_bridge import SerialBridge, parse_line


class FakeSerial:
    def __init__(self, lines=()):
        self.lines = list(lines)
        self.sent = []

    def reset_input_buffer(self):
        pass

    def readline(self):
        return self.lines.pop(0) if self.lines else b""

    def write(self, data):
        self.sent.append(data)


class SerialBridgeTest(unittest.TestCase):
    def test_skips_cut_line(self):
        ser = FakeSerial([b"0,P:1,S:0\r\n", b"D:42.5,L:310,P:1,S:0\r\n"])
        self.assertEqual(
            SerialBridge(ser=ser).read_sensors(),
            {"distance_cm": 42.5, "pir": True, "light": 310, "stopped": False, "mode": "normal"},
        )

    def test_no_echo_is_none(self):
        self.assertIsNone(parse_line("D:-1.0,L:0,P:0,S:1")["distance_cm"])

    def test_no_data_raises(self):
        with self.assertRaises(RuntimeError):
            SerialBridge(ser=FakeSerial()).read_sensors()

    def test_commands(self):
        ser = FakeSerial()
        bridge = SerialBridge(ser=ser)
        bridge.set_fan(50)
        bridge.set_alert("red")
        bridge.reset()
        self.assertEqual(ser.sent, [b"FAN:50\n", b"ALERT:red\n", b"RESET\n"])

    def test_bad_values_are_not_sent(self):
        ser = FakeSerial()
        bridge = SerialBridge(ser=ser)
        for call in (lambda: bridge.set_fan(101), lambda: bridge.set_alert("red\nRESET")):
            with self.assertRaises(ValueError):
                call()
        self.assertEqual(ser.sent, [])


if __name__ == "__main__":
    unittest.main()
