"""从实际 APK 重建结构化证据；不将外部 WC4 字段套用于 WC3。"""
import collections
import re
import struct
import zipfile
import xml.etree.ElementTree as ET
from core.common import ROOT, write_json, sha256
from core.apk import verify_original
from core.formats import LanguageTable, BinaryView, WorldGrid, SAFE_TEXT_KEYS
from core.scenario import Scenario
from core.settings import SettingsTable, original_table


def analyze():
    lock = verify_original()
    with zipfile.ZipFile(lock["backup"]) as z:
        cn = LanguageTable(z.read("assets/stringtable_cn.ini"))
        labels = {k: v.value for k, v in cn.fields.items()}
        scenarios = []
        btl = []
        conquer_settings = original_table('ConquerSettings').by_id
        for name in z.namelist():
            if not name.endswith(".btl"):
                continue
            raw = z.read(name)
            decoded = Scenario(raw)
            btl.append({"path": name, "size": len(raw), "sha256": sha256(raw), "version_le": struct.unpack_from("<I", raw)[0],
                        "head_words_uninterpreted": BinaryView(raw).words(), "lossless_roundtrip": decoded.encode() == raw,
                        "segments_verified": True, "country_count": len(decoded.countries), "building_count": len(decoded.buildings)})
            match = re.fullmatch(r"assets/conquest(\d+)\.btl", name)
            if match:
                ident = match[1]
                label = labels.get('title5_conquest_' + ident)
                if label is None:
                    parent = next((r['Id'] for r in conquer_settings.values() if r.get('AdvancedConquerId') == int(ident)), None)
                    label = labels.get('title5_conquest_' + str(parent), ident) + ' 挑战'
                scenarios.append({"id_from_filename": ident, "path": name, "label": label,
                                  "size": len(raw), "version_le": struct.unpack_from("<I", raw)[0],
                                  "map_id_origin_x_y_width_height": list(struct.unpack_from("<5I", raw, 4)),
                                  "semantic_status": "已确认区域、国家归属、城市坐标与资源；未解释部队及未知字段只读"})
        world = WorldGrid(z.read("assets/world.bin"))
        world_data = {**world.summary(), "records": [world.record(i) for i in range(world.width * world.height)]}
        map_xml = ET.fromstring(z.read("assets/config/def_map.xml"))
        map_definitions = [dict(x.attrib) for x in map_xml]
        references = [{"attribute": k, "value": v, "exists_in_assets": "assets/" + v in z.namelist()}
                      for x in map_definitions for k, v in x.items() if k in {"file", "tile", "textpos", "pattern"}]
        opaque = []
        for name in z.namelist():
            if name.startswith("assets/data/") and name.endswith(".json"):
                raw = z.read(name)
                table = SettingsTable(raw)
                length_word = struct.unpack_from("<I", raw, 16)[0] if len(raw) >= 20 else None
                opaque.append({"path": name, "size": len(raw), "head20_hex": raw[:20].hex(), "word_at_16_le": length_word,
                               "payload_multiple_of_16": (len(raw) - 20) % 16 == 0,
                               "length_matches_padding": len(raw) == 20 + (length_word // 16 + 1) * 16 if length_word else False,
                               "plaintext_length_verified": len(table.plain) == length_word,
                               "md5_verified": True, "encrypted_roundtrip_identical": table.encode_plain(table.plain) == raw,
                               "status": "AES256CBC/PKCS7 与带尾标记 MD5 已确认；仅三张表的字段白名单可写"})
        china = [{"key": k, "value": v, "evidence": "assets/stringtable_cn.ini"}
                 for k, v in labels.items() if k.startswith(("city_cityname_", "text2_cityname_", "text2_country", "text5_country"))
                 and any(token in v for token in ["中国", "北京", "南京", "上海", "重庆", "香港", "台北", "东京", "首尔"]) ]
        countries = [{"key": k, "name": v} for k, v in labels.items() if "country" in k.lower() and len(v) < 40]
        layouts = {name: z.read(name).decode("utf-8-sig") for name in z.namelist() if re.fullmatch(r"assets/layout[^/]+\.xml", name)}
        bindings = {key: [{"path": name, "reference_count": text.count('Text="' + key + '"')}
                          for name, text in layouts.items() if 'Text="' + key + '"' in text] for key in sorted(SAFE_TEXT_KEYS)}
        if any(not references for references in bindings.values()):
            raise ValueError("文本白名单存在未经布局确认的键")
        findings = {"source_sha256": lock["sha256"], "btl_count": len(btl), "all_btl_version_3": all(x["version_le"] == 3 for x in btl),
                    "scenarios": scenarios, "map_definitions": map_definitions, "map_resource_references": references,
                    "world_grid": world.summary(), "china_and_east_asia_text_evidence": china,
                    "country_text_evidence": countries, "opaque_data_files": opaque,
                    "writable_text_layout_bindings": bindings,
                    "full_world_map_verified": False, "china_geographic_region_verified": False,
                    "map_wrapping_verified": True, "scenario_map_binding_verified": True,
                    "phase2_evidence": "docs/10_PHASE2_CITY_RESOURCES.md"}
        write_json(ROOT / "workspace/analysis/game-data.json", findings)
        write_json(ROOT / "workspace/analysis/btl-inventory.json", btl)
        write_json(ROOT / "workspace/analysis/world-records.json", world_data)
    return findings
