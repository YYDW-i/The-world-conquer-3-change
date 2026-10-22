from pathlib import Path, PurePosixPath
from io import BytesIO
import copy
import zipfile
from core.common import ROOT, sha256, read_json, write_json, inside
from core.apk import verify_original
from core.formats import LanguageTable, LANGUAGE_PATHS


def new_mod(destination, name="我的第一个 MOD"):
    destination = Path(destination).resolve()
    if destination.exists():
        raise ValueError("目标配置已存在，拒绝覆盖")
    lock = verify_original()
    from core.apk import manifest
    info = manifest(lock["backup"])
    config = {"schema_version": 1, "name": name, "version": "0.1.0",
              "compatibility": {"apk_sha256": lock["sha256"], "package": info["package"],
                                "version_name": info["version_name"], "version_code": info["version_code"]},
              "operations": []}
    write_json(destination, config)
    return config


def demo(destination):
    lock = verify_original()
    operations = []
    with zipfile.ZipFile(lock["backup"]) as z:
        for lang, value in [("cn", "MOD 征服世界"), ("en", "MOD Conquer World")]:
            path = f"assets/stringtable_{lang}.ini"
            raw = z.read(path)
            table = LanguageTable(raw)
            operations.append({"type": "text_set", "path": path, "expected_sha256": sha256(raw),
                                         "key": "text5_main_conquest", "expected": table.fields["text5_main_conquest"].value,
                                         "value": value})
    config = new_mod(destination)
    config["operations"] = operations
    write_json(destination, config)
    return config


def png_info(raw):
    from PIL import Image
    with Image.open(BytesIO(raw)) as image:
        if image.format != "PNG":
            raise ValueError("图片必须是真实 PNG")
        image.load()
        return image.size, image.mode


def apply_config(config_path):
    """总从备份读取。先校验所有修改，再返回独立补丁字节和范围。"""
    config_path = Path(config_path).resolve()
    config = read_json(config_path)
    lock = verify_original()
    if config.get("schema_version") != 1 or not isinstance(config.get("operations"), list):
        raise ValueError("MOD 配置版本或 operations 格式不支持")
    if not isinstance(config.get("name"), str) or not config["name"].strip():
        raise ValueError("MOD 名称不能为空")
    compatibility = config.get("compatibility", {})
    if compatibility.get("apk_sha256") != lock["sha256"]:
        raise ValueError("MOD 与原版 APK SHA-256 不兼容")
    from core.apk import manifest
    info = manifest(lock["backup"])
    for field in ["package", "version_name", "version_code"]:
        if compatibility.get(field) != info[field]:
            raise ValueError(f"MOD 与原版版本不兼容：{field}")
    groups = {}
    for op in config["operations"]:
        if not isinstance(op, dict) or not isinstance(op.get("path"), str):
            raise ValueError("补丁对象格式错误")
        name = op["path"]
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name or not name.startswith("assets/"):
            raise ValueError("补丁只能修改 assets 内的安全路径")
        groups.setdefault(name, []).append(op)
    patches, details = {}, []
    with zipfile.ZipFile(lock["backup"]) as z:
        for name, operations in groups.items():
            if name not in z.namelist():
                raise ValueError(f"原版资源不存在：{name}")
            original = z.read(name)
            for op in operations:
                if op.get("expected_sha256") != sha256(original):
                    raise ValueError(f"资源 SHA-256 不匹配：{name}")
            edits = []
            if all(op.get("type") == "text_set" for op in operations):
                if name not in LANGUAGE_PATHS:
                    raise ValueError("语言文件不在已验证范围")
                keys = [op.get("key") for op in operations]
                if len(keys) != len(set(keys)):
                    raise ValueError("检测到重复/冲突文本补丁")
                table = LanguageTable(original)
                for op in operations:
                    _, edit = table.patch(op["key"], op.get("expected"), op.get("value"))
                    edits.append(edit)
                output = original
                # 倒序应用，所有偏移均对应原始文件。
                for edit in sorted(edits, key=lambda e: e["offset"], reverse=True):
                    start = edit["offset"]
                    output = output[:start] + edit["after"].encode("utf-8") + output[start + edit["old_length"]:]
                LanguageTable(output)
            elif len(operations) == 1 and operations[0].get("type") == "png_replace":
                if not name.lower().endswith(".png") or any(x in name.lower() for x in ["payment", "purchase", "pay", "shop"]):
                    raise ValueError("仅支持非付费 assets PNG 替换")
                source = operations[0].get("source")
                if not isinstance(source, str):
                    raise ValueError("PNG 替换缺少 source")
                output = inside(config_path.parent, source).read_bytes()
                if png_info(original) != png_info(output):
                    raise ValueError("PNG 尺寸或颜色模式与原资源不同")
                if original == output:
                    raise ValueError("替换图片与原图相同")
                edits = [{"offset": 0, "old_length": len(original), "new_length": len(output), "kind": "PNG 全文件替换"}]
            else:
                raise ValueError("不支持的补丁类型或同文件补丁冲突")
            patches[name] = output
            details.append({"path": name, "before_sha256": sha256(original), "after_sha256": sha256(output),
                            "before_size": len(original), "after_size": len(output), "edits": edits})
    return config, patches, details


class History:
    """配置级撤销/重做，不触碰原版文件。"""
    def __init__(self, config):
        self.current = copy.deepcopy(config)
        self.undo_stack, self.redo_stack = [], []

    def set(self, config):
        if config != self.current:
            self.undo_stack.append(copy.deepcopy(self.current))
            self.current = copy.deepcopy(config)
            self.redo_stack.clear()

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(copy.deepcopy(self.current))
            self.current = self.undo_stack.pop()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(copy.deepcopy(self.current))
            self.current = self.redo_stack.pop()
