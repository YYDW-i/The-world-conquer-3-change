"""全部使用本机真实 APK。不会连接设备、安装游戏或修改原版。"""
from pathlib import Path
from io import BytesIO
import copy
import json
import tempfile
import unittest
import zipfile
from PIL import Image
from core.common import ROOT, read_json, sha256, write_json, run
from core.apk import verify_original, check_zip, manifest
from core.formats import LanguageTable, BinaryView, WorldGrid, LANGUAGE_PATHS
from core.mods import apply_config
from core.build import build, diff_apks
from core.environment import command


class RealApkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = verify_original()
        cls.source = Path(cls.lock["backup"])
        cls.mod = ROOT / "mods/my_first_mod/mod.json"
        cls.config = read_json(cls.mod)

    def temporary_config(self, config):
        directory = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "mod.json"
        write_json(path, config)
        return path

    def test_original_hash_and_inventory(self):
        self.assertEqual(sha256(self.lock["source"]), self.lock["sha256"])
        self.assertEqual(sha256(self.source), self.lock["sha256"])
        inventory = read_json(ROOT / "workspace/analysis/inventory.json")
        with zipfile.ZipFile(self.source) as z:
            check_zip(z)
            self.assertEqual(len(inventory), len([i for i in z.infolist() if not i.is_dir()]))
            for item in inventory:
                self.assertEqual(sha256(z.read(item["path"])), item["sha256"], item["path"])

    def test_reject_non_apk_zip(self):
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            z.writestr("readme.txt", "not an APK")
        with zipfile.ZipFile(buffer) as z, self.assertRaises(ValueError):
            check_zip(z)

    def test_manifest_and_wrong_compatibility(self):
        info = manifest(self.source)
        expected = read_json(ROOT / "workspace/analysis/apk.json")
        for key in ["package", "version_name", "version_code", "min_sdk"]:
            self.assertEqual(info[key], expected[key])
        for key, wrong in [("apk_sha256", "0" * 64), ("package", "invalid.package"), ("version_code", -1), ("version_name", "bad")]:
            config = copy.deepcopy(self.config)
            config["compatibility"][key] = wrong
            with self.assertRaises(ValueError):
                apply_config(self.temporary_config(config))

    def test_lossless_real_languages_and_binary(self):
        with zipfile.ZipFile(self.source) as z:
            for path in LANGUAGE_PATHS:
                raw = z.read(path)
                self.assertEqual(LanguageTable(raw).encode(), raw)
            btl_count = 0
            for name in z.namelist():
                if name.endswith(".btl"):
                    raw = z.read(name)
                    self.assertEqual(BinaryView(raw).encode(), raw)
                    self.assertEqual(BinaryView(raw).words(1)[0]["uint32_le"], 3)
                    btl_count += 1
            self.assertEqual(btl_count, 297)
            raw = z.read("assets/world.bin")
            grid = WorldGrid(raw)
            self.assertEqual(grid.encode(), raw)
            self.assertEqual((grid.width, grid.height), (134, 48))
            self.assertEqual(grid.record(6431)["offset"] + 12, len(raw))
            with self.assertRaises(ValueError):
                grid.record(6432)
            with self.assertRaises(ValueError):
                WorldGrid(raw[:-1])

    def test_patch_exact_ranges_and_reapplication(self):
        _, patches, changes = apply_config(self.mod)
        self.assertEqual(len(patches), 2)
        with zipfile.ZipFile(self.source) as z:
            for change in changes:
                raw, output = z.read(change["path"]), patches[change["path"]]
                edit = change["edits"][0]
                offset = edit["offset"]
                self.assertEqual(raw[:offset], output[:offset])
                self.assertEqual(raw[offset + edit["old_length"]:], output[offset + edit["new_length"]:])
                self.assertEqual(LanguageTable(output).fields[edit["key"]].value, edit["after"])
                with self.assertRaises(ValueError):
                    LanguageTable(output).patch(edit["key"], edit["before"], edit["after"])

    def test_duplicate_conflict_and_bad_hash_rejected(self):
        for mutate in [lambda c: c["operations"].append(copy.deepcopy(c["operations"][0])),
                       lambda c: c["operations"][0].update(expected_sha256="0" * 64),
                       lambda c: c["operations"][0].update(type="binary_guess"),
                       lambda c: c["operations"][0].update(path="assets/../../classes.dex"),
                       lambda c: c["operations"][0].update(expected="wrong")]:
            config = copy.deepcopy(self.config)
            mutate(config)
            with self.assertRaises(ValueError):
                apply_config(self.temporary_config(config))

    def test_multiple_text_offsets_and_png_replacement(self):
        config = copy.deepcopy(self.config)
        with zipfile.ZipFile(self.source) as z:
            raw = z.read("assets/stringtable_cn.ini")
            table = LanguageTable(raw)
            config["operations"].append({"type": "text_set", "path": "assets/stringtable_cn.ini", "expected_sha256": sha256(raw),
                "key": "text5_main_career", "expected": table.fields["text5_main_career"].value, "value": "MOD 军事生涯"})
            path = self.temporary_config(config)
            _, patches, _ = apply_config(path)
            result = LanguageTable(patches["assets/stringtable_cn.ini"])
            self.assertEqual(result.fields["text5_main_career"].value, "MOD 军事生涯")
            self.assertEqual(result.fields["text5_main_conquest"].value, "MOD 征服世界")
            # 使用真实 PNG 改变一个像素，检验完整的图片配置路径和尺寸保护。
            name = next(n for n in z.namelist() if n.startswith("assets/") and n.endswith(".png") and not any(k in n for k in ["pay", "purchase", "shop"]))
            original = z.read(name)
            with Image.open(BytesIO(original)) as image:
                image.load()
                point = image.getpixel((0, 0))
                if isinstance(point, int):
                    replacement = (point + 1) % 256
                else:
                    replacement = ((point[0] + 1) % 256, *point[1:])
                image.putpixel((0, 0), replacement)
                image.save(path.parent / "replacement.png")
                image.resize((image.width + 1, image.height)).save(path.parent / "wrong-size.png")
            config["operations"] = [{"type": "png_replace", "path": name, "expected_sha256": sha256(original), "source": "replacement.png"}]
            write_json(path, config)
            _, patches, _ = apply_config(path)
            self.assertNotEqual(patches[name], original)
            config["operations"][0]["source"] = "wrong-size.png"
            write_json(path, config)
            with self.assertRaises(ValueError):
                apply_config(path)

    def test_build_signature_outputs_and_reproducibility(self):
        first = build(self.mod)
        second = build(self.mod)
        self.assertEqual(first["unsigned_sha256"], second["unsigned_sha256"])
        self.assertEqual(first["signed_sha256"], second["signed_sha256"])
        self.assertEqual(second["status"], "signed_and_verified")
        self.assertTrue(Path(second["signed"]).is_file())
        for scheme in ["v1", "v2", "v3"]:
            self.assertRegex(second["signature_verification"], rf"Verified using {scheme} scheme[^\r\n]*true")
        output = run(command("zipalign") + ["-P", "16", "-c", "4", second["signed"]])
        self.assertEqual(verify_original()["sha256"], self.lock["sha256"])
