# 世界征服者 3 · MOD 工作台

本地 Windows / Python / PySide6 工程，基于本目录真实的 `wc3_1.10.6.apk`。第一里程碑已实现：修改主菜单文字，构建并签名 APK，安装到独立雷电实例，在游戏中实际看到 **MOD 征服世界**。

原版 APK 从未覆盖；根目录文件和 `original/` 备份均按 SHA-256 校验。代码不处理内购、授权绕过或联机安全机制。

## 直接使用

双击根目录的 **启动编辑器.cmd**，或在 PowerShell 执行：

```powershell
Set-Location 'D:\The world conquer'
python scripts/editor.py
```

此电脑已将依赖安装到 `tools/python/`，脚本会自行加载，不需要修改 PATH。

1. 在“项目与能力”复制当前 MOD 到新的文件夹，或新建一个空配置。
2. 在“界面文本编辑”选择语言和键，编辑后点击“加入变更”。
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
| 数据研究 | 297 个 BTL v3、9 个征服文件、语言标签、world.bin 原始记录矩阵 |

地图地形、国家归属、城市坐标、军队、将领和胜利条件尚未开放写入。记录矩阵只是二进制查看器，不能当作已经恢复的世界地图。真实运行时已见中国区域；完整全球覆盖、横向循环和全部年份的场景绑定仍需研究。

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
```

本次产物：`output/signed/my_first_mod.apk`。原版主菜单截图：`output/screenshots/original.png`；MOD 实际生效截图：`output/screenshots/mod-after-start.png`。所有这些文件只保存在本机，并排除在 Git 外。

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

`workspace/analysis/` 保存真实清单与结构化研究数据，`output/logs/` 保存机器执行结果。版权资源、原版、工具包、密钥和构建产物均不应上传到公共仓库。
