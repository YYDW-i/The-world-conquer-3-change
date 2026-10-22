import _bootstrap
import datetime
import io
import sys
import unittest
from core.common import ROOT, write_json

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    output = io.StringIO()
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    text = output.getvalue()
    print(text)
    log = ROOT / "output/logs/tests.txt"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(text, encoding="utf-8")
    write_json(ROOT / "output/logs/tests.json", {"time_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "successful": result.wasSuccessful(),
        "scope": "单元测试 + 本机真实 APK 集成测试；不包含设备运行时断言"})
    sys.exit(not result.wasSuccessful())
