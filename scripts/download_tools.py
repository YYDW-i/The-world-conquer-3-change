"""仅下载官方工具到项目目录，记录来源及校验和，不修改系统 PATH。"""
from pathlib import Path
import hashlib
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
DOWNLOADS = TOOLS / "downloads"
DOWNLOADS.mkdir(parents=True, exist_ok=True)
RECORD = DOWNLOADS / "provenance.json"
records = json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.exists() else []


def fetch(url, dest, checksum=None, algorithm="sha256"):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "WC3-Mod-Studio/0.1"})
        with urllib.request.urlopen(req, timeout=90) as response:
            dest.with_suffix(dest.suffix + ".part").write_bytes(response.read())
        dest.with_suffix(dest.suffix + ".part").replace(dest)
    digest = hashlib.new(algorithm, dest.read_bytes()).hexdigest()
    if checksum and digest.lower() != checksum.lower():
        raise ValueError(f"校验和不匹配：{dest.name}")
    entry = {"url": url, "file": str(dest.relative_to(ROOT)), "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
             "upstream_algorithm": algorithm if checksum else None, "upstream_checksum": checksum,
             "upstream_verified": bool(checksum)}
    if entry not in records:
        records.append(entry)
    RECORD.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(dest.name, dest.stat().st_size, "校验", bool(checksum), flush=True)
    return dest


def unpack(archive, target):
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            resolved = (target / info.filename).resolve()
            if not resolved.is_relative_to(target.resolve()):
                raise ValueError("压缩包路径越界")
        z.extractall(target)


def android():
    catalog = fetch("https://dl.google.com/android/repository/repository2-1.xml", DOWNLOADS / "repository2-1.xml")
    tree = ET.fromstring(catalog.read_bytes())
    for package, target in [("build-tools;35.0.0", TOOLS / "android-build"), ("platform-tools", TOOLS / "android-platform")]:
        node = next(x for x in tree.iter("remotePackage") if x.attrib["path"] == package)
        archive = next(x for x in node.findall("./archives/archive") if x.findtext("host-os") == "windows")
        complete = archive.find("complete")
        url = "https://dl.google.com/android/repository/" + complete.findtext("url")
        checksum = complete.find("checksum")
        p = fetch(url, DOWNLOADS / url.rsplit("/", 1)[-1], checksum.text, checksum.get("type", "sha1"))
        unpack(p, target)


def github_release(repo, select, target):
    meta = fetch(f"https://api.github.com/repos/{repo}/releases/latest", DOWNLOADS / (repo.rsplit("/", 1)[-1] + "-release.json"))
    release = json.loads(meta.read_text(encoding="utf-8"))
    asset = next(x for x in release["assets"] if select(x["name"]))
    digest = asset.get("digest") or ""
    checksum = digest.split(":", 1)[1] if digest.startswith("sha256:") else None
    p = fetch(asset["browser_download_url"], DOWNLOADS / asset["name"], checksum)
    if p.suffix == ".zip":
        unpack(p, target)
    else:
        target.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy2(p, target / "apktool.jar")


def upstream():
    target = ROOT / "research/upstream/easytech-btl-editor"
    tree_file = fetch("https://api.github.com/repos/Pyogenics/easytech-btl-editor/git/trees/master?recursive=1", DOWNLOADS / "btl-tree.json")
    tree = json.loads(tree_file.read_text(encoding="utf-8"))
    (target / "revision.txt").parent.mkdir(parents=True, exist_ok=True)
    (target / "revision.txt").write_text(tree["sha"], encoding="utf-8")
    for entry in tree["tree"]:
        if entry["type"] == "blob" and (entry["path"].endswith((".js", ".md", ".json")) or entry["path"] == "LICENSE"):
            fetch(f"https://raw.githubusercontent.com/Pyogenics/easytech-btl-editor/{tree['sha']}/{entry['path']}", target / entry["path"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    failures = []
    jobs = [("Android SDK", android),
            ("Apktool", lambda: github_release("iBotPeaches/Apktool", lambda n: n.startswith("apktool_") and n.endswith(".jar"), TOOLS / "apktool")),
            ("JADX", lambda: github_release("skylot/jadx", lambda n: n.startswith("jadx-") and n.endswith(".zip") and "gui" not in n and "with-jre" not in n, TOOLS / "jadx")),
            ("BTL 公开研究", upstream)]
    for name, job in jobs:
        try:
            job()
        except Exception as error:
            failures.append({"tool": name, "error": str(error)})
            print(name, type(error).__name__, str(error), flush=True)
    (DOWNLOADS / "failures.json").write_text(json.dumps(failures, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(bool(failures))
