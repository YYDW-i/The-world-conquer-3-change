import _bootstrap
import json
from core.environment import report

if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, indent=2))
