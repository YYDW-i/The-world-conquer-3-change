# 世界征服者 3 · MOD 工作台

本地 Windows / Python / PySide6 工程，基于本目录真实的 `wc3_1.10.6.apk`。第二阶段已加入地图添加城市、城市属性、国家初始资源、单位零成本和普通军校将领价格编辑。第一阶段菜单修改已在独立雷电实例实际验证。

原版 APK 从未覆盖；根目录文件和 `original/` 备份均按 SHA-256 校验。代码不处理内购、授权绕过或联机安全机制。

## 直接使用

双击根目录的 **启动编辑器.cmd**，或在 PowerShell 执行：

```powershell
Set-Location 'D:\The world conquer'
python scripts/editor.py --mod mods/city_lab/mod.json
```

此电脑已将依赖安装到 `tools/python/`，脚本会自行加载，不需要修改 PATH。

1. 在“项目与能力”复制当前 MOD 到新的文件夹，或新建一个空配置。
2. 进入最后的“城市、地图与资源”：选剧本、点击陆地空格，设置名称/城市等级/国家/工厂/机场，再添加城市；资源和普通将领在同页子标签中。
3. 在“构建与模拟器”先校验，再构建、签名和验证。
4. 检测设备，明确选择独立测试实例，再安装。界面不会自动卸载应用或清除存档。

## 已实现的范围

| 模块 | 当前能力 |
|---|---|
| APK 分析 | 自动定位、原版备份、SHA-256、ZIP CRC、Manifest、架构、逐文件清单 |
| 文本 MOD | 5 种语言、5 个非付费界面键；最小字节替换，限制未知字形 |
| PNG MOD | 预览、导出、同尺寸同颜色模式替换；已通过真实资源静态测试 |
| 项目管理 | 新建、打开、复制、命名、保存、配置撤销/重做、恢复原值 |
| 构建 | 从原版生成、计划外差异拒绝、zipalign、测试密钥、v1/v2/v3 签名校验 |
| 雷电 | 设备选择、Android 信息、模拟器识别、证书冲突保护、安装、启动、日志、截图 |
| 地图与城市 | 9 个真实征服剧本、国家分区、城市点位；空地添加城市、名称/等级/归属/工厂/机场等属性 |
| 资源 | 国家新局金钱/钢铁/石油 0–9999；全局单位招募与移动零成本 |
| 普通将领 | 真实军校将领的勋章招募价格可调至 0，排除商品表引用的付费将领；保留解锁条件 |
| 城市模板 | 全局城市等级的三种资源产出及恢复参数，影响 AI |
| 格式研究 | 297 个 BTL 精确分段与无损回写；37 个设置表解码/校验/真实加密回写一致 |

当前新增页面按真实 BTL 国家归属、城市坐标和原生六边形比例绘制。旧“地图记录”页仍是原始记录检查器。地形写入、军队部署、外交和胜利条件继续研究。9999 是有限初始值；单位零成本也不涵盖所有消费，**真正无限资源尚未实现**。剧本修改须新开对应征服，不能直接改现有局存档。

## 命令行

```powershell
python scripts/setup.py
python scripts/inspect.py
python scripts/unpack.py
python scripts/validate.py --mod mods/my_first_mod/mod.json
python scripts/build.py --mod mods/my_first_mod/mod.json
python scripts/install.py --list
python scripts/test.py
python scripts/gui_test.py
python scripts/gui_phase2_test.py
python scripts/scenarios.py
python scripts/build.py --mod mods/city_lab/mod.json
```

第二阶段产物：`output/signed/city_lab.apk`，演示配置 `mods/city_lab/mod.json`。在重庆东侧 `(64,20)` 添加 MOD01，并设置该国新局三种资源各 9999。GUI 截图为 `output/screenshots/editor-phase2-*.png`。这些图片与 APK 只保存在本机，排除在 Git 外。

游戏内已实际确认新增城市及三级工厂/机场、初始资源9999、该城零成本生产步兵、普通军校克鲁格0勋章雇佣。示例含152名普通将领零价与全局单位零成本，可在界面分别恢复。23项核心检查和两组GUI交互检查通过，详细证据见第二阶段报告。

首次在另一台电脑准备环境：

```powershell
python scripts/download_tools.py
python -m pip install --target tools/python -r requirements.txt
python scripts/inspect.py --apk '你的原始APK路径'
python scripts/new_mod.py mods/my_first_mod/mod.json --demo
python scripts/editor.py
```

当前示例 MOD 锁定本地 APK 的哈希与版本，其他 APK 必须在独立工程重新分析，不能直接复用。

## 文档与证据

- [APK 分析](docs/01_APK_ANALYSIS.md)
- [格式与字段证据](docs/02_FILE_FORMATS.md)
- [第一个与下一个 MOD](docs/03_MOD_GUIDE.md)
- [地图及中国区域](docs/04_MAP_EDITING.md)
- [构建和测试](docs/05_BUILD_AND_TEST.md)
- [支持状态](docs/06_SUPPORTED_FEATURES.md)
- [故障排查](docs/07_TROUBLESHOOTING.md)
- [开发日志](docs/08_DEVELOPMENT_LOG.md)
- [第一里程碑交付报告](docs/09_MILESTONE_REPORT.md)
- [第二阶段：城市、资源和普通将领操作及证据](docs/10_PHASE2_CITY_RESOURCES.md)

`workspace/analysis/` 保存真实清单与结构化研究数据，`output/logs/` 保存机器执行结果。版权资源、原版、工具包、密钥和构建产物均不应上传到公共仓库。
