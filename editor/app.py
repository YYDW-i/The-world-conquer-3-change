from pathlib import Path
import copy
import json
import shutil
import sys
import zipfile
from PySide6.QtCore import Qt, QObject, Signal, Slot, QThread, QTimer
from PySide6.QtGui import QColor, QPixmap, QBrush, QPen
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QLabel, QPushButton, QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog, QMessageBox, QSplitter, QGraphicsView, QGraphicsScene, QCheckBox)
from core.common import ROOT, read_json, write_json, sha256
from core.apk import verify_original
from core.formats import LanguageTable, SAFE_TEXT_KEYS, LANGUAGE_PATHS, WorldGrid
from core.mods import History, new_mod, apply_config, png_info
from core.build import build
from core import adb


class Worker(QObject):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, task):
        super().__init__()
        self.task = task

    def run(self):
        try:
            self.done.emit(self.task())
        except Exception as error:
            self.failed.emit(str(error))


class RecordView(QGraphicsView):
    selected = Signal(int)

    def __init__(self):
        super().__init__()
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

    def wheelEvent(self, event):
        scale = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        if 0.1 < self.transform().m11() * scale < 12:
            self.scale(scale, scale)

    def mousePressEvent(self, event):
        item = self.itemAt(event.pos())
        if item is not None and item.data(0) is not None:
            self.selected.emit(int(item.data(0)))
        super().mousePressEvent(event)


class Studio(QMainWindow):
    def __init__(self, mod_path=None):
        super().__init__()
        self.setWindowTitle("WC3 MOD 工作台 · 本地个人项目")
        self.resize(1220, 820)
        self.jobs = []
        self.mod_path = Path(mod_path).resolve() if mod_path else ROOT / "mods/my_first_mod/mod.json"
        self.history = History(read_json(self.mod_path))
        self.lock = verify_original()
        self.info = read_json(ROOT / "workspace/analysis/apk.json")
        self.inventory = read_json(ROOT / "workspace/analysis/inventory.json")
        self.findings = read_json(ROOT / "workspace/analysis/game-data.json")
        self.tables = {}
        with zipfile.ZipFile(self.lock["backup"]) as z:
            for path in sorted(LANGUAGE_PATHS):
                if path in z.namelist():
                    self.tables[path] = LanguageTable(z.read(path))
            self.world = WorldGrid(z.read("assets/world.bin"))
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self.create_overview()
        self.create_text_editor()
        self.create_resources()
        self.create_records()
        self.create_research()
        self.create_build_page()
        from editor.scenario_panel import ScenarioPanel
        self.scenario_panel = ScenarioPanel(self)
        self.tabs.addTab(self.scenario_panel, "城市、地图与资源")
        from editor.profile_panel import ProfilePanel
        self.profile_panel = ProfilePanel(self)
        self.tabs.addTab(self.profile_panel, "账号资源与存档")
        self.statusBar().showMessage("所有构建从经过 SHA-256 校验的原版备份开始")
        self.refresh()

    def button(self, layout, text, task):
        button = QPushButton(text)
        button.clicked.connect(lambda: self.guard(task))
        layout.addWidget(button)
        return button

    def guard(self, task):
        try:
            task()
        except Exception as error:
            QMessageBox.critical(self, "操作失败", str(error))

    def page(self, title):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        self.tabs.addTab(widget, title)
        return layout

    def create_overview(self):
        layout = self.page("项目与能力")
        title = QLabel("世界征服者 3 · MOD 工作台")
        title.setStyleSheet("font-size:25px;font-weight:600;padding:12px 0")
        layout.addWidget(title)
        layout.addWidget(QLabel(f"原版：{Path(self.lock['backup']).name}  |  {self.info['package']}  |  {self.info['version_name']}\nSHA-256：{self.lock['sha256']}"))
        self.project_label = QLabel()
        self.project_label.setWordWrap(True)
        layout.addWidget(self.project_label)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.name = QLineEdit()
        row.addWidget(QLabel("MOD 名称"))
        row.addWidget(self.name)
        self.button(row, "应用名称", self.rename)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.button(controls, "新建", self.create_mod)
        self.button(controls, "打开配置", self.open_mod)
        self.button(controls, "复制 / 导出项目", self.copy_mod)
        self.button(controls, "保存", self.save)
        self.button(controls, "撤销", self.undo)
        self.button(controls, "重做", self.redo)
        states = [
            ("项目管理", "基础功能可用", "新建、打开、复制、改名、保存、配置撤销/重做；Git 历史在仓库管理"),
            ("界面文本", "基础功能可用", "5 种语言的 5 个白名单键；简中征服标签已运行验证，其他键为静态验证"),
            ("PNG 资源", "基础功能可用", "预览、导出及同尺寸同模式非付费 PNG 替换；PVR/PKM 暂不编辑"),
            ("地图与城市", "基础功能可用", "城市地图页可选 9 个征服剧本，真实国家分区、城市点位；添加城市及修改已确认属性"),
            ("战场资源", "基础功能可用", "默认原版有限资源与单位费用；仍可手动编辑新局初始值"),
            ("账号与存档", "基础功能可用", "AArch64 离线存档路径修复、账号资源保持上限；离线 HQ99 与55种奖章各999，先备份再初始化"),
            ("普通将领", "基础功能可用", "普通军校招募勋章价格可调至 0；付费将领、军校与解锁条件不修改"),
            ("全局城市模板", "基础功能可用", "城市等级的产出与恢复参数可调，影响所有国家；军队部署和胜利条件仍只读"),
            ("APK 构建", "基础功能可用", "从原版重新生成、差异审计、zipalign、v1/v2/v3 签名及校验"),
            ("模拟器测试", "基础功能可用", "选择设备、状态检测、同证书安装、启动、日志和截图；游戏变化需检查证据"),
        ]
        table = QTableWidget(len(states), 3)
        table.setHorizontalHeaderLabels(["模块", "状态", "本版本范围"])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for r, values in enumerate(states):
            for c, value in enumerate(values):
                table.setItem(r, c, QTableWidgetItem(value))
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.resizeColumnsToContents()
        table.setWordWrap(True)
        table.resizeRowsToContents()
        layout.addWidget(table)

    def create_text_editor(self):
        layout = self.page("界面文本编辑")
        layout.addWidget(QLabel("仅开放经布局 XML 核对的非付费界面键。新增字形、格式控制符和重复定义键不能写入。"))
        row = QHBoxLayout()
        layout.addLayout(row)
        self.language = QComboBox()
        self.language.addItems(sorted(self.tables))
        self.key = QComboBox()
        self.key.addItems(sorted(SAFE_TEXT_KEYS))
        row.addWidget(self.language)
        row.addWidget(self.key)
        self.language.currentTextChanged.connect(self.refresh_text)
        self.key.currentTextChanged.connect(self.refresh_text)
        self.original = QLineEdit()
        self.original.setReadOnly(True)
        self.value = QLineEdit()
        layout.addWidget(QLabel("原始值（只读）"))
        layout.addWidget(self.original)
        layout.addWidget(QLabel("新值"))
        layout.addWidget(self.value)
        row2 = QHBoxLayout()
        layout.addLayout(row2)
        self.button(row2, "加入变更", self.edit_text)
        self.button(row2, "恢复此键原值", self.restore_text)
        self.changes = QPlainTextEdit()
        self.changes.setReadOnly(True)
        layout.addWidget(self.changes)

    def refresh_text(self):
        if not hasattr(self, "value"):
            return
        table = self.tables[self.language.currentText()]
        field = table.fields.get(self.key.currentText())
        self.original.setText(field.value if field else "不存在")
        value = field.value if field else ""
        for op in self.history.current["operations"]:
            if op.get("type") == "text_set" and op["path"] == self.language.currentText() and op["key"] == self.key.currentText():
                value = op["value"]
        self.value.setText(value)

    def edit_text(self):
        path, key, value = self.language.currentText(), self.key.currentText(), self.value.text()
        table = self.tables[path]
        expected = table.fields[key].value
        table.patch(key, expected, value)
        config = copy.deepcopy(self.history.current)
        config["operations"] = [op for op in config["operations"] if not (op.get("type") == "text_set" and op["path"] == path and op["key"] == key)]
        config["operations"].append({"type": "text_set", "path": path, "key": key, "expected": expected,
                                     "value": value, "expected_sha256": sha256(table.raw)})
        self.history.set(config)
        self.refresh()

    def restore_text(self):
        path, key = self.language.currentText(), self.key.currentText()
        config = copy.deepcopy(self.history.current)
        config["operations"] = [op for op in config["operations"] if not (op.get("type") == "text_set" and op["path"] == path and op["key"] == key)]
        self.history.set(config)
        self.refresh()

    def create_resources(self):
        layout = self.page("资源浏览与 PNG")
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索原始 APK 文件路径，例如 .btl、stringtable、image/main")
        self.search.textChanged.connect(self.filter_resources)
        layout.addWidget(self.search)
        split = QSplitter()
        layout.addWidget(split)
        self.files = QTableWidget(0, 2)
        self.files.setHorizontalHeaderLabels(["真实资源路径", "大小（字节）"])
        self.files.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.files.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.files.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.files.itemSelectionChanged.connect(lambda: self.guard(self.preview_resource))
        split.addWidget(self.files)
        pane = QWidget()
        v = QVBoxLayout(pane)
        self.preview_image = QLabel("选择一个资源")
        self.preview_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_image.setMinimumSize(200, 160)
        self.preview_text = QPlainTextEdit()
        self.preview_text.setReadOnly(True)
        v.addWidget(self.preview_image)
        v.addWidget(self.preview_text)
        row = QHBoxLayout()
        v.addLayout(row)
        self.button(row, "导出原资源", self.export_resource)
        self.button(row, "加入 PNG 替换", self.replace_png)
        self.button(row, "撤销此资源补丁", self.restore_resource)
        split.addWidget(pane)
        split.setSizes([640, 450])
        self.filter_resources()

    def filter_resources(self):
        if not hasattr(self, "files"):
            return
        rows = [x for x in self.inventory if self.search.text().lower() in x["path"].lower()]
        self.files.setRowCount(len(rows))
        for r, item in enumerate(rows):
            self.files.setItem(r, 0, QTableWidgetItem(item["path"]))
            self.files.setItem(r, 1, QTableWidgetItem(str(item["size"])))

    def selected_resource(self):
        row = self.files.currentRow()
        if row < 0:
            raise ValueError("请先选择一个资源")
        return self.files.item(row, 0).text()

    def raw_resource(self, path):
        with zipfile.ZipFile(self.lock["backup"]) as z:
            return z.read(path)

    def preview_resource(self):
        if self.files.currentRow() < 0:
            return
        path = self.selected_resource()
        raw = self.raw_resource(path)
        self.preview_image.clear()
        pixmap = QPixmap()
        if path.endswith(".png") and pixmap.loadFromData(raw):
            self.preview_image.setPixmap(pixmap.scaled(440, 240, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self.preview_text.setPlainText(f"{path}\n{pixmap.width()} × {pixmap.height()}\nSHA-256：{sha256(raw)}")
        else:
            try:
                text = raw.decode("utf-8-sig") if path.endswith((".ini", ".xml", ".json", ".txt")) else None
            except UnicodeDecodeError:
                text = None
            if text is None:
                text = "只读二进制（字段含义未确认）\n" + "\n".join(f"{i:08x}  {raw[i:i+16].hex(' ')}" for i in range(0, min(len(raw), 4096), 16))
            self.preview_text.setPlainText(text[:80000])

    def export_resource(self):
        path = self.selected_resource()
        dest, _ = QFileDialog.getSaveFileName(self, "导出原始资源", str(ROOT / "workspace/extracted_assets" / Path(path).name))
        if dest:
            resolved = Path(dest).resolve()
            if resolved == Path(self.lock["source"]) or resolved.is_relative_to(ROOT / "original"):
                raise ValueError("禁止写入原版 APK 或 original 目录")
            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_bytes(self.raw_resource(path))

    def replace_png(self):
        path = self.selected_resource()
        if not path.startswith("assets/") or not path.endswith(".png") or any(x in path.lower() for x in ["pay", "purchase", "shop"]):
            raise ValueError("只支持非付费 assets PNG 替换")
        file, _ = QFileDialog.getOpenFileName(self, "选择同尺寸同模式 PNG", str(ROOT), "PNG (*.png)")
        if not file:
            return
        original, replacement = self.raw_resource(path), Path(file).read_bytes()
        if png_info(original) != png_info(replacement) or original == replacement:
            raise ValueError("PNG 尺寸/颜色模式不一致，或内容与原版相同")
        filename = sha256(replacement)[:16] + ".png"
        dest = self.mod_path.parent / "assets" / filename
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(replacement)
        config = copy.deepcopy(self.history.current)
        config["operations"] = [x for x in config["operations"] if x["path"] != path]
        config["operations"].append({"type": "png_replace", "path": path, "expected_sha256": sha256(original), "source": "assets/" + filename})
        self.history.set(config)
        self.refresh()

    def restore_resource(self):
        path = self.selected_resource()
        config = copy.deepcopy(self.history.current)
        config["operations"] = [op for op in config["operations"] if op["path"] != path]
        self.history.set(config)
        self.refresh()

    def create_records(self):
        layout = self.page("地图记录 · 研究中")
        notice = QLabel("实际 world.bin：134 × 48 = 6432 条记录，每条 12 字节。这里保留原始记录矩阵，颜色仅按 word0 取余。\n真实国家分区、城市坐标及添加操作在‘城市、地图与资源’页。滚轮缩放，拖动平移，点击查看字节。")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        self.record_view = RecordView()
        scene = QGraphicsScene(self.record_view)
        self.record_view.setScene(scene)
        palette = ["#334155", "#475569", "#64748b", "#94a3b8", "#0e7490", "#155e75", "#475b77", "#647282"]
        for i in range(self.world.width * self.world.height):
            r = self.world.record(i)
            item = scene.addRect(r["record_column"] * 10, r["record_row"] * 10, 9, 9, QPen(Qt.PenStyle.NoPen), QBrush(QColor(palette[r["words"][0] % 8])))
            item.setData(0, i)
        layout.addWidget(self.record_view)
        self.record_detail = QLineEdit("点击记录查看其索引、偏移和原始值")
        self.record_detail.setReadOnly(True)
        layout.addWidget(self.record_detail)
        self.record_view.selected.connect(lambda i: self.record_detail.setText(json.dumps(self.world.record(i), ensure_ascii=False)))

    def create_research(self):
        layout = self.page("剧本与数据证据")
        layout.addWidget(QLabel("只读研究视图：不提供未确认的国家/城市/军队/将领数值写入。"))
        years = QComboBox()
        for item in self.findings["scenarios"]:
            years.addItem(f"{item['id_from_filename']} · {item['label'] or '无匹配年份标签'}", item)
        layout.addWidget(years)
        details = QPlainTextEdit()
        details.setReadOnly(True)
        def show():
            details.setPlainText(json.dumps({"scenario": years.currentData(),
                "china_and_east_asia_text_evidence": self.findings["china_and_east_asia_text_evidence"],
                "map_definitions": self.findings["map_definitions"],
                "map_resource_references": self.findings["map_resource_references"],
                "limitations": "城市坐标与归属已确认；未知字段和军队部署只读，全部年份及全球区域仍未逐一运行检查。"}, ensure_ascii=False, indent=2))
        years.currentIndexChanged.connect(show)
        show()
        layout.addWidget(details)

    def create_build_page(self):
        layout = self.page("构建与模拟器")
        row = QHBoxLayout()
        layout.addLayout(row)
        self.button(row, "校验并显示差异", self.validate)
        self.button(row, "构建 + 签名 + 验证", self.build_mod)
        self.button(row, "检测设备", self.refresh_devices)
        self.devices = QComboBox()
        self.devices.addItem("请先检测并明确选择测试设备", None)
        layout.addWidget(self.devices)
        self.allow_update = QCheckBox("允许更新所选测试实例的同签名应用（不同签名始终拒绝）")
        layout.addWidget(self.allow_update)
        row2 = QHBoxLayout()
        layout.addLayout(row2)
        self.button(row2, "查看设备状态", self.inspect_device)
        self.button(row2, "安装本项目已验证 APK", self.install_mod)
        self.button(row2, "启动 / 日志 / 截图", self.capture)
        layout.addWidget(QLabel("安装不会卸载应用或清除数据。日志/启动成功仅代表技术检测通过，游戏修改是否显示请查看截图。"))
        self.logs = QPlainTextEdit()
        self.logs.setReadOnly(True)
        layout.addWidget(self.logs)

    def background(self, task, callback=None):
        if self.jobs:
            raise ValueError("已有操作执行中，请等它完成")
        thread = QThread(self)
        worker = Worker(task)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        self.active_callback = callback
        worker.done.connect(self.on_worker_done)
        worker.failed.connect(self.on_worker_failed)
        worker.done.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.done.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        thread.finished.connect(self.on_worker_finished)
        thread.finished.connect(thread.deleteLater)
        self.jobs.append((thread, worker))
        self.statusBar().showMessage("正在执行，请稍候…")
        thread.start()

    @Slot(object)
    def on_worker_done(self, result):
        self.logs.appendPlainText(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        if self.active_callback:
            self.guard(lambda: self.active_callback(result))

    @Slot(str)
    def on_worker_failed(self, error):
        self.logs.appendPlainText("失败：" + error)

    @Slot()
    def on_worker_finished(self):
        self.jobs.clear()
        self.active_callback = None
        self.statusBar().showMessage("操作完成，请查看结果或错误日志")

    def validate(self):
        self.save()
        path = self.mod_path
        self.background(lambda: {"changes": apply_config(path)[2]})

    def build_mod(self):
        self.save()
        path = self.mod_path
        self.background(lambda: build(path))

    def refresh_devices(self):
        def populate(items):
            self.devices.clear()
            self.devices.addItem("请选择测试设备", None)
            for item in items:
                self.devices.addItem(f"{item['serial']} · {item['state']} · {item['description']}", item["serial"] if item["state"] == "device" else None)
        self.background(adb.devices, populate)

    def serial(self):
        serial = self.devices.currentData()
        if not serial:
            raise ValueError("请明确选择测试设备")
        return serial

    def inspect_device(self):
        serial = self.serial()
        self.background(lambda: adb.device_info(serial, self.info["package"]))

    def built_apk(self):
        report = read_json(ROOT / "output/latest-build.json")
        if report["status"] != "signed_and_verified" or Path(report["config"]) != self.mod_path:
            raise ValueError("请先成功构建当前 MOD")
        if report.get("config_sha256") != sha256(self.mod_path) or read_json(self.mod_path) != self.history.current:
            raise ValueError("当前配置在构建后发生变更，请保存并重新构建")
        _, patches, _ = apply_config(self.mod_path)
        expected = {item["path"]: item["after_sha256"] for item in report["modifications"]}
        if {name: sha256(raw) for name, raw in patches.items()} != expected:
            raise ValueError("资源文件在构建后发生变更，请重新构建")
        path = Path(report["signed"])
        if sha256(path) != report["signed_sha256"]:
            raise ValueError("输出 APK 哈希变化，请重新构建")
        return path

    def install_mod(self):
        serial, path, update = self.serial(), self.built_apk(), self.allow_update.isChecked()
        self.background(lambda: adb.install(path, serial, update))

    def capture(self):
        serial, path = self.serial(), self.built_apk()
        self.background(lambda: adb.launch_and_collect(path, serial, "editor-test"))

    def rename(self):
        config = copy.deepcopy(self.history.current)
        if not self.name.text().strip():
            raise ValueError("名称不能为空")
        config["name"] = self.name.text().strip()
        self.history.set(config)
        self.refresh()

    def save(self):
        write_json(self.mod_path, self.history.current)
        self.statusBar().showMessage("已保存：" + str(self.mod_path))

    def open_mod(self):
        path, _ = QFileDialog.getOpenFileName(self, "打开 MOD 配置", str(ROOT / "mods"), "JSON (*.json)")
        if path:
            apply_config(path)
            self.mod_path = Path(path).resolve()
            self.history = History(read_json(path))
            self.refresh()

    def create_mod(self):
        path, _ = QFileDialog.getSaveFileName(self, "新建 MOD：选择新文件夹中的 mod.json", str(ROOT / "mods/new_mod/mod.json"), "JSON (*.json)")
        if path:
            config = new_mod(path)
            self.mod_path = Path(path).resolve()
            self.history = History(config)
            self.refresh()

    def copy_mod(self):
        path, _ = QFileDialog.getSaveFileName(self, "复制 MOD 到新的 mod.json", str(ROOT / "mods/copied_mod/mod.json"), "JSON (*.json)")
        if path:
            target = Path(path).resolve()
            if target.exists():
                raise ValueError("目标已存在，拒绝覆盖")
            target.parent.mkdir(parents=True, exist_ok=True)
            for op in self.history.current["operations"]:
                if op.get("type") == "png_replace":
                    from core.common import inside
                    src = inside(self.mod_path.parent, op["source"])
                    dest = inside(target.parent, op["source"])
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if src != dest:
                        shutil.copy2(src, dest)
            write_json(target, self.history.current)
            self.mod_path = target
            self.history = History(read_json(target))
            self.refresh()

    def undo(self):
        self.history.undo()
        self.refresh()

    def redo(self):
        self.history.redo()
        self.refresh()

    def refresh(self):
        self.project_label.setText("当前配置：" + str(self.mod_path))
        self.name.setText(self.history.current["name"])
        self.changes.setPlainText(json.dumps(self.history.current["operations"], ensure_ascii=False, indent=2))
        self.refresh_text()
        if hasattr(self, "scenario_panel"):
            self.scenario_panel.refresh()
        if hasattr(self, "profile_panel"):
            self.profile_panel.refresh()

    def closeEvent(self, event):
        if self.jobs:
            self.statusBar().showMessage("操作尚未结束，请完成后关闭")
            event.ignore()
        else:
            event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    try:
        mod_path = sys.argv[sys.argv.index("--mod") + 1] if "--mod" in sys.argv else None
        window = Studio(mod_path)
    except Exception as error:
        QMessageBox.critical(None, "初始化失败", f"请先运行 inspect.py 和 new_mod.py。\n{error}")
        return 1
    window.show()
    if "--smoke-test" in sys.argv:
        def capture():
            target = ROOT / "output/screenshots/editor.png"
            target.parent.mkdir(parents=True, exist_ok=True)
            window.grab().save(str(target))
            print("GUI 启动并截图：", target)
            app.quit()
        QTimer.singleShot(1200, capture)
    return app.exec()
