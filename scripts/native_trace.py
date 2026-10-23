"""本地 AArch64 反汇编研究：定位资源字符串引用与函数边界，不修改 SO。"""
import _bootstrap
import argparse
import bisect
from io import BytesIO
import re
import zipfile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from elftools.elf.elffile import ELFFile
from elftools.dwarf.callframe import FDE
from core.apk import verify_original
from core.common import ROOT, write_json


def load():
    with zipfile.ZipFile(verify_original()["backup"]) as z:
        raw = z.read("lib/arm64-v8a/libeasytech.so")
    elf = ELFFile(BytesIO(raw))
    functions = sorted((e["initial_location"], e["initial_location"] + e["address_range"])
                       for e in elf.get_dwarf_info().EH_CFI_entries() if isinstance(e, FDE))
    return raw, elf, functions


def disassemble(address, count=180):
    raw, elf, functions = load()
    section = elf.get_section_by_name(".text")
    base = section["sh_addr"]
    data = section.data()
    starts = [x[0] for x in functions]
    index = bisect.bisect_right(starts, address) - 1
    end = functions[index][1] if index >= 0 and functions[index][0] <= address < functions[index][1] else address + count * 4
    lines = []
    for a, size, mnemonic, operands in Cs(CS_ARCH_ARM64, CS_MODE_ARM).disasm_lite(data[address - base:min(end - base, address - base + count * 4)], address):
        lines.append(f"{a:08x}  {mnemonic:8} {operands}")
    return "\n".join(lines)


def xrefs(tokens=None):
    raw, elf, functions = load()
    tokens = tokens or [".btl", "CitySettings", "CountrySettings", "ConquerSettings", "StrategicMap", "def_map.xml", "world.bin"]
    targets = {}
    for match in re.finditer(rb"[ -~]{5,}", raw):
        value = match.group().decode("ascii")
        if any(token in value for token in tokens):
            for segment in elf.iter_segments():
                if segment["p_type"] == "PT_LOAD" and segment["p_offset"] <= match.start() < segment["p_offset"] + segment["p_filesz"]:
                    targets[match.start() - segment["p_offset"] + segment["p_vaddr"]] = value
                    break
    pages = {addr & ~0xfff for addr in targets}
    starts = [x[0] for x in functions]
    section = elf.get_section_by_name(".text")
    pending, matches = {}, []
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    decoder.skipdata = True
    for address, _, mnemonic, operands in decoder.disasm_lite(section.data(), section["sh_addr"]):
        if mnemonic == "adrp":
            found = re.fullmatch(r"(x\d+), #(0x[0-9a-f]+)", operands)
            if found:
                pending[found[1]] = (int(found[2], 16), address)
        elif mnemonic == "add":
            found = re.fullmatch(r"(x\d+), (x\d+), #(0x[0-9a-f]+|\d+)", operands)
            if found and found[2] in pending:
                page, origin = pending[found[2]]
                pointer = page + int(found[3], 0)
                if pointer in targets and address - origin <= 64:
                    index = bisect.bisect_right(starts, address) - 1
                    function = functions[index] if index >= 0 and address < functions[index][1] else None
                    matches.append({"instruction": hex(address), "adrp": hex(origin), "string_address": hex(pointer),
                                    "string": targets[pointer], "function": [hex(x) for x in function] if function else None})
    result = {"architecture": "AArch64", "method": "ADRP+ADD 静态候选引用；需阅读函数确认，不是完整反编译", "functions": len(functions), "xrefs": matches}
    write_json(ROOT / "workspace/analysis/native-xrefs.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--address", type=lambda x: int(x, 0))
    p.add_argument("--count", type=int, default=180)
    p.add_argument("--match", action="append", help="只读查找指定资源字符串的静态引用")
    args = p.parse_args()
    if args.address is not None:
        print(disassemble(args.address, args.count))
    else:
        result = xrefs(args.match)
        for item in result["xrefs"]:
            print(item)
