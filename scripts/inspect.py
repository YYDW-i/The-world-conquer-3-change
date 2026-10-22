import _bootstrap
import argparse
import json
from core.apk import inspect
from core.research import analyze

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="备份并分析实际 APK")
    p.add_argument("--apk")
    args = p.parse_args()
    info = inspect(args.apk)
    findings = analyze()
    print(json.dumps({k: v for k, v in info.items() if k != "aapt_badging"}, ensure_ascii=False, indent=2))
    print("征服剧本", [(x["id_from_filename"], x["label"]) for x in findings["scenarios"]])
    print("真实清单已写入 workspace/analysis/")
