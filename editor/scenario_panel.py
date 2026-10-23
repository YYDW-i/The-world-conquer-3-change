"""真实 BTL 地图、城市属性、战场资源和普通将领配置面板。"""
import copy
import json
import struct
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QColor, QBrush, QPen, QPolygonF, QFont
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QSplitter, QLabel, QPushButton,
    QComboBox, QSpinBox, QLineEdit, QTabWidget, QGraphicsScene, QCheckBox, QPlainTextEdit, QTableWidget,
    QTableWidgetItem, QHeaderView, QGroupBox)
from core.catalog import game_catalog
from core.common import sha256
from core.formats import LANGUAGE_PATHS, LanguageTable
from core.scenario import Scenario
from core.settings import original_table


class ScenarioPanel(QWidget):
    def __init__(self, studio):
        super().__init__()
        self.studio = studio
        self.catalog = game_catalog()
        self.selected_tile = 2743
        self.loading = False
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        layout.addLayout(row)
        row.addWidget(QLabel("真实征服剧本"))
        self.scenario_choice = QComboBox()
        for path, item in self.catalog["scenarios"].items():
            self.scenario_choice.addItem(item["label"] + " · " + path, path)
        row.addWidget(self.scenario_choice)
        self.labels_on = QCheckBox("显示城市名称")
        row.addWidget(self.labels_on)
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.make_map()
        self.make_resources()
        self.make_templates()
        self.scenario_choice.currentIndexChanged.connect(lambda: self.studio.guard(self.refresh))
        self.labels_on.toggled.connect(lambda: self.studio.guard(self.draw_map))
        self.refresh()

    def button(self, layout, text, fn):
        button = QPushButton(text)
        button.clicked.connect(lambda: self.studio.guard(fn))
        layout.addWidget(button)
        return button

    def spin(self, low, high):
        control = QSpinBox()
        control.setRange(low, high)
        return control

    def page(self, name):
        widget = QWidget()
        self.tabs.addTab(widget, name)
        return QVBoxLayout(widget)

    def path(self):
        return self.scenario_choice.currentData()

    def operation_key(self, op):
        kind = op.get("type")
        identifier = op.get("tile") if kind in {"city_add", "city_set"} else op.get("country_index")
        if kind == "settings_numbers":
            identifier = (op.get("id"), op.get("field"))
        elif kind == "city_label":
            identifier = op.get("name_id")
        return op.get("path"), kind, identifier

    def upsert(self, operations, remove=None):
        config = copy.deepcopy(self.studio.history.current)
        keys = {self.operation_key(op) for op in operations}
        config["operations"] = [op for op in config["operations"]
                                if self.operation_key(op) not in keys and not (remove and remove(op))]
        config["operations"].extend(operations)
        self.studio.history.set(config)
        self.studio.refresh()

    def scenario_operation(self, kind, **values):
        return {"type": kind, "path": self.path(), "expected_sha256": self.catalog["scenarios"][self.path()]["sha256"], **values}

    def settings_operation(self, table, ident, field, value):
        source = original_table(table)
        return {"type": "settings_numbers", "path": f"assets/data/{table}.json", "expected_sha256": sha256(source.raw),
                "id": ident, "field": field, "expected": source.by_id[ident][field], "value": value}

    def make_map(self):
        from editor.app import RecordView
        layout = self.page("地图添加与属性")
        layout.addWidget(QLabel("真实国家归属与城市坐标；使用原生 54/64/32 像素格网比例。没有仿造原版贴图。点击陆地格后添加城市；已有建筑用属性修改。"))
        split = QSplitter()
        layout.addWidget(split)
        self.map_view = RecordView()
        self.map_scene = QGraphicsScene(self.map_view)
        self.map_view.setScene(self.map_scene)
        self.map_view.selected.connect(lambda tile: self.studio.guard(lambda: self.select_tile(tile)))
        split.addWidget(self.map_view)
        form_widget = QWidget()
        form = QVBoxLayout(form_widget)
        fields = QFormLayout()
        form.addLayout(fields)
        coordinate = QHBoxLayout()
        self.x, self.y = self.spin(0, 133), self.spin(0, 47)
        coordinate.addWidget(self.x)
        coordinate.addWidget(self.y)
        self.button(coordinate, "定位", self.locate)
        fields.addRow("格子 X / Y", coordinate)
        self.tile_label = QLabel()
        fields.addRow("编号 / 当前建筑", self.tile_label)
        self.name_choice = QComboBox()
        self.name_choice.addItem("无名称", 0)
        for ident, name in sorted(self.catalog["cities"].items()):
            self.name_choice.addItem(f"{name} ({ident})", ident)
        fields.addRow("已有城市名称", self.name_choice)
        self.custom_name = QLineEdit()
        self.custom_name.setPlaceholderText("留空沿用上方名称，如 MOD01")
        fields.addRow("新增名称", self.custom_name)
        self.custom_id = self.spin(18000, 32000)
        self.custom_id.setValue(19001)
        fields.addRow("新增名称编号", self.custom_id)
        self.tier = QComboBox()
        for row in self.catalog["buildings"].values():
            if row["Type"] == 2:
                self.tier.addItem(f"{row['OName']} · {row['Id']}", row["Id"])
        fields.addRow("城市等级模板", self.tier)
        self.style = self.spin(1, 3)
        self.style.setValue(3)
        fields.addRow("原版外观样式", self.style)
        self.owner_choice = QComboBox()
        fields.addRow("所属国家", self.owner_choice)
        self.factory, self.airport = self.spin(0, 4), self.spin(0, 3)
        self.launch = self.spin(0, 1)
        fields.addRow("工厂等级", self.factory)
        fields.addRow("机场等级", self.airport)
        fields.addRow("发射设施等级", self.launch)
        self.button(form, "在空格添加城市", lambda: self.apply_city(True))
        self.button(form, "应用已有建筑的城市属性", lambda: self.apply_city(False))
        self.button(form, "恢复此格的本项目修改", self.restore_tile)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        form.addWidget(self.detail)
        split.addWidget(form_widget)
        split.setSizes([790, 360])

    def make_resources(self):
        layout = self.page("战场资源与普通将领")
        layout.addWidget(QLabel("战场金钱/钢铁/石油：新开剧本生效，范围 0–9999。9999 是大额初始值，不是真正无限。普通将领仅调整军校游戏币价格，不修改付费商品或解锁条件。"))
        group = QGroupBox("所选剧本的国家初始资源")
        form = QFormLayout(group)
        self.resource_country = QComboBox()
        self.resource_country.currentIndexChanged.connect(lambda: self.studio.guard(self.load_resource_values))
        form.addRow("国家", self.resource_country)
        self.resource_spins = {name: self.spin(0, 9999) for name in ("money", "steel", "oil")}
        for name, text in [("money", "金钱"), ("steel", "钢铁"), ("oil", "石油")]:
            form.addRow(text, self.resource_spins[name])
        controls = QHBoxLayout()
        self.button(controls, "填充 9999", lambda: [spin.setValue(9999) for spin in self.resource_spins.values()])
        self.button(controls, "加入初始资源修改", self.apply_resources)
        self.button(controls, "撤销该国资源修改", self.restore_resources)
        form.addRow(controls)
        layout.addWidget(group)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.button(row, "战场单位招募/移动零成本（所有国家）", self.free_armies)
        self.button(row, "恢复战场单位费用", lambda: self.upsert([], lambda op: op.get("path") == "assets/data/ArmySettings.json"))
        self.general_table = QTableWidget(0, 4)
        self.general_table.setHorizontalHeaderLabels(["ID", "普通军校将领", "军校 ID", "当前配置的勋章价格"])
        self.general_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.general_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.general_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.general_table)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.general_price = self.spin(0, 50000)
        row.addWidget(QLabel("所选将领价格"))
        row.addWidget(self.general_price)
        self.button(row, "应用所选普通将领价格", self.apply_general)
        self.button(row, "全部普通军校将领设为 0", self.free_generals)
        self.button(row, "恢复普通将领价格", lambda: self.upsert([], lambda op: op.get("path") == "assets/data/CommanderSettings.json"))

    def make_templates(self):
        layout = self.page("城市等级模板参数")
        layout.addWidget(QLabel("这里修改原版 BuildingSettings 全局模板：影响所有剧本里使用该等级的城市，包含 AI。不是只改变一个城市。"))
        form = QFormLayout()
        layout.addLayout(form)
        self.template = QComboBox()
        for row in self.catalog["buildings"].values():
            if row["Type"] == 2:
                self.template.addItem(f"{row['OName']} ({row['Id']})", row["Id"])
        form.addRow("城市等级模板", self.template)
        self.template_values = {}
        for field, text in [("ProduceMoney", "每回合金钱产出"), ("ProduceSteel", "每回合钢铁产出"),
                            ("ProduceOil", "每回合石油产出"), ("CityRecovery", "城市恢复参数"), ("ArmyRecovery", "部队恢复参数")]:
            control = self.spin(0, 9999)
            self.template_values[field] = control
            form.addRow(text, control)
        self.template.currentIndexChanged.connect(lambda: self.studio.guard(self.load_template))
        self.button(layout, "应用全局模板参数", self.apply_template)
        self.button(layout, "恢复此模板", lambda: self.upsert([], lambda op: op.get("path") == "assets/data/BuildingSettings.json" and op.get("id") == self.template.currentData()))
        layout.addStretch()

    def refresh(self):
        if self.loading:
            return
        self.loading = True
        try:
            source = self.catalog["scenarios"][self.path()]["scenario"]
            names = dict(self.catalog["cities"])
            self.name_choice.clear()
            self.name_choice.addItem("无名称", 0)
            for ident, name in sorted(names.items()):
                self.name_choice.addItem(f"{name} ({ident})", ident)
            for op in self.studio.history.current["operations"]:
                if op.get("type") == "city_label" and op.get("path") == "assets/stringtable_cn.ini":
                    names[op["name_id"]] = op["value"]
                    if self.name_choice.findData(op["name_id"]) < 0:
                        self.name_choice.addItem(f"{op['value']} ({op['name_id']})", op["name_id"])
            operations = [op for op in self.studio.history.current["operations"] if op.get("path") == self.path()]
            allowed_names = {"city_cityname_" + str(ident): name for ident, name in names.items()}
            raw, _ = source.apply(operations, self.catalog["world"], allowed_names)
            self.preview = Scenario(raw)
            self.preview_names = names
            self.info.setText(f"{self.catalog['scenarios'][self.path()]['label']}：{self.preview.width}×{self.preview.height} 区域，"
                              f"{len(self.preview.countries)} 国，{len(self.preview.buildings)} 条建筑记录（包含城市、油田等）；所有位置来自真实 BTL。")
            previous = self.resource_country.currentData()
            self.owner_choice.clear()
            self.resource_country.clear()
            for country in self.preview.countries:
                name = self.catalog["labels"].get(f"text3_countryname_{country.nation_id}", str(country.nation_id))
                label = f"{name} · 索引 {country.index} / 剧本ID {country.scenario_id}"
                self.owner_choice.addItem(label, country.index)
                self.resource_country.addItem(label, country.index)
            if previous is not None:
                self.resource_country.setCurrentIndex(max(0, self.resource_country.findData(previous)))
            self.draw_map()
            try:
                self.preview.owner_offset(self.selected_tile)
            except ValueError:
                self.selected_tile = self.preview.origin_y * 134 + self.preview.origin_x
            self.select_tile(self.selected_tile)
            self.load_resource_values(force=True)
            self.refresh_generals()
            self.load_template()
        finally:
            self.loading = False

    def position(self, tile):
        x, y = tile % 134, tile // 134
        return QPointF(x * 10.8, (y - 1) * 12.8 + (6.4 if x % 2 else 0))

    def draw_map(self):
        center = self.map_view.mapToScene(self.map_view.viewport().rect().center())
        had_items = bool(self.map_scene.items())
        self.map_scene.clear()
        polygon = QPolygonF([QPointF(-7.2, 0), QPointF(-3.6, -6.4), QPointF(3.6, -6.4), QPointF(7.2, 0), QPointF(3.6, 6.4), QPointF(-3.6, 6.4)])
        for y in range(self.preview.origin_y, self.preview.origin_y + self.preview.height):
            for local_x in range(self.preview.width):
                x = (local_x + self.preview.origin_x) % 134
                tile = y * 134 + x
                owner = self.preview.owner(tile)
                color = QColor("#234357")
                if 0 <= owner < len(self.preview.countries):
                    color = QColor.fromRgb(self.preview.countries[owner].color & 0xffffff)
                    color = color.darker(130)
                item = self.map_scene.addPolygon(polygon, QPen(QColor("#203141"), 0.3), QBrush(color))
                item.setPos(self.position(tile))
                item.setData(0, tile)
                item.setToolTip(f"格子 {tile} ({x},{y}) / 国家索引 {owner}")
        for tile, raw in self.preview.building_by_tile.items():
            data = self.preview.building(tile)
            definition = self.catalog["buildings"].get(data["building_id"], {})
            if definition.get("Type") != 2:
                continue
            position = self.position(tile)
            dot = self.map_scene.addEllipse(-2.4, -2.4, 4.8, 4.8, QPen(QColor("white"), 0.7), QBrush(QColor("#eab308")))
            dot.setPos(position)
            dot.setData(0, tile)
            name = self.preview_names.get(data["name_id"], "未命名城市")
            dot.setToolTip(name)
            if self.labels_on.isChecked():
                text = self.map_scene.addSimpleText(name, QFont("Microsoft YaHei", 6))
                text.setBrush(QBrush(QColor("white")))
                text.setPos(position + QPointF(3, -8))
                text.setData(0, tile)
        self.map_scene.setSceneRect(self.map_scene.itemsBoundingRect())
        if had_items:
            self.map_view.centerOn(center)
        else:
            self.map_view.centerOn(self.position(self.selected_tile))

    def select_tile(self, tile):
        self.preview.owner_offset(tile)
        self.selected_tile = tile
        old_marker = getattr(self, 'selection_marker', None)
        if old_marker is not None and old_marker in self.map_scene.items():
            self.map_scene.removeItem(old_marker)
        self.selection_marker = self.map_scene.addEllipse(-5.5, -5.5, 11, 11, QPen(QColor('#ff4d6d'), 1.8))
        self.selection_marker.setPos(self.position(tile))
        self.selection_marker.setZValue(10)
        self.selection_marker.setData(0, tile)
        self.x.setValue(tile % 134)
        self.y.setValue(tile // 134)
        data = self.preview.building(tile)
        self.custom_name.clear()
        self.tile_label.setText(f"{tile} / " + (str(data["building_id"]) if data else "空建筑格"))
        owner = self.preview.owner(tile)
        self.owner_choice.setCurrentIndex(max(0, self.owner_choice.findData(owner)))
        if data:
            self.name_choice.setCurrentIndex(max(0, self.name_choice.findData(data["name_id"])))
            self.tier.setCurrentIndex(max(0, self.tier.findData(data["building_id"])))
            self.style.setValue(min(3, max(1, data["style"])))
            self.factory.setValue(data["factory_level"])
            self.airport.setValue(data["airport_level"])
            self.launch.setValue(data["launch_level"])
        else:
            self.name_choice.setCurrentIndex(0)
            self.tier.setCurrentIndex(0)
            self.style.setValue(3)
            for spin in (self.factory, self.airport, self.launch):
                spin.setValue(0)
        self.detail.setPlainText(json.dumps(data or {"tile": tile, "owner_index": owner, "building": None}, ensure_ascii=False, indent=2))

    def locate(self):
        tile = self.y.value() * 134 + self.x.value()
        self.select_tile(tile)
        self.map_view.centerOn(self.position(tile))

    def apply_city(self, adding):
        source = self.catalog["scenarios"][self.path()]["scenario"]
        if adding and self.preview.building(self.selected_tile) is not None:
            raise ValueError("此格已有建筑，请使用属性修改按钮")
        if not adding and self.preview.building(self.selected_tile) is None:
            raise ValueError("此格没有建筑，请用添加城市按钮")
        name_id = self.name_choice.currentData()
        label_operations = []
        if self.custom_name.text().strip():
            name_id = self.custom_id.value()
            for path in sorted(LANGUAGE_PATHS):
                value = self.custom_name.text().strip() if path.endswith("_cn.ini") else "City" + str(name_id)
                table = self.studio.tables[path]
                table.add_city_label(name_id, value)
                label_operations.append({"type": "city_label", "path": path, "expected_sha256": sha256(table.raw),
                                         "name_id": name_id, "value": value})
        values = {"name_id": name_id, "building_id": self.tier.currentData(), "style": self.style.value(),
                  "factory_level": self.factory.value(), "airport_level": self.airport.value(),
                  "launch_level": self.launch.value(), "owner_index": self.owner_choice.currentData()}
        kind = "city_set" if self.selected_tile in source.building_by_tile else "city_add"
        operation = self.scenario_operation(kind, tile=self.selected_tile, values=values)
        # 提交到配置前先执行真实内存补丁和重新解析。
        source.apply([operation], self.catalog["world"], {"city_cityname_" + str(i): v for i, v in self.preview_names.items()} | {"city_cityname_" + str(name_id): True})
        self.upsert([operation, *label_operations], lambda op: op.get("path") == self.path()
                    and op.get("type") in {"city_set", "city_add"} and op.get("tile") == self.selected_tile)

    def restore_tile(self):
        tile, path = self.selected_tile, self.path()
        self.upsert([], lambda op: op.get("path") == path and op.get("type") in {"city_add", "city_set"} and op.get("tile") == tile)

    def load_resource_values(self, force=False):
        if (self.loading and not force) or not hasattr(self, "preview"):
            return
        index = self.resource_country.currentData()
        if index is None:
            return
        country = self.preview.countries[index]
        for field, spin in self.resource_spins.items():
            spin.setValue(getattr(country, field))

    def apply_resources(self):
        op = self.scenario_operation("country_resources", country_index=self.resource_country.currentData(),
                                     values={field: spin.value() for field, spin in self.resource_spins.items()})
        self.upsert([op])

    def restore_resources(self):
        index, path = self.resource_country.currentData(), self.path()
        self.upsert([], lambda op: op.get("type") == "country_resources" and op.get("path") == path and op.get("country_index") == index)

    def free_armies(self):
        operations = [self.settings_operation("ArmySettings", row["Id"], field, 0) for row in self.catalog["army"].values()
                      for field in ("CostMoney", "CostSteel", "CostOil", "MoveOil") if row[field] != 0]
        self.upsert(operations)

    def current_setting(self, table, ident, field):
        value = original_table(table).by_id[ident][field]
        for op in self.studio.history.current["operations"]:
            if op.get("type") == "settings_numbers" and op["path"] == f"assets/data/{table}.json" and op["id"] == ident and op["field"] == field:
                value = op["value"]
        return value

    def refresh_generals(self):
        self.general_table.setRowCount(len(self.catalog["generals"]))
        for index, row in enumerate(self.catalog["generals"]):
            values = (row["Id"], row.get("OName") or row.get("Name"), row["SchoolId"], self.current_setting("CommanderSettings", row["Id"], "CostMedals"))
            for column, value in enumerate(values):
                self.general_table.setItem(index, column, QTableWidgetItem(str(value)))

    def apply_general(self):
        index = self.general_table.currentRow()
        if index < 0:
            raise ValueError("请先选择一个普通军校将领")
        ident = int(self.general_table.item(index, 0).text())
        self.upsert([self.settings_operation("CommanderSettings", ident, "CostMedals", self.general_price.value())])

    def free_generals(self):
        self.upsert([self.settings_operation("CommanderSettings", row["Id"], "CostMedals", 0)
                     for row in self.catalog["generals"] if row["CostMedals"] != 0])

    def load_template(self):
        ident = self.template.currentData()
        if ident is None:
            return
        for field, spin in self.template_values.items():
            spin.setValue(self.current_setting("BuildingSettings", ident, field))

    def apply_template(self):
        ident = self.template.currentData()
        self.upsert([self.settings_operation("BuildingSettings", ident, field, spin.value()) for field, spin in self.template_values.items()])
