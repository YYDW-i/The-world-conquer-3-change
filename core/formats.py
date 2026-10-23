"""局部字节补丁与只读二进制视图；不推测国家/城市字段。"""
from dataclasses import dataclass
import re
import struct

SAFE_TEXT_KEYS = {"text5_main_conquest", "text5_main_career", "btn5_confirm", "btn5_cancel", "btn5_config"}
LANGUAGE_PATHS = {f"assets/stringtable_{lang}.ini" for lang in ("cn", "tw", "en", "ja", "ko")}


@dataclass(frozen=True)
class TextField:
    key: str
    value: str
    start: int
    end: int


class LanguageTable:
    def __init__(self, raw):
        self.raw = raw
        raw.decode("utf-8-sig", errors="strict")
        self.fields = {}
        self.duplicate_keys = set()
        for match in re.finditer(rb"(?:\A|[\r\n])([A-Za-z0-9_]+)=([^\r\n]*)", raw):
            key = match[1].decode("ascii")
            if key in self.fields:
                self.duplicate_keys.add(key)
                continue
            self.fields[key] = TextField(key, match[2].decode("utf-8"), match.start(2), match.end(2))

    def encode(self):
        return self.raw

    def patch(self, key, expected, value):
        if key not in SAFE_TEXT_KEYS:
            raise ValueError("当前仅支持已核对的非付费界面文本白名单")
        if key in self.duplicate_keys:
            raise ValueError("该键在原版中有重复定义，未确认运行时选择规则，不能修改")
        if key not in self.fields or self.fields[key].value != expected:
            raise ValueError(f"旧值不匹配或补丁已应用：{key}")
        if not isinstance(value, str) or not value or len(value) > 64 or any(c in value for c in "\r\n\x00[]%"):
            raise ValueError("文本须为 1–64 字符且不能含换行、空字节或格式控制符")
        if expected == value:
            raise ValueError("新值与原值相同")
        # 游戏采用位图字库：只允许当前字库或原文已有的字符。
        glyphs = self.fields.get("text5_char")
        supported = set(glyphs.value if glyphs else "") | set(expected) | {" "}
        if set(value) - supported:
            raise ValueError("新文本含尚未验证的字形：" + "".join(sorted(set(value) - supported)))
        field = self.fields[key]
        replacement = value.encode("utf-8")
        return self.raw[:field.start] + replacement + self.raw[field.end:], {
            "key": key, "offset": field.start, "old_length": field.end - field.start,
            "new_length": len(replacement), "before": expected, "after": value}

    def add_city_label(self, ident, value):
        if type(ident) is not int or not 18000 <= ident <= 32000:
            raise ValueError("新增城市名称编号限 18000–32000")
        key = "city_cityname_" + str(ident)
        if key in self.fields:
            raise ValueError("新增城市名称编号已存在或补丁已应用")
        if not isinstance(value, str) or not 1 <= len(value) <= 24 or any(c in value for c in "\r\n\x00[]%=;"):
            raise ValueError("城市名称须为 1–24 字符且不含控制符")
        supported = set(self.fields.get("city_char", TextField("", "", 0, 0)).value) | {" "}
        supported |= set("".join(v.value for k, v in self.fields.items() if k.startswith("city_cityname_")))
        if set(value) - supported:
            raise ValueError("城市名称含原版城市字库未验证的字形")
        newline = b"\r\r\n" if b"\r\r\n" in self.raw else b"\r\n"
        addition = newline + key.encode("ascii") + b"=" + value.encode("utf-8") + newline
        return self.raw + addition, {"kind": "city_label", "key": key, "offset": len(self.raw), "old_length": 0,
                                     "new_length": len(addition), "before": None, "after": value}


@dataclass(frozen=True)
class BinaryView:
    raw: bytes

    def encode(self):
        """未解释区域原样保留，当前没有二进制写入 API。"""
        return self.raw

    def words(self, count=32):
        return [{"offset": offset, "uint32_le": struct.unpack_from("<I", self.raw, offset)[0],
                 "hex": self.raw[offset:offset + 4].hex()}
                for offset in range(0, min(len(self.raw) - len(self.raw) % 4, count * 4), 4)]


class WorldGrid(BinaryView):
    def __init__(self, raw):
        if len(raw) < 16 or raw[:4] != b"YSAE":
            raise ValueError("不支持的 world.bin 文件头")
        version, width, height = struct.unpack_from("<III", raw, 4)
        if version != 1 or width < 1 or height < 1 or len(raw) != 16 + width * height * 12:
            raise ValueError("world.bin 尺寸/长度不符合本地样本结构")
        super().__init__(raw)
        object.__setattr__(self, "width", width)
        object.__setattr__(self, "height", height)

    def record(self, index):
        if not 0 <= index < self.width * self.height:
            raise ValueError("格子索引越界")
        offset = 16 + index * 12
        words = struct.unpack_from("<III", self.raw, offset)
        return {"index": index, "record_column": index % self.width, "record_row": index // self.width,
                "offset": offset, "raw_hex": self.raw[offset:offset + 12].hex(), "words": words}

    def summary(self):
        return {"magic": "YSAE", "version_word": 1, "width_word": self.width, "height_word": self.height,
                "record_count": self.width * self.height, "stride": 12,
                "length_equation_valid": True, "semantic_status": "原生加载与格子坐标已确认；地形首字节 1 为海，其余未知字节只读"}
