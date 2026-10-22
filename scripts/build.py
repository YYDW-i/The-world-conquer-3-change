import _bootstrap
import argparse
import json
from core.build import build

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="从原版重新构建、对齐、签名和验证")
    p.add_argument("--mod", default="mods/my_first_mod/mod.json")
    p.add_argument("--unsigned-only", action="store_true")
    args = p.parse_args()
    print(json.dumps(build(args.mod, args.unsigned_only), ensure_ascii=False, indent=2))
