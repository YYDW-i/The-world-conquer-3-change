"""真实 Qt 控件交互验证，不安装应用、不修改原版。"""
import _bootstrap
import copy
import tempfile
import json
from pathlib import Path
from PySide6.QtCore import Qt, QPointF, QEventLoop, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from core.common import ROOT, read_json, write_json
from core.mods import apply_config
from editor.app import Studio

if __name__ == "__main__":
    app = QApplication([])
    window = Studio()
    with tempfile.TemporaryDirectory(dir=ROOT / "workspace") as temp:
        path = Path(temp) / "mod.json"
        window.mod_path = path
        window.show()
        app.processEvents()
        window.tabs.setCurrentIndex(1)
        window.language.setCurrentText("assets/stringtable_cn.ini")
        window.key.setCurrentText("text5_main_conquest")
        window.value.setText("MOD2 征服世界")
        button = next(b for b in window.findChildren(QPushButton) if b.text() == "加入变更")
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        app.processEvents()
        window.save()
        _, patches, details = apply_config(path)
        assert any(x["edits"][0]["after"] == "MOD2 征服世界" for x in details)
        window.undo()
        assert window.value.text() == "MOD 征服世界"
        window.redo()
        assert window.value.text() == "MOD2 征服世界"
        window.restore_text()
        assert window.value.text() == "征服世界"
        window.undo()
        assert window.value.text() == "MOD2 征服世界"
        window.save()
        assert read_json(path) == window.history.current
        # 真正通过 QThread 执行校验，并确认 GUI 线程收到结果，避免只测同步方法。
        window.background(lambda: {"async_patch_files": sorted(apply_config(path)[1])})
        loop = QEventLoop()
        window.jobs[0][0].finished.connect(loop.quit)
        QTimer.singleShot(60000, loop.quit)
        loop.exec()
        assert not window.jobs, "异步任务未正常结束"
        assert "async_patch_files" in window.logs.toPlainText()
        screenshots = []
        for index, name in [(1, "editor-text"), (3, "editor-records"), (4, "editor-scenario")]:
            window.tabs.setCurrentIndex(index)
            app.processEvents()
            if index == 3:
                column, row = window.world.width // 2, window.world.height // 2
                point = window.record_view.mapFromScene(QPointF(column * 10 + 5, row * 10 + 5))
                QTest.mouseClick(window.record_view.viewport(), Qt.MouseButton.LeftButton, pos=point)
                assert json.loads(window.record_detail.text())["index"] == row * window.world.width + column
            target = ROOT / f"output/screenshots/{name}.png"
            assert window.grab().save(str(target))
            screenshots.append(str(target))
        window.close()
    write_json(ROOT / "output/logs/gui-test.json", {"status": "passed", "assertions": ["真实按钮加入变更", "配置保存与补丁生成", "撤销", "重做", "恢复原值", "QThread 异步校验结果返回", "真实记录点击与索引映射", "场景/记录视图截图"], "screenshots": screenshots})
    print("GUI 真实控件验证通过，截图已保存")
