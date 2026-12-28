from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import rgb_rescue as r


class TestRescue(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root/"class/leds").mkdir(parents=True)
        self.rule = self.root/"test.rules"

    def led(self, model="8a47", number="12", kind="scrolllock", bits="ffffffff"):
        name = "input"+number
        device = self.root/model
        parent = device/name
        led = parent/(name+"::"+kind)
        led.mkdir(parents=True)
        (parent/"capabilities").mkdir(exist_ok=True)
        (parent/"capabilities/key").write_text(bits)
        (device/"idVendor").write_text("2a7a")
        (device/"idProduct").write_text(model)
        (self.root/"class/leds"/led.name).symlink_to(led)
        (led/"brightness").write_text("0")
        (led/"max_brightness").write_text("3")
        return led/"brightness"

    def test_discovery(self):
        self.led()
        self.led("1234","4")
        self.led("0074","18",bits="100")
        self.led("internal","3")
        self.assertEqual({x.ids[1] for x in r.scan(self.root)}, {"8a47","1234"})

    def test_native(self):
        self.led()
        self.led(kind="kbd_backlight")
        lights = r.scan(self.root)
        self.assertEqual([x.kind for x in lights], ["native"])
        self.assertIn("kbd_backlight", r.rule(lights[0], 1))

    def test_restore(self):
        p = self.led()
        with patch("rgb_rescue.yes", side_effect=[True, False]):
            r.setup(r.scan(self.root)[0])
        self.assertEqual(p.read_text().strip(), "0")

    def test_unsupported(self):
        self.led(kind="capslock")
        self.assertFalse(r.scan(self.root))

    def test_rollback(self):
        def fail():
            raise OSError("mock failure")
        with self.assertRaises(OSError):
            r.change(self.rule, r.MARK, fail)
        self.assertFalse(self.rule.exists())

    def test_install_remove(self):
        self.led()
        content = r.rule(r.scan(self.root)[0], 1)
        r.change(self.rule, content, lambda: None)
        self.assertIn("8a47", self.rule.read_text())
        r.change(self.rule, None, lambda: None)
        self.assertFalse(self.rule.exists())

    def test_unchanged_shortcut(self):
        self.led()
        with patch.object(r,"SYS", self.root), patch.object(r.sys,"argv",["rgb","learn"]), patch("builtins.input",return_value=""), patch("builtins.print") as output:
            r.main()
            self.assertIn("No tracked LED", output.call_args.args[0])
