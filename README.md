# 世界征服者 3 · MOD 工作台

本地 Windows / Python / PySide6 工程，基于本目录真实的 `wc3_1.10.6.apk`。支持地图添加城市与属性编辑；第三阶段加入离线 HQ99、账号资源保持上限、装备奖章各999和离线存档路径修复。默认示例已恢复原版战场资源和生产费用。

原版 APK 从未覆盖；根目录文件和 `original/` 备份均按 SHA-256 校验。代码不处理内购、授权绕过或联机安全机制。

## 直接使用

双击根目录的 **启动编辑器.cmd**，或在 PowerShell 执行：

```powershell
Set-Location 'D:\The world conquer'
python scripts/editor.py --mod mods/city_lab/mod.json
```

此电脑已将依赖安装到 `tools/python/`，脚本会自行加载，不需要修改 PATH。

1. 在“项目与能力”复制当前 MOD 到新的文件夹，或新建一个空配置。
2. 进入“城市、地图与资源”：选剧本、点击陆地空格，设置名称/城市等级/国家/工厂/机场，再添加城市。
3. “账号资源与存档”页管理账号资源补丁和存档初始化；当前只确认 AArch64 测试实例。初始化会先备份，需要已授权的临时 root；之后正常游玩和保存无需 root。
4. 在“构建与模拟器”先校验，再构建、签名和验证。
5. 检测设备，明确选择独立测试实例，再安装。界面不会自动卸载应用或清除存档。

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
| 战场经济 | 默认原版有限资源，地面和空军均按原价生产；仍可手动编辑初始值 |
| 离线账号 | HQ99；工业/能源/科技各9999999，勋章货币999999，消费后保持上限；55种装备奖章各999 |
| 存档 | 修复空路径，使用应用私有 files 目录；初始化前完整备份，保留其他进度与未知字段 |
| 普通将领 | 真实军校将领的勋章招募价格可调至 0，排除商品表引用的付费将领；保留解锁条件 |
| 城市模板 | 全局城市等级的三种资源产出及恢复参数，影响 AI |
| 格式研究 | 297 个 BTL 精确分段与无损回写；37 个设置表解码/校验/真实加密回写一致 |

地图页面按真实 BTL 国家归属、城市坐标和原生六边形比例绘制。地形写入、军队部署、外交和胜利条件继续研究。账号资源保持上限与战场资源是两套系统；9999 初始值和旧零成本开关都不等于战场无限。剧本修改须新开对应征服，不能直接改现有局存档。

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
python scripts/gui_phase3_test.py
python scripts/scenarios.py
python scripts/build.py --mod mods/city_lab/mod.json
```

当前产物：`output/signed/city_lab.apk`，配置 `mods/city_lab/mod.json`。保留重庆东侧 `(64,20)` 的 MOD01，取消初始9999、单位零成本和将领零价。APK 不携带玩家账号；安装到其他测试实例后可按第三阶段文档备份并初始化离线账号。截图、APK、存档备份只保存在本机，排除在 Git 外。

第三阶段已实际确认 HQ99、999装备奖章、步兵/装甲升级后账号余额不减，以及古德里安按原价3350勋章雇佣后余额不减。28项核心检查和三组GUI交互检查通过。原生修复按本机 ELF 哈希和精确范围审计，Manifest/DEX 保持原样。使用和恢复测试见第三阶段文档。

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
- [第三阶段：账号资源、HQ奖章与存档修复](docs/11_ACCOUNT_AND_SAVES.md)

`workspace/analysis/` 保存真实清单与结构化研究数据，`output/logs/` 保存机器执行结果。版权资源、原版、工具包、密钥和构建产物均不应上传到公共仓库。
