# 故障排查

## 运行找不到 PySide6 / Pillow

请从项目根目录通过 `python scripts/editor.py` 启动，脚本会加载项目 `tools/python`。如果依赖被移动：

```powershell
python -m pip install --target tools/python -r requirements.txt
```

不要直接双击 `editor/app.py`，它没有命令行入口的路径引导。

## inspect 循环导入

初次开发时 `scripts/inspect.py` 遮蔽标准库 inspect，已在 `_bootstrap.py` 移除 scripts 目录的模块搜索优先级。所有入口都要先导入 `_bootstrap`；回归测试使用最终文件执行通过。

## 语言表重复键

原版确实有 `text4_skill` 等重复定义。读取器保留它们的全部原始字节，不拒绝整个文件；如果被编辑目标自身重复，则拒绝写入，以免猜测游戏选择哪一项。

## 文本新字符不可用

游戏有位图字体。只能使用当前支持集合中的字符；例如 `MOD2 征服世界` 可用，任意新汉字不一定有字形。不能靠放宽校验宣称新字可显示。长文本可能挤出按钮，必须看实际截图。

## 哈希/版本不匹配

不要改 expected 哈希以绕过检查。先确认 APK 是否换版本或损坏。将新版本放入独立工程重新分析，保留旧工程和签名密钥。

## 签名冲突 / 已安装游戏

官方原版与本地 MOD 证书不同，无法正常覆盖。使用 `WC3-Mod-Test` 或另一台空白雷电实例。工具不会建议或执行自动卸载原版。`--allow-update` 只允许进一步检查同签名更新，不能绕过不同证书限制。

## adb devices 没有设备或设备掉线

先启动雷电再检测。`setup.py` 会显示实际 ADB 路径，项目工具和雷电自带工具均可发现。需要指定本地工具时在 `.wc3-local.json` 配置：

```json
{"tools": {"adb": "D:/leidian/LDPlayer14/adb.exe"}}
```

同一时间避免其他 ADB 版本反复重启服务。不得在两个设备存在时依赖“第一个设备”自动安装。

本次确实发生过 Java 内存不足与雷电测试 VM 掉线。将本次新建实例改为 2 核/2GB、单独启动后恢复。本工具没有修改 Windows 分页文件、系统 PATH、其他应用的内存设置或用户数据。

## JADX 需要写 AppData / 内存不足

`scripts/decompile.py` 已将配置、缓存指向项目目录，并只提取 classes.dex，限制 JVM 内存和线程。直接对整份 APK 使用默认 JVM 百分比曾触发内存不足，失败信息保留在本地日志。最终 DEX 单类分析实际成功。

## 构建输出有警告

以 `output/logs/build-*.log/json` 为准。v1 对部分保留的 META-INF 元数据有提示，v2/v3 仍必须验证成功。失败结果标记 failed，不把待验证的 pending APK 当作最终成功产物。只想分析静态结果可用 `--unsigned-only`，未签名 APK 不能直接安装。

## 地图窗口不是游戏地图

这是有意保留的研究限制。记录矩阵的颜色不是国界；没有通过二进制读取和运行时定位验证的字段不会开放写入。请查看 `04_MAP_EDITING.md` 和真实游戏截图。
