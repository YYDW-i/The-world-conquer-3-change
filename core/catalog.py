"""从实际原版导入可供 GUI 使用的场景、城市、国家及设置元数据。"""
from functools import lru_cache
import re
import zipfile
from core.apk import verify_original
from core.common import sha256
from core.formats import LanguageTable, WorldGrid
from core.scenario import Scenario
from core.settings import original_table, recruitable_generals


@lru_cache(maxsize=1)
def game_catalog():
    with zipfile.ZipFile(verify_original()["backup"]) as z:
        language = LanguageTable(z.read("assets/stringtable_cn.ini"))
        labels = {k: v.value for k, v in language.fields.items()}
        world = WorldGrid(z.read("assets/world.bin"))
        paths = sorted(name for name in z.namelist() if re.fullmatch(r"assets/conquest\d+\.btl", name))
        scenarios = {}
        settings = original_table("ConquerSettings").by_id
        for path in paths:
            ident = int(re.search(r"(\d+)\.btl", path)[1])
            raw = z.read(path)
            scenario = Scenario(raw, world.width, world.height)
            year = labels.get(f"title5_conquest_{ident}")
            if year is None:
                parent = next((r["Id"] for r in settings.values() if r.get("AdvancedConquerId") == ident), None)
                year = labels.get(f"title5_conquest_{parent}", str(ident)) + " 挑战"
            scenarios[path] = {"id": ident, "label": year, "scenario": scenario, "sha256": sha256(raw)}
    buildings = original_table("BuildingSettings").by_id
    return {"labels": labels, "world": world, "scenarios": scenarios, "buildings": buildings,
            "cities": {int(k.rsplit("_", 1)[1]): v for k, v in labels.items() if k.startswith("city_cityname_")},
            "generals": recruitable_generals(), "army": original_table("ArmySettings").by_id}
