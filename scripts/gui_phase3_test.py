"""真实 Qt 点击检查账号设置、恢复战场经济及撤销，不访问设备。"""
import _bootstrap
import tempfile
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from core.common import ROOT
from core.mods import apply_config
from core.native import NATIVE_PATH
from editor.app import Studio

if __name__=='__main__':
    app=QApplication([]);window=Studio();window.show()
    with tempfile.TemporaryDirectory(dir=ROOT/'workspace') as directory:
        window.mod_path=Path(directory)/'mod.json'
        window.tabs.setCurrentIndex(7);app.processEvents();panel=window.profile_panel
        def click(label):
            button=next(b for b in panel.findChildren(QPushButton) if b.text()==label)
            QTest.mouseClick(button,Qt.MouseButton.LeftButton);app.processEvents()
        QTest.mouseClick(panel.storage,Qt.MouseButton.LeftButton)
        QTest.mouseClick(panel.resources,Qt.MouseButton.LeftButton)
        click('应用账号 APK 设置');window.save()
        assert NATIVE_PATH in apply_config(window.mod_path)[1]
        window.undo();assert not panel.storage.isChecked() and not panel.resources.isChecked()
        window.redo();assert panel.storage.isChecked() and panel.resources.isChecked()
        window.scenario_panel.free_armies()
        assert any(o.get('path')=='assets/data/ArmySettings.json' for o in window.history.current['operations'])
        click('恢复原版战场经济和将领价格');window.save()
        assert 'assets/data/ArmySettings.json' not in apply_config(window.mod_path)[1]
        assert not panel.root_permission.isChecked()
        target=ROOT/'output/screenshots/editor-phase3-account.png'
        assert window.grab().save(str(target))
        print('第三阶段 GUI 检查通过：真实按钮、APK补丁、撤销重做与原版经济恢复。',target)
    window.close()
