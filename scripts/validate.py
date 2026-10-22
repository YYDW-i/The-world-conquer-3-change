import _bootstrap
import argparse
import json
from core.mods import apply_config

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="校验 MOD 并预览真实字节差异")
    p.add_argument("--mod", default="mods/my_first_mod/mod.json")
    args = p.parse_args()
    config, patches, changes = apply_config(args.mod)
    print(json.dumps({"name": config["name"], "validated": True, "changes": changes}, ensure_ascii=False, indent=2))
