"""第二阶段使用原始 APK 的分段完整性、设置表与写入边界回归。"""
import copy
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from core.apk import verify_original
from core.common import ROOT, read_json, write_json, sha256
from core.formats import LanguageTable, WorldGrid
from core.mods import apply_config
from core.scenario import Scenario
from core.settings import SettingsTable, original_table, recruitable_generals
from core.integrity import BattleChecksums
import hashlib


class Phase2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = verify_original()
        with zipfile.ZipFile(cls.lock['backup']) as z:
            cls.raw = z.read('assets/conquest1001.btl')
            cls.world = WorldGrid(z.read('assets/world.bin'))
            cls.language = LanguageTable(z.read('assets/stringtable_cn.ini'))
        cls.scenario = Scenario(cls.raw)

    def config(self, operations):
        config = read_json(ROOT / 'mods/my_first_mod/mod.json')
        config['operations'] = operations
        directory = tempfile.TemporaryDirectory(dir=ROOT / 'workspace')
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / 'mod.json'
        write_json(path, config)
        return path

    def test_all_real_btl_segments_and_all_encrypted_tables(self):
        btl, settings = 0, 0
        with zipfile.ZipFile(self.lock['backup']) as z:
            for name in z.namelist():
                raw = z.read(name) if name.endswith(('.btl', '.json')) else None
                if name.endswith('.btl'):
                    scenario = Scenario(raw)
                    self.assertEqual(scenario.encode(), raw, name)
                    self.assertEqual(scenario.apply([])[0], raw, name)
                    btl += 1
                elif name.startswith('assets/data/') and name.endswith('.json'):
                    table = SettingsTable(raw)
                    self.assertEqual(table.encode_plain(table.plain), raw, name)
                    settings += 1
        self.assertEqual((btl, settings), (297, 37))

    def test_add_city_keeps_all_old_records_and_downstream_bytes(self):
        s = self.scenario
        op = {'type': 'city_add', 'tile': 2744, 'values': {'name_id': 10130,
            'building_id': 10105, 'style': 3, 'factory_level': 3, 'airport_level': 3, 'owner_index': 21}}
        raw, edits = s.apply([op], self.world, self.language.fields)
        changed = Scenario(raw)
        self.assertEqual(len(raw), len(self.raw) + 20)
        self.assertEqual(changed.header[7], s.header[7] + 1)
        self.assertEqual(raw[:28], self.raw[:28])
        self.assertEqual(raw[32:s.unit_start], self.raw[32:s.unit_start])
        self.assertEqual(raw[changed.unit_start:], self.raw[s.unit_start:])
        self.assertEqual(changed.buildings[:-1], s.buildings)
        self.assertEqual(changed.building(2744)['factory_level'], 3)
        self.assertEqual(edits[0]['old_length'], 0)

    def test_existing_city_and_country_only_change_claimed_bytes(self):
        s = self.scenario
        ops = [{'type': 'city_set', 'tile': 2743, 'values': {'factory_level': 4, 'airport_level': 3}},
               {'type': 'country_resources', 'country_index': 21, 'values': {'money': 9999, 'steel': 8888, 'oil': 7777}}]
        raw, _ = s.apply(ops, self.world, self.language.fields)
        building_offset = s.building_start + list(s.building_by_tile).index(2743) * 20
        allowed = {building_offset + 9, building_offset + 10} | set(range(116 + 21 * 116 + 8, 116 + 21 * 116 + 20))
        self.assertTrue({i for i, (a, b) in enumerate(zip(self.raw, raw)) if a != b} <= allowed)
        self.assertEqual(Scenario(raw).countries[21].money, 9999)
        self.assertEqual(raw[s.unit_start:], self.raw[s.unit_start:])

    def test_bad_city_resource_unknown_field_and_overlap_rejected(self):
        invalid = [
            {'type': 'city_add', 'tile': 2743, 'values': {'building_id': 10105}},
            {'type': 'city_add', 'tile': 2744, 'values': {'building_id': 10201}},
            {'type': 'city_set', 'tile': 2744, 'values': {'building_id': 10105}},
            {'type': 'city_set', 'tile': 2743, 'values': {'factory_level': 5}},
            {'type': 'city_set', 'tile': 2743, 'values': {'capital_id': 1}},
            {'type': 'city_set', 'tile': 2743, 'values': {'guessed_flag': 1}},
            {'type': 'city_set', 'tile': 2743, 'values': {'name_id': 19002}},
            {'type': 'country_resources', 'country_index': 21, 'values': {'money': 10000}},
            {'type': 'country_resources', 'country_index': 21, 'values': {'medals': 100}},
        ]
        for op in invalid:
            with self.subTest(op=op), self.assertRaises(ValueError):
                self.scenario.apply([op], self.world, self.language.fields)
        op = {'type': 'city_set', 'tile': 2743, 'values': {'factory_level': 3}}
        with self.assertRaises(ValueError):
            self.scenario.apply([op, op], self.world, self.language.fields)
        with self.assertRaises(ValueError):
            Scenario(self.raw[:-1])

    def test_settings_numeric_edit_preserves_other_plaintext(self):
        table = original_table('CommanderSettings')
        row = recruitable_generals()[0]
        result = SettingsTable(table.replace_numbers([(row['Id'], 'CostMedals', row['CostMedals'], 0)]))
        expected = copy.deepcopy(table.data)
        next(r for r in expected if r['Id'] == row['Id'])['CostMedals'] = 0
        self.assertEqual(result.data, expected)
        # 替换前后只删去同一目标数值 token，其他明文字节完全相同。
        start = next(i for i, (a, b) in enumerate(zip(table.plain, result.plain)) if a != b)
        self.assertEqual(table.plain[:start] + table.plain[start + len(str(row['CostMedals'])):],
                         result.plain[:start] + result.plain[start + 1:])
        with self.assertRaises(ValueError):
            table.replace_numbers([(row['Id'], 'CostMedals', -1, 0)])
        with self.assertRaises(ValueError):
            table.replace_numbers([(row['Id'], 'CostMedals', row['CostMedals'], 0)] * 2)
        broken = bytearray(table.raw)
        broken[0] ^= 1
        with self.assertRaises(ValueError):
            SettingsTable(bytes(broken))

    def test_configuration_blocks_paid_generals_and_unlock_fields(self):
        table = original_table('CommanderSettings')
        row = recruitable_generals()[0]
        base = {'type': 'settings_numbers', 'path': 'assets/data/CommanderSettings.json',
                'expected_sha256': sha256(table.raw), 'id': row['Id'], 'field': 'CostMedals', 'expected': row['CostMedals'], 'value': 0}
        _, patches, _ = apply_config(self.config([base]))
        self.assertEqual(SettingsTable(patches[base['path']]).by_id[row['Id']]['CostMedals'], 0)
        paid = {r.get(k) for r in original_table('PaySettings').rows for k in ['CommanderId', 'CommanderId2']}
        self.assertFalse(paid & {r['Id'] for r in recruitable_generals()})
        for override in [{'id': 1001, 'expected': table.by_id[1001]['CostMedals']},
                         {'field': 'SchoolId', 'expected': row['SchoolId']},
                         {'field': 'Type', 'expected': row['Type']}]:
            with self.assertRaises(ValueError):
                apply_config(self.config([{**base, **override}]))

    def test_demo_adds_named_city_and_preserves_original(self):
        _, patches, _ = apply_config(ROOT / 'mods/city_lab/mod.json')
        scenario = Scenario(patches['assets/conquest1001.btl'])
        self.assertEqual(scenario.building(2744)['name_id'], 19001)
        self.assertEqual(scenario.countries[21], self.scenario.countries[21])
        for name, raw in patches.items():
            if name.startswith('assets/stringtable_'):
                self.assertEqual(LanguageTable(raw).fields['city_cityname_19001'].value, 'MOD01')
        self.assertEqual(verify_original()['sha256'], self.lock['sha256'])

    def test_city_label_boundaries_and_existing_key_protection(self):
        raw, _ = self.language.add_city_label(19001, 'MOD01')
        self.assertTrue(raw.startswith(self.language.raw))
        for ident, value in [(10130, 'MOD01'), (19001, '%s'), (19001, 'x\n'), (40000, 'MOD01')]:
            with self.assertRaises(ValueError):
                self.language.add_city_label(ident, value)

    def test_battle_checksums_match_original_and_modified_scenario(self):
        with zipfile.ZipFile(self.lock['backup']) as z:
            original = BattleChecksums(z.read('assets/ch_battle.bin'))
            self.assertEqual(original.count, 177)
            original.verify_files(z)
            _, patches, _ = apply_config(ROOT / 'mods/city_lab/mod.json')
            changed = BattleChecksums(patches['assets/ch_battle.bin'])
            offset = original.entries['assets/conquest1001.btl']
            self.assertEqual(changed.raw[offset:offset+16], hashlib.md5(patches['assets/conquest1001.btl']).digest())
            allowed = set(range(4, 20)) | set(range(offset, offset + 16))
            self.assertTrue({i for i, (a,b) in enumerate(zip(original.raw, changed.raw)) if a != b} <= allowed)
            broken = bytearray(original.raw)
            broken[4] ^= 1
            with self.assertRaises(ValueError):
                BattleChecksums(bytes(broken))
