import _bootstrap
import argparse
from core.adb import screenshot

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--serial", required=True)
    p.add_argument("--output", default="output/screenshots/manual.png")
    args = p.parse_args()
    print(screenshot(args.serial, args.output))
