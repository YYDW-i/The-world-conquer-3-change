"""有限范围发现工具；不改 PATH，不扫描用户私人文件。"""
from pathlib import Path
import os
import shutil
import sys
from core.common import ROOT, run, write_json, read_json


def discover():
    names = {"python": "python.exe", "java": "java.exe", "javac": "javac.exe", "keytool": "keytool.exe",
             "git": "git.exe", "adb": "adb.exe", "aapt": "aapt.exe", "zipalign": "zipalign.exe",
             "apksigner": "apksigner.jar", "apktool": "apktool.jar", "jadx": "jadx.bat", "ldconsole": "ldconsole.exe"}
    paths = {}
    local = read_json(ROOT / ".wc3-local.json") if (ROOT / ".wc3-local.json").exists() else {}
    for name, filename in names.items():
        override = local.get("tools", {}).get(name)
        candidates = [Path(override)] if override else []
        candidates.extend(sorted((ROOT / "tools").glob("**/" + filename)))
        found = shutil.which(filename)
        if found:
            candidates.append(Path(found))
        if name in {"adb", "ldconsole"}:
            for base in [Path("D:/leidian"), Path("C:/leidian"), Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "LDPlayer"]:
                if base.exists():
                    candidates.extend(base.glob("*/" + filename))
        if name in {"keytool", "javac"} and shutil.which("java"):
            candidates.append(Path(shutil.which("java")).parent / filename)
        if name == "python":
            candidates.insert(0, Path(sys.executable))
        paths[name] = str(next((x.resolve() for x in candidates if x.is_file()), ""))
    return paths


def command(name, paths=None):
    paths = paths or discover()
    if not paths.get(name):
        raise RuntimeError(f"缺少 {name}；请执行 python scripts/download_tools.py 或配置 .wc3-local.json")
    if name in {"apksigner", "apktool"}:
        if not paths.get("java"):
            raise RuntimeError("缺少 Java JDK")
        return [paths["java"], "--enable-native-access=ALL-UNNAMED", "-jar", paths[name]]
    return [paths[name]]


def report():
    paths = discover()
    flags = {"python": ["--version"], "java": ["-version"], "javac": ["-version"], "keytool": ["-help"],
             "git": ["--version"], "adb": ["version"], "aapt": ["version"], "zipalign": ["-h"],
             "apksigner": ["version"], "apktool": ["--version"], "jadx": ["--version"], "ldconsole": ["list2"]}
    result = []
    for name, path in paths.items():
        item = {"name": name, "path": path or None, "available": False, "version": None}
        if path:
            try:
                output = run(command(name, paths) + flags[name], timeout=30)
                item.update(available=True, version=output.strip().splitlines()[:3])
            except Exception as error:
                # zipalign -h 返回非零，但仍可证明它能正常执行。
                if name == "zipalign" and "Zip alignment" in str(error):
                    item.update(available=True, version="Android SDK Build Tools（见 source.properties）")
                else:
                    item["error"] = str(error)
        if not item["available"]:
            item["suggestion"] = "运行 python scripts/download_tools.py；JDK/Python/Git 使用官方安装程序或 .wc3-local.json 指定路径"
        result.append(item)
    write_json(ROOT / "workspace/analysis/environment.json", result)
    return result
