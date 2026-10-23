"""实际 ELF 补丁边界、恢复原版经济和本地真实 HQ 存档回归。"""
import copy
from io import BytesIO
import struct
import unittest
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from core.common import ROOT
from core.mods import apply_config
from core.native import NATIVE_PATH, apply_native
from core.settings import native_image
from core.profile import HeadquarterSave, fields, varint, read_varint, encode_field
from core.scenario import Scenario
from core.apk import verify_original
import zipfile


class Phase3Tests(unittest.TestCase):
    def test_native_patch_exact_ranges_and_loaded_code(self):
        original, _ = native_image()
        changed, edits = apply_native(original, [{'type': 'offline_storage'}, {'type': 'hq_resources'}])
        permitted = {i for e in edits for i in range(e['offset'], e['offset'] + e['old_length'])}
        self.assertEqual(len(changed), len(original))
        self.assertTrue({i for i, (a,b) in enumerate(zip(original, changed)) if a != b} <= permitted)
        elf = ELFFile(BytesIO(changed))
        first = next(elf.iter_segments())
        self.assertGreater(first['p_filesz'], 0x731690 + 32)
        self.assertEqual(first['p_flags'], 5)
        decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        code = list(decoder.disasm_lite(changed[0x731690:0x731690 + 28], 0x731690))
        self.assertEqual([i[2] for i in code], ['cbz','b','mov','adr','mov','bl','b'])
        self.assertEqual(code[1][3], '#0x12cd04')
        self.assertEqual(code[-1][3], '#0x12ccf8')
        self.assertIn('/files/', changed[0x7316b0:0x731700].decode(errors='ignore'))
        for a in [0x139db4,0x139e04,0x139e54,0x139ea4,0x139f60,0x139fc8,0x13a078,0x13a0e0,
                  0x13a190,0x13a1f8,0x13a2a8,0x13a310]:
            self.assertEqual(next(decoder.disasm_lite(original[a:a+4],a))[2], 'csel')
            self.assertEqual(next(decoder.disasm_lite(changed[a:a+4],a))[2], 'nop')
        # 原签名检查、内购、表数据和其余原生代码不在修改范围内。
        self.assertEqual(changed[0x12b988:0x12bd18],original[0x12b988:0x12bd18])
        self.assertEqual(changed[0x271150:0x271308],original[0x271150:0x271308])

    def test_native_invalid_hash_and_duplicate_rejected(self):
        raw,_ = native_image()
        for source,ops in [(raw[:-1],[{'type':'hq_resources'}]),(raw,[{'type':'hq_resources'}]*2),
                           (raw,[{'type':'unknown'}])]:
            with self.assertRaises(ValueError): apply_native(source,ops)

    def test_default_preserves_original_war_economy(self):
        config,patches,_=apply_config(ROOT/'mods/city_lab/mod.json')
        self.assertIn(NATIVE_PATH,patches)
        self.assertNotIn('assets/data/ArmySettings.json',patches)
        self.assertNotIn('assets/data/CommanderSettings.json',patches)
        self.assertFalse(any(o['type']=='country_resources' for o in config['operations']))
        with zipfile.ZipFile(verify_original()['backup']) as z:
            before=Scenario(z.read('assets/conquest1001.btl'))
        after=Scenario(patches['assets/conquest1001.btl'])
        self.assertEqual(after.countries,before.countries)

    def test_real_local_hq_roundtrip_and_unknown_field_preservation(self):
        path=ROOT/'output/wc3-hq.sav'
        if not path.exists(): self.skipTest('设备采集的本地 HQ 副本尚不存在；不提交玩家存档')
        raw=path.read_bytes(); save=HeadquarterSave(raw)
        self.assertEqual(save.encode(),raw)
        changed=HeadquarterSave(save.boost())
        self.assertEqual(changed.describe()['level'],99)
        self.assertEqual(len(changed.describe()['equipment_medals']),55)
        self.assertEqual(set(changed.describe()['equipment_medals'].values()),{999})
        touched={2,3,4,5,6,7,23}
        self.assertEqual([f.raw for f in save.rows if f.number not in touched],
                         [f.raw for f in changed.rows if f.number not in touched])
        self.assertEqual(changed.boost(),changed.raw)
        corrupt=bytearray(raw);corrupt[-1]^=1
        with self.assertRaises(ValueError):HeadquarterSave(bytes(corrupt))
        bound=HeadquarterSave(save.encode(save.payload+encode_field(19,2,b'bound-test')))
        with self.assertRaises(ValueError):bound.boost()

    def test_wire_bounds_and_unknown_bytes(self):
        for value in [0,127,128,999,9999999,2**64-1]:
            encoded=varint(value);self.assertEqual(read_varint(encoded,0),(value,len(encoded)))
        sample=encode_field(200,2,b'unknown\0bytes')+encode_field(2,0,99)
        self.assertEqual(b''.join(f.raw for f in fields(sample)),sample)
        for raw in [b'\x80',b'\x0a\x05abc',b'\0',b'\x0b']:
            with self.assertRaises(ValueError):fields(raw)
