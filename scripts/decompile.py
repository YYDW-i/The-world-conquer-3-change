"""只分析真实 DEX，避免 JADX 读取整份 APK 造成不必要内存消耗。"""
import _bootstrap
import argparse
import os
import zipfile
from core.common import ROOT, run
from core.apk import verify_original
from core.environment import command

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="提取原始 classes.dex 并分析一个类")
    p.add_argument("--class-name", default="com.easytech.wc3.chn.LauncherActivity")
    args = p.parse_args()
    lock = verify_original()
    dex = ROOT / "workspace/analysis/classes.dex"
    with zipfile.ZipFile(lock["backup"]) as z:
        dex.write_bytes(z.read("classes.dex"))
    os.environ["JADX_CONFIG_DIR"] = str(ROOT / "tools/jadx/config")
    os.environ["JADX_CACHE_DIR"] = str(ROOT / "tools/jadx/cache")
    os.environ["JADX_OPTS"] = "-Xms32m -Xmx384m -XX:+UseSerialGC -XX:ReservedCodeCacheSize=64m -Xss512k -XX:ActiveProcessorCount=2"
    print(run(command("jadx") + ["--single-class", args.class_name, "--no-res", "-j", "1", "-d", ROOT / "workspace/jadx-launcher", dex],
              log=ROOT / "output/logs/jadx.log"))
