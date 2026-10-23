"""本机版本的 AArch64 离线存档路径修复。仅允许证据明确的固定补丁。"""
import struct
from core.common import sha256

NATIVE_PATH = "lib/arm64-v8a/libeasytech.so"
NATIVE_SHA256 = "b0d71b4bfb55e813c08e1ba56459b2f68bff6e5530a73093fdc14963e5ff7001"


def branch(address, target, link=False):
    delta = target - address
    if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
        raise ValueError("AArch64 跳转超出范围")
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | ((delta // 4) & 0x3ffffff))


def offline_storage(raw):
    """只在原保存路径为空时使用本应用 files 目录；已有登录路径继续沿用。"""
    if sha256(raw) != NATIVE_SHA256:
        raise ValueError("离线存档修复的原生库哈希不匹配")
    start = 0x731690
    path_at = start + 32
    path = b"/data/data/com.easytech.wc3.chn/files/\0"
    code = bytearray(struct.pack("<I", 0xb4000040))  # cbz x0, +8
    code += branch(start + 4, 0x12cd04)
    code += struct.pack("<I", 0xaa1303e0)  # mov x0, x19
    delta = path_at - (start + 12)
    code += struct.pack("<I", 0x10000001 | ((delta & 3) << 29) | (((delta >> 2) & 0x7ffff) << 5))
    code += struct.pack("<I", 0xaa1603e2)  # mov x2, x22
    code += branch(start + 20, 0x58fa48, True)  # 构造空输出字符串
    code += branch(start + 24, 0x12ccf8)
    code += bytes(4) + path
    end = start + len(code)
    # 两个已加载段之间的文件对齐空隙；不得覆盖任何现有 section。
    if raw[start:end] != bytes(len(code)) or end >= 0x732220:
        raise ValueError("ELF 对齐空间不是预期的零填充")
    result = bytearray(raw)
    edits = []
    def put(offset, value, reason):
        old = bytes(result[offset:offset + len(value)])
        result[offset:offset + len(value)] = value
        edits.append({"offset": offset, "old_length": len(value), "new_length": len(value),
                      "before_hex": old.hex(), "after_hex": value.hex(), "kind": reason})
    phoff = struct.unpack_from("<Q", raw, 32)[0]
    if struct.unpack_from("<II", raw, phoff) != (1, 5):
        raise ValueError("ELF 首个可执行段布局变化")
    if struct.unpack_from("<QQ", raw, phoff + 32) != (0x73168c, 0x73168c):
        raise ValueError("ELF 首段原长度变化")
    put(phoff + 32, struct.pack("<QQ", end, end), "扩大首段到已验证的对齐空间")
    put(start, bytes(code), "空路径使用应用私有 files 目录")
    put(0x12cd00, branch(0x12cd00, start), "保存文件路径为空时进入本地回退")
    return bytes(result), edits


def apply_native(raw, operations):
    types = [op.get("type") for op in operations]
    if len(set(types)) != len(types) or not set(types) <= {"offline_storage", "hq_resources"}:
        raise ValueError("原生补丁重复或不在已验证范围")
    if sha256(raw) != NATIVE_SHA256:
        raise ValueError("原生库哈希不匹配")
    result, edits = offline_storage(raw) if "offline_storage" in types else (raw, [])
    if "hq_resources" in types:
        output = bytearray(result)
        # 仅 HQ 四个余额设置器：保留它们已经装入 w2 的原生上限，替代 min(请求值, 上限)。
        for address, label in [(0x139db4, "工业"), (0x139e04, "能源"), (0x139e54, "勋章货币"), (0x139ea4, "科技")]:
            before = raw[address:address + 4]
            if before != struct.pack("<I", 0x1a82d022):
                raise ValueError("HQ 余额设置器指令不匹配")
            after = struct.pack("<I", 0xd503201f)
            output[address:address + 4] = after
            edits.append({"offset": address, "old_length": 4, "new_length": 4,
                          "before_hex": before.hex(), "after_hex": after.hex(), "kind": label + "余额保持原生上限"})
        # 增减接口内联了相同的上限判断，循环存储槽的两个分支都必须处理。
        # 保留 w19 已装入的上限，后续 XOR、事件通知、返回值和持久化走原生流程。
        for first, second, label in [(0x139f60,0x139fc8,'工业'),(0x13a078,0x13a0e0,'能源'),
                                     (0x13a190,0x13a1f8,'勋章货币'),(0x13a2a8,0x13a310,'科技')]:
            for address in (first,second):
                before=raw[address:address+4]
                after=struct.pack('<I',0xd503201f)
                output[address:address+4]=after
                edits.append({'offset':address,'old_length':4,'new_length':4,'before_hex':before.hex(),
                              'after_hex':after.hex(),'kind':label+'增减后保持上限'})
        result = bytes(output)
    return result, edits
