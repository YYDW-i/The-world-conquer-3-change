"""维护原版剧本摘要目录，保留原引擎的正常内容校验，不改检查代码。"""
import hashlib
import struct
from core.settings import native_memory


class BattleChecksums:
    def __init__(self, raw):
        if len(raw) < 20:
            raise ValueError('剧本摘要目录头被截断')
        self.count = struct.unpack_from('<I', raw)[0]
        if len(raw) != 20 + self.count * 24:
            raise ValueError('剧本摘要目录长度不匹配')
        self.suffix = native_memory(0x5b0b20, 14)
        if hashlib.md5(raw[20:] + self.suffix).digest() != raw[4:20]:
            raise ValueError('剧本摘要目录自身 MD5 校验失败')
        self.raw, self.entries = raw, {}
        for i in range(self.count):
            offset = 20 + i * 24
            kind, ident = struct.unpack_from('<II', raw, offset)
            if kind not in {1, 2, 3}:
                raise ValueError('摘要目录存在未确认的剧本类型')
            path = 'assets/' + {1: 'challenge', 2: 'stage', 3: 'conquest'}[kind] + str(ident) + '.btl'
            if path in self.entries:
                raise ValueError('剧本摘要目录重复条目')
            self.entries[path] = offset + 8

    def verify_files(self, archive):
        for path, offset in self.entries.items():
            if hashlib.md5(archive.read(path)).digest() != self.raw[offset:offset + 16]:
                raise ValueError('剧本摘要与原版内容不匹配：' + path)

    def update(self, archive, patches):
        self.verify_files(archive)
        result, edits = bytearray(self.raw), []
        for path, raw in patches.items():
            if not path.endswith('.btl'):
                continue
            if path not in self.entries:
                raise ValueError('该 BTL 未列入已确认摘要目录，暂不开放构建：' + path)
            offset = self.entries[path]
            digest = hashlib.md5(raw).digest()
            result[offset:offset + 16] = digest
            edits.append({'kind': 'derived_battle_md5', 'source': path, 'offset': offset,
                          'old_length': 16, 'new_length': 16, 'before': self.raw[offset:offset + 16].hex(), 'after': digest.hex()})
        result[4:20] = hashlib.md5(result[20:] + self.suffix).digest()
        BattleChecksums(bytes(result))
        return bytes(result), edits
