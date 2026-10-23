import _bootstrap
import argparse
import json
from core.local_account import initialize

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='备份并初始化同签名测试实例的离线 HQ；需已授权的临时 root')
    parser.add_argument('--serial', required=True)
    parser.add_argument('--apk', required=True)
    args = parser.parse_args()
    print(json.dumps(initialize(args.serial, args.apk), ensure_ascii=False, indent=2))
