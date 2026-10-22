"""保全原版、ZIP 清单和来自 aapt 的真实 Manifest 信息。"""
from pathlib import Path, PurePosixPath
import collections
import re
import shutil
import struct
import zipfile
from core.common import ROOT, sha256, write_json, read_json, run, inside
from core.environment import command


def locate(explicit=None):
    if explicit:
        path = Path(explicit).resolve()
        if not path.is_file():
            raise ValueError("指定 APK 不存在")
        return path
    lock = ROOT / "workspace/analysis/original.json"
    if lock.exists():
        source = Path(read_json(lock)["source"])
        if source.is_file():
            return source
    candidates = sorted(ROOT.glob("*.apk"))
    if len(candidates) != 1:
        raise ValueError(f"根目录有 {len(candidates)} 个 APK，请用 --apk 明确选择")
    return candidates[0]


def verify_original():
    lock = read_json(ROOT / "workspace/analysis/original.json")
    for field in ("source", "backup"):
        if sha256(lock[field]) != lock["sha256"]:
            raise ValueError(f"原版哈希变化，停止操作：{field}")
    return lock


def check_zip(z):
    names = z.namelist()
    if len(names) != len(set(names)):
        raise ValueError("ZIP 包含重复路径")
    if "AndroidManifest.xml" not in names or "classes.dex" not in names:
        raise ValueError("缺少 Manifest 或 DEX，不能识别为此项目支持的 APK")
    for name in names:
        p = PurePosixPath(name)
        if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name:
            raise ValueError("ZIP 含不安全路径")
    if z.testzip():
        raise ValueError("ZIP CRC 校验失败")


def manifest(path):
    output = run(command("aapt") + ["dump", "badging", path])
    def capture(pattern):
        found = re.search(pattern, output)
        if not found:
            raise ValueError(f"Manifest 缺少必要字段：{pattern}")
        return found.group(1)
    return {"package": capture(r"package: name='([^']+)'"),
            "version_name": capture(r"versionName='([^']+)'"),
            "version_code": int(capture(r"versionCode='(\d+)'")),
            "min_sdk": int(capture(r"sdkVersion:'(\d+)'")),
            "target_sdk": int(capture(r"targetSdkVersion:'(\d+)'")),
            "launcher": capture(r"launchable-activity: name='([^']+)'"), "aapt_badging": output}


def inspect(path=None):
    path = locate(path)
    digest = sha256(path)
    with zipfile.ZipFile(path) as z:
        check_zip(z)
        inventory = [{"path": i.filename, "size": i.file_size, "compressed_size": i.compress_size,
                      "compression": i.compress_type, "crc32": f"{i.CRC:08x}", "sha256": sha256(z.read(i))}
                     for i in z.infolist() if not i.is_dir()]
        versions = collections.Counter(struct.unpack_from("<I", z.read(i["path"]))[0]
                                       for i in inventory if i["path"].endswith(".btl"))
    backup = ROOT / "original" / path.name
    backup.parent.mkdir(exist_ok=True)
    if backup.exists() and sha256(backup) != digest:
        raise ValueError("备份同名但内容不同，拒绝覆盖")
    if not backup.exists():
        shutil.copy2(path, backup)
    if sha256(backup) != digest:
        raise ValueError("备份哈希不匹配")
    lock_path = ROOT / "workspace/analysis/original.json"
    if lock_path.exists() and read_json(lock_path)["sha256"] != digest:
        raise ValueError("本工程已绑定另一份 APK，请创建独立项目")
    lock = {"source": str(path), "backup": str(backup), "sha256": digest, "size": path.stat().st_size}
    write_json(lock_path, lock)
    info = {**lock, **manifest(path), "entry_count": len(inventory), "zip_crc_valid": True,
            "architectures": sorted({i["path"].split("/")[1] for i in inventory if i["path"].startswith("lib/")}),
            "dex": [i["path"] for i in inventory if re.fullmatch(r"classes\d*\.dex", i["path"])],
            "native_libraries": [i["path"] for i in inventory if i["path"].endswith(".so")],
            "extensions": dict(collections.Counter(Path(i["path"]).suffix for i in inventory)),
            "btl_versions_little_endian": dict(versions)}
    write_json(ROOT / "workspace/analysis/inventory.json", inventory)
    write_json(ROOT / "workspace/analysis/apk.json", info)
    return info


def unpack():
    lock = verify_original()
    target = ROOT / "workspace/unpacked"
    with zipfile.ZipFile(lock["backup"]) as z:
        check_zip(z)
        for info in z.infolist():
            if info.is_dir():
                continue
            dest = inside(target, info.filename)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(info))
    return target
