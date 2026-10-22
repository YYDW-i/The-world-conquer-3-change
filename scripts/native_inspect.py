"""导出本机 ELF 结构证据，不尝试授权/支付相关修改。"""
import _bootstrap
from io import BytesIO
import re
import zipfile
from elftools.elf.elffile import ELFFile
from core.common import ROOT, sha256, write_json
from core.apk import verify_original

if __name__ == "__main__":
    lock = verify_original()
    findings = []
    with zipfile.ZipFile(lock["backup"]) as z:
        for name in z.namelist():
            if not name.endswith("/libeasytech.so"):
                continue
            raw = z.read(name)
            elf = ELFFile(BytesIO(raw))
            symbols = elf.get_section_by_name(".dynsym")
            strings = [m.group().decode("ascii") for m in re.finditer(rb"[ -~]{6,}", raw)]
            findings.append({"path": name, "sha256": sha256(raw), "elf_class": elf.elfclass,
                "machine": elf.header["e_machine"], "little_endian": elf.little_endian,
                "has_symtab": elf.get_section_by_name(".symtab") is not None,
                "dynamic_symbol_count": symbols.num_symbols() if symbols else 0,
                "data_resource_string_evidence": [s for s in strings if s in ["config/def_map.xml", "maptextpos.xml", "mapres_hd.xml", "StrategicMap"] or s.startswith("map%d")],
                "note": "包含资源名字符串不等于已经确认读取函数或字段布局。"})
    write_json(ROOT / "workspace/analysis/native-libraries.json", findings)
    print("已导出本机 ELF 结构证据；未修改 SO")
