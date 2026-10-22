from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
# scripts/inspect.py 不得遮蔽 Python 标准库 inspect。
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != ROOT / "scripts"]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools/python"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
