from pathlib import Path
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha256(value):
    if isinstance(value, (str, Path)):
        with Path(value).open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    return hashlib.sha256(value).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def run(args, timeout=120, log=None):
    args = [str(x) for x in args]
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    raw = result.stdout
    try:
        output = raw.decode("utf-8")
    except UnicodeDecodeError:
        output = raw.decode("gb18030", errors="replace")
    if log:
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        with Path(log).open("a", encoding="utf-8") as stream:
            stream.write(subprocess.list2cmdline(args) + "\n" + output + "\n")
    if result.returncode:
        raise RuntimeError(f"命令失败（{result.returncode}）：{Path(args[0]).name}\n{output}")
    return output


def inside(base, relative):
    base = Path(base).resolve()
    dest = (base / relative).resolve()
    if not dest.is_relative_to(base):
        raise ValueError(f"路径越界：{relative}")
    return dest
