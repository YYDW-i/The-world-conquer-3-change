"""本 APK 设置表封装：AES-256-CBC / PKCS7 / 带尾标记的 MD5。

常量从本地原版 ELF 读取，不将提取出的密钥或版权配置提交到仓库。
"""
from functools import lru_cache
from io import BytesIO
import hashlib
import json
import re
import struct
import zipfile
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7
from elftools.elf.elffile import ELFFile
from core.common import sha256
from core.apk import verify_original


@lru_cache(maxsize=1)
def native_image():
    with zipfile.ZipFile(verify_original()["backup"]) as z:
        raw = z.read("lib/arm64-v8a/libeasytech.so")
    if sha256(raw) != "b0d71b4bfb55e813c08e1ba56459b2f68bff6e5530a73093fdc14963e5ff7001":
        raise ValueError("设置表封装仅确认适用于本地 WC3 1.10.6 原版 ELF")
    elf = ELFFile(BytesIO(raw))
    return raw, tuple((s['p_vaddr'], s['p_offset'], s['p_filesz']) for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD')


def native_memory(address, size):
    raw, segments = native_image()
    for base, offset, length in segments:
        if base <= address < address + size <= base + length:
            start = address - base + offset
            return raw[start:start + size]
    raise ValueError("ELF 常量地址越界")


@lru_cache(maxsize=1)
def codec_constants():
    key_pointer, iv_pointer = struct.unpack("<QQ", native_memory(0x783680, 16))
    return native_memory(key_pointer, 32), native_memory(iv_pointer, 16), native_memory(0x5c3d18, 4)


class SettingsTable:
    def __init__(self, raw):
        if len(raw) < 36 or (len(raw) - 20) % 16:
            raise ValueError("设置表封装长度错误")
        key, iv, suffix = codec_constants()
        decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        padded = decryptor.update(raw[20:]) + decryptor.finalize()
        unpadder = PKCS7(128).unpadder()
        self.plain = unpadder.update(padded) + unpadder.finalize()
        if len(self.plain) != struct.unpack_from("<I", raw, 16)[0]:
            raise ValueError("设置表明文长度与头字段不一致")
        if hashlib.md5(self.plain + suffix).digest() != raw[:16]:
            raise ValueError("设置表 MD5 内容校验失败")
        self.text = self.plain.decode("utf-8-sig")
        self.data = json.loads(self.text)
        self.is_record_array = isinstance(self.data, list) and all(isinstance(x, dict) and "Id" in x for x in self.data)
        self.rows = self.data if self.is_record_array else []
        if len({x["Id"] for x in self.rows}) != len(self.rows):
            raise ValueError("设置表存在重复 Id")
        self.raw = raw
        self.by_id = {x["Id"]: x for x in self.rows}

    def encode(self, plain=None):
        if plain is None or plain == self.plain:
            return self.raw
        return self.encode_plain(plain)

    def encode_plain(self, plain):
        """始终执行封装，用于验证原始密文可逐字节重建。"""
        key, iv, suffix = codec_constants()
        json.loads(plain)
        padder = PKCS7(128).padder()
        padded = padder.update(plain) + padder.finalize()
        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        encrypted = encryptor.update(padded) + encryptor.finalize()
        return hashlib.md5(plain + suffix).digest() + struct.pack("<I", len(plain)) + encrypted

    def replace_numbers(self, replacements):
        """只替换已定位对象的数值 token，保留其余 JSON 字节和未知字段。"""
        if not self.is_record_array:
            raise ValueError("此设置表不是已支持的记录数组，不能写入")
        decoder = json.JSONDecoder()
        position = self.text.index("[") + 1
        spans = {}
        while position < len(self.text):
            while position < len(self.text) and self.text[position] in " \t\r\n,":
                position += 1
            if position >= len(self.text) or self.text[position] == "]":
                break
            row, end = decoder.raw_decode(self.text, position)
            spans[row["Id"]] = (position, end)
            position = end
        edits = []
        for ident, field, expected, value in replacements:
            if ident not in self.by_id or self.by_id[ident].get(field) != expected:
                raise ValueError("设置表旧值不匹配")
            if type(value) is not int or not 0 <= value <= 1_000_000:
                raise ValueError("设置表数值须为 0–1000000 的整数")
            start, end = spans[ident]
            pattern = r'"' + re.escape(field) + r'"\s*:\s*(-?\d+)(?![\d.eE])'
            matches = list(re.finditer(pattern, self.text[start:end]))
            if len(matches) != 1 or int(matches[0][1]) != expected:
                raise ValueError("无法唯一定位数值 token")
            edits.append((start + matches[0].start(1), start + matches[0].end(1), str(value)))
        if len({x[:2] for x in edits}) != len(edits):
            raise ValueError("重复设置表补丁")
        text = self.text
        for start, end, value in sorted(edits, reverse=True):
            text = text[:start] + value + text[end:]
        # 样本明文不带 BOM；若未来有则保留。
        plain = (b"\xef\xbb\xbf" if self.plain.startswith(b"\xef\xbb\xbf") else b"") + text.encode("utf-8")
        return self.encode(plain)


@lru_cache(maxsize=16)
def original_table(name):
    if not re.fullmatch(r"[A-Za-z]+Settings", name):
        raise ValueError("设置表名称非法")
    with zipfile.ZipFile(verify_original()["backup"]) as z:
        return SettingsTable(z.read(f"assets/data/{name}.json"))


def recruitable_generals():
    """普通军校将领；排除所有商品表引用与非普通 Type，绝不修改付费表。"""
    paid = {row.get(key) for row in original_table("PaySettings").rows for key in ("CommanderId", "CommanderId2")}
    return [row for row in original_table("CommanderSettings").rows
            if row.get("Type") == 1 and row.get("SchoolId", 0) > 0 and row["Id"] not in paid]
