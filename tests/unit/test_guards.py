"""错误输入和纯逻辑测试；真实游戏数据另在 integration 验证。"""
import copy
import unittest
from core.adb import parse_devices, choose_device
from core.formats import LanguageTable, WorldGrid
from core.mods import History
from core.common import ROOT, inside


class GuardTests(unittest.TestCase):
    def test_device_selection_must_be_explicit(self):
        items = parse_devices("List of devices attached\nemulator-5554 device model:test\nphone123 device usb:1\noffline1 offline\n")
        self.assertEqual(len(items), 3)
        with self.assertRaises(ValueError):
            choose_device(items, None)
        with self.assertRaises(ValueError):
            choose_device(items, "offline1")
        self.assertEqual(choose_device(items, "emulator-5554")["serial"], "emulator-5554")

    def test_duplicate_target_key_is_not_editable(self):
        raw = b"btn5_cancel=HQ\r\nbtn5_cancel=HQ2\r\n"
        table = LanguageTable(raw)
        self.assertEqual(table.encode(), raw)
        with self.assertRaises(ValueError):
            table.patch("btn5_cancel", "HQ", "MOD")

    def test_unsafe_text_and_unconfirmed_key(self):
        table = LanguageTable(b"text5_char=MODHQ \r\nbtn5_cancel=HQ\r\n")
        for key, value in [("unknown", "MOD"), ("btn5_cancel", "MOD\n"), ("btn5_cancel", "%d"), ("btn5_cancel", "新字形")]:
            with self.assertRaises(ValueError):
                table.patch(key, "HQ", value)

    def test_unknown_binary_rejected(self):
        for raw in [b"", b"YSAE", b"not-a-world-file" * 5]:
            with self.assertRaises(ValueError):
                WorldGrid(raw)

    def test_path_traversal(self):
        with self.assertRaises(ValueError):
            inside(ROOT / "mods", "../../outside")

    def test_undo_redo_isolated_snapshots(self):
        original = {"operations": []}
        history = History(original)
        changed = {"operations": [{"key": "one"}]}
        history.set(changed)
        changed["operations"].append({"key": "two"})
        self.assertEqual(len(history.current["operations"]), 1)
        history.undo()
        self.assertEqual(history.current, original)
        history.redo()
        self.assertEqual(len(history.current["operations"]), 1)
