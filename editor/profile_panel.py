"""账号资源与离线存档工作流，和战场经济分开展示。"""
import copy
import json
from pathlib import Path
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QPlainTextEdit, QFileDialog
from core.native import NATIVE_PATH, NATIVE_SHA256
from core.profile import HeadquarterSave
from core.local_account import initialize


class ProfilePanel(QWidget):
    def __init__(self, studio):
        super().__init__()
        self.studio = studio
        self.source = None
        layout = QVBoxLayout(self)
        notice = QLabel("账号功能适用于本机已验证的 AArch64 雷电测试版。\n工业（齿轮）、能源（闪电）、科技（原子）维持 9999999，勋章货币维持 999999；消费后仍保持上限。\n战场金钱、钢铁、石油及地面/空军生产费用使用原版规则。HQ 满级为 99；55 种装备奖章可各设 999。")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        self.storage = QCheckBox("修复离线账号的空保存路径（APK 补丁）")
        self.resources = QCheckBox("账号四类资源保持上限（APK 补丁，不改变战场费用）")
        layout.addWidget(self.storage)
        layout.addWidget(self.resources)
        row = QHBoxLayout()
        layout.addLayout(row)
        studio.button(row, "应用账号 APK 设置", self.apply)
        studio.button(row, "恢复原版战场经济和将领价格", self.restore_economy)
        layout.addWidget(QLabel("先构建并安装本项目 APK。账号初始化先完整备份，再设置 HQ99、资源上限、55种奖章各999。\n需先在游戏 HQ 领取初始将领并按 Home 保存；请在‘构建与模拟器’页明确选择测试设备。"))
        self.root_permission = QCheckBox("我已允许对所选独立测试实例临时使用 root（程序不会自动开启 root）")
        layout.addWidget(self.root_permission)
        row = QHBoxLayout()
        layout.addLayout(row)
        studio.button(row, "备份并初始化所选测试账号", self.initialize)
        row = QHBoxLayout()
        layout.addLayout(row)
        studio.button(row, "打开本地 HQ 存档副本", self.open_save)
        studio.button(row, "导出满级与999奖章的新副本", self.export_save)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setPlainText("本地存档输出不会覆盖输入；账号初始化备份保存在 output/account-backups/。\n绑定在线账号的存档不开放修改。新 APK 安装到其他实例不会携带当前账号。")
        layout.addWidget(self.details)
        self.refresh()

    def refresh(self):
        kinds = {o.get('type') for o in self.studio.history.current['operations'] if o.get('path') == NATIVE_PATH}
        self.storage.setChecked('offline_storage' in kinds)
        self.resources.setChecked('hq_resources' in kinds)

    def apply(self):
        config = copy.deepcopy(self.studio.history.current)
        config['operations'] = [o for o in config['operations'] if o.get('path') != NATIVE_PATH]
        for checkbox, kind in [(self.storage, 'offline_storage'), (self.resources, 'hq_resources')]:
            if checkbox.isChecked():
                config['operations'].append({'type': kind, 'path': NATIVE_PATH, 'expected_sha256': NATIVE_SHA256})
        self.studio.history.set(config)
        self.studio.refresh()

    def restore_economy(self):
        config = copy.deepcopy(self.studio.history.current)
        config['operations'] = [o for o in config['operations'] if o.get('type') != 'country_resources' and
            not (o.get('type') == 'settings_numbers' and o.get('path') in
                 ('assets/data/ArmySettings.json', 'assets/data/CommanderSettings.json'))]
        self.studio.history.set(config)
        self.studio.refresh()

    def initialize(self):
        if not self.root_permission.isChecked():
            raise ValueError("需要明确允许对独立测试实例临时使用 root；不会操作原版实例")
        serial, apk = self.studio.serial(), self.studio.built_apk()
        self.studio.background(lambda: initialize(serial, apk), lambda r: self.details.setPlainText(json.dumps(r, ensure_ascii=False, indent=2)))

    def open_save(self):
        path, _ = QFileDialog.getOpenFileName(self, "打开本地 HQ 存档副本", "", "HQ存档 (*.sav *.bak)")
        if path:
            self.source = Path(path)
            self.details.setPlainText(json.dumps(HeadquarterSave(self.source.read_bytes()).describe(), ensure_ascii=False, indent=2))

    def export_save(self):
        if self.source is None:
            raise ValueError("请先打开本地 HQ 存档副本")
        raw = HeadquarterSave(self.source.read_bytes()).boost()
        path, _ = QFileDialog.getSaveFileName(self, "导出新副本", str(self.source.with_name('headquarter-boosted.sav')), "HQ存档 (*.sav)")
        if path:
            target = Path(path).resolve()
            if target == self.source.resolve() or target.exists():
                raise ValueError("输出必须是尚未存在的新文件，避免覆盖存档")
            target.write_bytes(raw)
            self.details.setPlainText("已导出：" + str(target) + "\n" + json.dumps(HeadquarterSave(raw).describe(), ensure_ascii=False, indent=2))
