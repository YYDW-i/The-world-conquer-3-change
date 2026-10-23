"""本机 WC3 离线 HQ 存档。保留未知 Protobuf 字段，不写付费或账号绑定状态。"""
from dataclasses import dataclass
import hashlib
import struct
from core.settings import native_memory, original_table


def read_varint(raw, pos):
    value = 0
    for shift in range(0, 70, 7):
        if pos >= len(raw):
            raise ValueError("Protobuf varint 截断")
        byte = raw[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, pos
    raise ValueError("Protobuf varint 过长")


def varint(value):
    if type(value) is not int or not 0 <= value < 1 << 64:
        raise ValueError("Protobuf 整数越界")
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    return bytes(out) + bytes([value])


@dataclass(frozen=True)
class Field:
    number: int
    wire: int
    value: int | bytes
    raw: bytes


def fields(raw):
    pos, result = 0, []
    while pos < len(raw):
        start = pos
        key, pos = read_varint(raw, pos)
        number, wire = key >> 3, key & 7
        if not 0 < number < 1 << 29:
            raise ValueError("Protobuf 字段号无效")
        if wire == 0:
            value, pos = read_varint(raw, pos)
        elif wire in (1, 5):
            length = 8 if wire == 1 else 4
            value = raw[pos:pos + length]
            pos += length
        elif wire == 2:
            length, pos = read_varint(raw, pos)
            value = raw[pos:pos + length]
            pos += length
        else:
            raise ValueError("尚未支持此 Protobuf wire 类型，拒绝写入")
        if pos > len(raw):
            raise ValueError("Protobuf 字段截断")
        result.append(Field(number, wire, value, raw[start:pos]))
    return result


def encode_field(number, wire, value):
    prefix = varint(number * 8 + wire)
    return prefix + (varint(value) if wire == 0 else varint(len(value)) + value)


def replace_scalar(raw, number, value):
    rows = fields(raw)
    found = [f for f in rows if f.number == number]
    if len(found) > 1 or found and found[0].wire != 0:
        raise ValueError("目标整数重复或类型不符")
    replacement = encode_field(number, 0, value)
    return b"".join(replacement if f.number == number else f.raw for f in rows) + (b"" if found else replacement)


def scalar(rows, number, default=0):
    found = [f for f in rows if f.number == number]
    if len(found) > 1 or found and found[0].wire != 0:
        raise ValueError("HQ 字段重复或类型不符")
    return found[0].value if found else default


class HeadquarterSave:
    def __init__(self, raw):
        if len(raw) < 28 or raw[:8] != b"YSAE\x01\x00\x00\x00":
            raise ValueError("不是本版本已验证的 HQ 存档封装")
        if struct.unpack_from("<I", raw, 8)[0] != len(raw) - 28:
            raise ValueError("HQ 存档长度不匹配")
        self.raw, self.payload = raw, raw[28:]
        if hashlib.md5(self.payload + native_memory(0x5af190, 10)).digest() != raw[12:28]:
            raise ValueError("HQ 存档校验失败，拒绝修改")
        self.rows = fields(self.payload)
        if not 1 <= scalar(self.rows, 2) <= 99:
            raise ValueError("HQ 等级不在已验证范围")

    def describe(self):
        medals = {}
        for f in self.rows:
            if f.number == 23:
                if f.wire != 2:
                    raise ValueError("HQ 奖章字段类型不符")
                rows = fields(f.value)
                ident = scalar(rows, 1)
                if ident in medals:
                    raise ValueError("HQ 奖章 ID 重复")
                medals[ident] = scalar(rows, 2)
        return {"level": scalar(self.rows, 2), "industry": scalar(self.rows, 4), "energy": scalar(self.rows, 5),
                "medals": scalar(self.rows, 6), "tech": scalar(self.rows, 7), "equipment_medals": medals}

    def encode(self, payload=None):
        if payload is None or payload == self.payload:
            return self.raw
        fields(payload)
        return (self.raw[:8] + struct.pack("<I", len(payload)) +
                hashlib.md5(payload + native_memory(0x5af190, 10)).digest() + payload)

    def boost(self):
        # 仅适用于离线个人存档，不重写绑定信息、商品购买状态或关卡进度。
        if any(f.number in (19, 20, 21) and f.value for f in self.rows):
            raise ValueError("此工具只修改未绑定在线账号的本地离线 HQ 存档")
        self.describe()
        maximum = max(r['Lv'] for r in original_table("HQSettings").data)
        payload = replace_scalar(self.payload, 2, maximum)
        for number, value in [(3, 0), (4, 9_999_999), (5, 9_999_999), (6, 999_999), (7, 9_999_999)]:
            payload = replace_scalar(payload, number, value)
        allowed = {r['Id'] for r in original_table("GeneralMedalSettings").rows if r.get('Open') is True}
        output, seen = [], set()
        for f in fields(payload):
            if f.number == 23 and scalar(fields(f.value), 1) in allowed:
                ident = scalar(fields(f.value), 1)
                output.append(encode_field(23, 2, replace_scalar(f.value, 2, 999)))
                seen.add(ident)
            else:
                output.append(f.raw)
        for ident in sorted(allowed - seen):
            output.append(encode_field(23, 2, encode_field(1, 0, ident) + encode_field(2, 0, 999)))
        result = self.encode(b"".join(output))
        checked = HeadquarterSave(result).describe()
        if checked['level'] != maximum or any(checked['equipment_medals'].get(i) != 999 for i in allowed):
            raise ValueError("HQ 回写自校验失败")
        return result
