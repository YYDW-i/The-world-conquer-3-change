import _bootstrap
import argparse
import json
from core import adb

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="明确选择模拟器；禁止自动卸载/清数据")
    p.add_argument("--list", action="store_true")
    p.add_argument("--serial")
    p.add_argument("--apk", default="output/signed/my_first_mod.apk")
    p.add_argument("--allow-update", action="store_true")
    p.add_argument("--launch", action="store_true")
    p.add_argument("--inspect", action="store_true")
    args = p.parse_args()
    if args.list:
        result = adb.devices()
    elif args.inspect:
        result = adb.device_info(args.serial, "com.easytech.wc3.chn")
    else:
        result = adb.install(args.apk, args.serial, args.allow_update)
        if args.launch:
            result["launch"] = adb.launch_and_collect(args.apk, args.serial)
    print(json.dumps(result, ensure_ascii=False, indent=2))
