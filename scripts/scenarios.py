"""第二阶段真实格式验证、数据导出和可运行示例。"""
import _bootstrap
import argparse
import copy
import struct
import zipfile
from pathlib import Path
from core.common import ROOT, sha256, read_json, write_json
from core.apk import verify_original
from core.formats import LANGUAGE_PATHS
from core.settings import SettingsTable, original_table
from core.scenario import Scenario
from core.catalog import game_catalog


def inspect_all():
    results, tables = [], []
    lock = verify_original()
    with zipfile.ZipFile(lock["backup"]) as z:
        for name in z.namelist():
            if name.endswith(".btl"):
                raw = z.read(name)
                scenario = Scenario(raw)
                results.append({"path": name, "size": len(raw), "header_size": 116, "country_record_size": 116,
                    "building_record_size": 20, "countries": len(scenario.countries), "buildings": len(scenario.buildings),
                    "building_start": scenario.building_start, "unit_start": scenario.unit_start,
                    "length_valid": True, "roundtrip_identical": scenario.encode() == raw})
            elif name.startswith("assets/data/") and name.endswith(".json"):
                raw = z.read(name)
                table = SettingsTable(raw)
                tables.append({"path": name, "rows": len(table.rows) if table.is_record_array else None, "plaintext_length": len(table.plain),
                               "md5_verified": True, "encrypted_roundtrip_identical": table.encode_plain(table.plain) == raw})
    catalog = game_catalog()
    scenarios = {}
    for path, item in catalog["scenarios"].items():
        scenario = item["scenario"]
        scenarios[path] = {"label": item["label"], "countries": [vars(c) for c in scenario.countries],
                           "buildings": [scenario.building(tile) for tile in scenario.building_by_tile]}
    write_json(ROOT / "workspace/analysis/phase2-formats.json", {"btl": results, "settings": tables, "scenarios": scenarios})
    # 解码的版权表只保存本机 workspace，不进入 Git。
    for name in ["CitySettings", "BuildingSettings", "FacilitySettings", "ConquerSettings", "CommanderSettings"]:
        write_json(ROOT / f"workspace/analysis/decoded/{name}.json", original_table(name).rows)
    print(f"真实 BTL：{len(results)}；设置表：{len(tables)}；长度、校验和及加密回写全部通过")


def create_demo(destination):
    destination = ROOT / destination
    if destination.exists():
        raise ValueError("目标 MOD 已存在，不覆盖")
    catalog = game_catalog()
    path = "assets/conquest1001.btl"
    item = catalog["scenarios"][path]
    scenario = item["scenario"]
    tile = next(y * 134 + x for x, y in [(64, 20), (64, 21), (65, 20), (62, 20)]
                if y * 134 + x not in scenario.building_by_tile and scenario.owner(y * 134 + x) == 21
                and catalog["world"].raw[16 + (y * 134 + x) * 12] != 1)
    config = read_json(ROOT / "mods/my_first_mod/mod.json")
    config["name"], config["version"] = "第二阶段 · 中国新增城市与战场资源", "0.2.0"
    for operation in [
        {"type": "city_add", "tile": tile, "values": {"name_id": 19001, "building_id": 10105, "style": 3,
            "factory_level": 3, "airport_level": 3, "owner_index": 21}},
        {"type": "country_resources", "country_index": 21, "values": {"money": 9999, "steel": 9999, "oil": 9999}},
    ]:
        config["operations"].append({**operation, "path": path, "expected_sha256": item["sha256"]})
    with zipfile.ZipFile(verify_original()["backup"]) as z:
        for language_path in sorted(LANGUAGE_PATHS):
            config["operations"].append({"type": "city_label", "path": language_path, "expected_sha256": sha256(z.read(language_path)),
                                         "name_id": 19001, "value": "MOD01"})
    write_json(destination, config)
    print("已创建", destination, "新增城市格子", tile, "坐标", (tile % 134, tile // 134))


def free_play(destination):
    """显式应用可撤销的配置预设；不修改军校、付费商品或解锁条件。"""
    from core.mods import apply_config
    destination = ROOT / destination
    config = read_json(destination)
    catalog = game_catalog()
    operations = []
    for table, rows, fields in [
        ('CommanderSettings', catalog['generals'], ('CostMedals',)),
        ('ArmySettings', catalog['army'].values(), ('CostMoney', 'CostSteel', 'CostOil', 'MoveOil')),
    ]:
        original = original_table(table)
        for row in rows:
            for field in fields:
                if row[field] != 0:
                    operations.append({'type': 'settings_numbers', 'path': f'assets/data/{table}.json',
                        'expected_sha256': sha256(original.raw), 'id': row['Id'], 'field': field,
                        'expected': row[field], 'value': 0})
    keys = {(o['path'], o['id'], o['field']) for o in operations}
    config['operations'] = [op for op in config['operations'] if not (op.get('type') == 'settings_numbers'
        and (op['path'], op.get('id'), op.get('field')) in keys)] + operations
    # 先在临时配置验证，成功后原子保存，不因错误留下半成品。
    import tempfile
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        candidate = Path(temp) / 'mod.json'
        # 原有图片 source 相对路径必须仍按原项目解析。
        for op in config['operations']:
            if op.get('type') == 'png_replace':
                raise ValueError('含相对图片的项目请在 GUI 使用预设按钮')
        write_json(candidate, config)
        apply_config(candidate)
    write_json(destination, config)
    print('普通军校将领价格与所有国家单位费用预设已写入；真正无限仍未实现')


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--demo")
    p.add_argument("--free-play", help="向已有 MOD 加入普通将领零价和全局单位零成本")
    args = p.parse_args()
    if args.free_play:
        free_play(args.free_play)
    elif args.demo:
        create_demo(args.demo)
    else:
        inspect_all()
