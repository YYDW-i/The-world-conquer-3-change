"""经本 APK 原生读写函数验证的 WC3 BTL v3 分段模型。未知区段逐字节保留。"""
from dataclasses import dataclass
import struct
from core.formats import LanguageTable, WorldGrid
from core.settings import original_table

HEADER_SIZE = 116
COUNTRY_SIZE = 116
BUILDING_SIZE = 20
UNIT_SIZE = 28
CITY_FIELDS = {"name_id": (2, "h"), "building_id": (6, "H"), "style": (8, "B"),
               "factory_level": (9, "B"), "airport_level": (10, "B"), "launch_level": (11, "B"),
               "capital_id": (14, "b")}


def integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label}须为 {low}–{high} 的整数")
    return value


@dataclass(frozen=True)
class Country:
    index: int
    scenario_id: int
    nation_id: int
    money: int
    steel: int
    oil: int
    color: int


class Scenario:
    def __init__(self, raw, world_width=134, world_height=48):
        if len(raw) < HEADER_SIZE:
            raise ValueError("BTL 文件头被截断")
        self.raw = raw
        self.header = struct.unpack_from("<29i", raw)
        h = self.header
        if h[0] != 3 or any(h[i] < 0 for i in [2, 3, 4, 5, 6, 7, 8, 9, 10, 17, 18, 23, 24, 25, 27]):
            raise ValueError("不支持的 BTL 版本或负长度")
        self.world_width, self.world_height = world_width, world_height
        self.map_id, self.origin_x, self.origin_y, self.width, self.height = h[1:6]
        if not (self.map_id == 1 and 0 < self.width <= world_width and 0 < self.height <= world_height
                and self.origin_y + self.height <= world_height and 0 <= self.origin_x < world_width):
            raise ValueError("剧本地图区域越界或未支持的地图 ID")
        ownership_size = h[25] or self.width * self.height
        if ownership_size < self.width * self.height:
            raise ValueError("国家归属区域长度不足")
        self.country_start = HEADER_SIZE
        self.owner_start = HEADER_SIZE + h[6] * COUNTRY_SIZE
        self.building_start = self.owner_start + ownership_size
        self.unit_start = self.building_start + h[7] * BUILDING_SIZE
        self.tail_start = self.unit_start + h[8] * UNIT_SIZE
        expected = self.tail_start + h[9] * 32 + h[10] * 4 + h[17] * 28 + h[18] * 20 + h[23] * 8 + h[24] * 16 + h[27]
        if expected != len(raw):
            raise ValueError(f"BTL 分段长度不匹配：期望 {expected}，实际 {len(raw)}")
        self.countries = []
        for i in range(h[6]):
            words = struct.unpack_from("<29I", raw, HEADER_SIZE + i * COUNTRY_SIZE)
            self.countries.append(Country(i, words[0], words[1], *words[2:5], words[10]))
        self.buildings = [raw[self.building_start + i * 20:self.building_start + (i + 1) * 20] for i in range(h[7])]
        tiles = [struct.unpack_from("<h", b)[0] for b in self.buildings]
        if len(tiles) != len(set(tiles)) or any(not 0 <= t < world_width * world_height for t in tiles):
            raise ValueError("建筑格子重复或越界")
        self.building_by_tile = dict(zip(tiles, self.buildings))

    def encode(self):
        return self.raw

    def owner_offset(self, tile):
        integer(tile, 0, self.world_width * self.world_height - 1, "格子编号")
        x, y = tile % self.world_width, tile // self.world_width
        local_x = (x - self.origin_x) % self.world_width
        local_y = y - self.origin_y
        if not 0 <= local_x < self.width or not 0 <= local_y < self.height:
            raise ValueError("格子不在所选剧本区域内")
        return self.owner_start + local_y * self.width + local_x

    def owner(self, tile):
        value = self.raw[self.owner_offset(tile)]
        return value if value < 128 else value - 256

    def building(self, tile, raw=None):
        raw = raw if raw is not None else self.building_by_tile.get(tile)
        if raw is None:
            return None
        return {"tile": tile, "x": tile % self.world_width, "y": tile // self.world_width,
                "owner_index": self.owner(tile), **{k: struct.unpack_from("<" + fmt, raw, offset)[0] for k, (offset, fmt) in CITY_FIELDS.items()},
                "raw_hex": raw.hex()}

    def apply(self, operations, world=None, city_names=None):
        """同一资源一次批量重建，检测字段重叠；插入建筑时只更新数量与区段。"""
        output = bytearray(self.raw)
        records = list(self.buildings)
        by_tile = {struct.unpack_from("<h", raw)[0]: i for i, raw in enumerate(records)}
        touched, changes = set(), []
        def claim(key):
            if key in touched:
                raise ValueError(f"重复/冲突剧本补丁：{key}")
            touched.add(key)
        def set_owner(tile, value):
            integer(value, 0, len(self.countries) - 1, "国家索引")
            claim(("owner", tile))
            offset = self.owner_offset(tile)
            output[offset] = value
        for op in operations:
            kind = op.get("type")
            if kind == "country_resources":
                index = integer(op.get("country_index"), 0, len(self.countries) - 1, "国家索引")
                fields = op.get("values")
                if not isinstance(fields, dict) or not fields or set(fields) - {"money", "steel", "oil"}:
                    raise ValueError("仅支持战场金钱、钢铁、石油")
                for field, value in fields.items():
                    value = integer(value, 0, 9999, "战场资源（原引擎上限）")
                    claim(("country", index, field))
                    offset = HEADER_SIZE + index * COUNTRY_SIZE + {"money": 8, "steel": 12, "oil": 16}[field]
                    before = struct.unpack_from("<i", output, offset)[0]
                    struct.pack_into("<i", output, offset, value)
                    changes.append({"kind": kind, "country_index": index, "field": field, "offset": offset,
                                    "old_length": 4, "new_length": 4, "before": before, "after": value})
                continue
            if kind not in {"city_set", "city_add"}:
                raise ValueError("不支持的剧本补丁")
            tile = integer(op.get("tile"), 0, self.world_width * self.world_height - 1, "格子编号")
            self.owner_offset(tile)
            fields = op.get("values")
            if not isinstance(fields, dict) or not fields or set(fields) - (set(CITY_FIELDS) | {"owner_index"}):
                raise ValueError("含未确认的城市字段")
            if kind == "city_add":
                if tile in by_tile:
                    raise ValueError("目标格已有建筑记录；请使用属性修改，不能静默覆盖")
                if world is None or world.raw[16 + tile * 12] == 1:
                    raise ValueError("只能在已确认的陆地格添加城市")
                if self.owner(tile) < 0:
                    raise ValueError("不能在无国家归属的格子添加城市")
                claim(("city_add", tile))
                record = bytearray(BUILDING_SIZE)
                struct.pack_into("<h", record, 0, tile)
                record[8] = 1
                by_tile[tile] = len(records)
                records.append(bytes(record))
            elif tile not in by_tile:
                raise ValueError("目标格没有建筑记录")
            record = bytearray(records[by_tile[tile]])
            before_record = bytes(record)
            for field, value in fields.items():
                if field == "owner_index":
                    set_owner(tile, value)
                    continue
                claim(("city", tile, field))
                if field == "building_id":
                    row = original_table("BuildingSettings").by_id.get(value)
                    if not row or row["Type"] != 2:
                        raise ValueError("仅支持已确认的城市建筑 ID（10101–10109）")
                elif field == "name_id":
                    integer(value, 0, 32767, "城市名称编号")
                    if value and (city_names is None or "city_cityname_" + str(value) not in city_names):
                        raise ValueError("城市名称必须来自原版已存在的语言键")
                else:
                    limits = {"style": (1, 3), "factory_level": (0, 4), "airport_level": (0, 3), "launch_level": (0, 1), "capital_id": (0, 28)}
                    if field == "capital_id" and value != 0:
                        raise ValueError("新增首都标志的关联条件未验证，只允许清除，不允许凭空创建")
                    integer(value, *limits[field], field)
                offset, fmt = CITY_FIELDS[field]
                struct.pack_into("<" + fmt, record, offset, value)
            if kind == "city_add" and struct.unpack_from("<H", record, 6)[0] == 0:
                raise ValueError("添加城市必须设置 building_id")
            records[by_tile[tile]] = bytes(record)
            changes.append({"kind": kind, "tile": tile, "before_hex": before_record.hex(), "after_hex": record.hex(),
                            "values": fields, "record_size": BUILDING_SIZE,
                            "offset": self.building_start + by_tile[tile] * BUILDING_SIZE,
                            "old_length": 0 if kind == "city_add" else BUILDING_SIZE, "new_length": BUILDING_SIZE,
                            "owner_offset": self.owner_offset(tile) if "owner_index" in fields else None,
                            "building_count_offset": 28 if kind == "city_add" else None})
        body = b"".join(records)
        struct.pack_into("<I", output, 28, len(records))
        result = bytes(output[:self.building_start]) + body + self.raw[self.unit_start:]
        check = Scenario(result, self.world_width, self.world_height)
        if check.raw[check.unit_start:] != self.raw[self.unit_start:]:
            raise ValueError("未知后续区段发生变化")
        return result, changes
