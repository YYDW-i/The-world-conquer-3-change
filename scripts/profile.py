"""只操作用户指定的本地 HQ 副本；原文件先备份，默认只读。"""
import _bootstrap
import argparse
import json
from pathlib import Path
from core.profile import HeadquarterSave

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="检查/导出离线 HQ 满级、资源与 999 奖章存档")
    parser.add_argument("path")
    parser.add_argument("--boost-output", help="导出到另一个新文件，绝不覆盖输入")
    args = parser.parse_args()
    source = Path(args.path).resolve()
    save = HeadquarterSave(source.read_bytes())
    if args.boost_output:
        target = Path(args.boost_output).resolve()
        if target == source or target.exists():
            raise ValueError("输出必须是尚未存在的新文件")
        target.write_bytes(save.boost())
        save = HeadquarterSave(target.read_bytes())
    print(json.dumps(save.describe(), ensure_ascii=False, indent=2))
