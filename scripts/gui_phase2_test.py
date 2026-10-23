"""点击真实 Qt 控件，验证第二阶段配置、撤销与 APK 补丁，不操作模拟器。"""
import _bootstrap
import tempfile
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from core.common import ROOT, write_json
from core.mods import apply_config
from core.scenario import Scenario
from core.settings import SettingsTable
from editor.app import Studio


def click(panel, label):
    button = next(b for b in panel.findChildren(QPushButton) if b.text() == label)
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    app.processEvents()


if __name__ == '__main__':
    app = QApplication([])
    window = Studio()
    with tempfile.TemporaryDirectory(dir=ROOT / 'workspace') as directory:
        window.mod_path = Path(directory) / 'mod.json'
        window.show()
        window.tabs.setCurrentIndex(6)
        app.processEvents()
        panel = window.scenario_panel
        panel.x.setValue(64)
        panel.y.setValue(20)
        click(panel, '定位')
        assert panel.selected_tile == 2744 and panel.preview.building(2744) is None
        panel.custom_name.setText('MOD02')
        panel.custom_id.setValue(19002)
        panel.tier.setCurrentIndex(panel.tier.findData(10105))
        panel.factory.setValue(3)
        panel.airport.setValue(3)
        click(panel, '在空格添加城市')
        assert panel.preview.building(2744)['name_id'] == 19002
        window.undo()
        assert panel.preview.building(2744) is None
        assert panel.name_choice.findData(19002) == -1
        window.redo()
        assert panel.preview.building(2744)['factory_level'] == 3
        panel.factory.setValue(4)
        click(panel, '应用已有建筑的城市属性')
        assert panel.preview.building(2744)['factory_level'] == 4
        panel.tabs.setCurrentIndex(1)
        panel.resource_country.setCurrentIndex(panel.resource_country.findData(21))
        click(panel, '填充 9999')
        click(panel, '加入初始资源修改')
        assert panel.preview.countries[21].money == 9999
        panel.general_table.selectRow(0)
        ident = int(panel.general_table.item(0, 0).text())
        panel.general_price.setValue(0)
        click(panel, '应用所选普通将领价格')
        click(panel, '战场单位招募/移动零成本（所有国家）')
        panel.tabs.setCurrentIndex(2)
        panel.template_values['ProduceMoney'].setValue(500)
        click(panel, '应用全局模板参数')
        window.save()
        _, patches, _ = apply_config(window.mod_path)
        assert Scenario(patches['assets/conquest1001.btl']).building(2744)['factory_level'] == 4
        assert SettingsTable(patches['assets/data/CommanderSettings.json']).by_id[ident]['CostMedals'] == 0
        assert all(r['CostMoney'] == r['CostSteel'] == r['CostOil'] == r['MoveOil'] == 0
                   for r in SettingsTable(patches['assets/data/ArmySettings.json']).rows)
        screenshots = []
        for index, label in [(0, 'cities'), (1, 'resources'), (2, 'templates')]:
            panel.tabs.setCurrentIndex(index)
            app.processEvents()
            target = ROOT / f'output/screenshots/editor-phase2-{label}.png'
            assert window.grab().save(str(target))
            screenshots.append(str(target))
        click(panel, '恢复此模板')
        panel.tabs.setCurrentIndex(1)
        click(panel, '恢复战场单位费用')
        click(panel, '恢复普通将领价格')
        click(panel, '撤销该国资源修改')
        panel.tabs.setCurrentIndex(0)
        click(panel, '恢复此格的本项目修改')
        assert panel.preview.building(2744) is None
        window.close()
    write_json(ROOT / 'output/logs/gui-phase2-test.json', {'status': 'passed',
        'assertions': ['定位与添加城市', '城市属性修改', '撤销重做和名称选择同步', '国家初始资源',
                       '普通将领价格', '全局单位零成本', '城市模板参数', '真实补丁生成和解码', '恢复修改'],
        'screenshots': screenshots})
    print('第二阶段真实 GUI 交互与补丁验证通过')
