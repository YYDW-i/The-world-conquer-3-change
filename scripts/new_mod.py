import _bootstrap
import argparse
from core.mods import new_mod, demo

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="创建 MOD 配置，不复制版权资源")
    p.add_argument("path")
    p.add_argument("--name", default="我的 MOD")
    p.add_argument("--demo", action="store_true")
    args = p.parse_args()
    (demo(args.path) if args.demo else new_mod(args.path, args.name))
    print("已创建", args.path)
