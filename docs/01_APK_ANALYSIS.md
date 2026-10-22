# 实际 APK 分析

分析日期：2026-10-22（Asia/Shanghai）。唯一游戏文件基础是项目根目录提供的 APK。

| 项目 | 实际结果 |
|---|---|
| 文件 | `D:\The world conquer\wc3_1.10.6.apk` |
| 备份 | `D:\The world conquer\original\wc3_1.10.6.apk` |
| 大小 | 97,484,483 字节 |
| SHA-256 | `5811e1192a826c15d35828a29beb14261718f7405528b7a11807c4cd5f7674a1` |
| 包名 | `com.easytech.wc3.chn` |
| versionName / versionCode | `1.10.6` / `29` |
| minSdk / targetSdk | `21` / `34` |
| 启动 Activity | `com.easytech.wc3.chn.LauncherActivity` |
| CPU 架构 | `arm64-v8a`、`armeabi-v7a`、`x86` |
| ZIP 条目 | 1957，CRC 全部通过 |
| DEX | `classes.dex` |
| SO | 每种架构包含 `libeasytech.so` 与 `liblog.so`，共 6 个 |

这里的“验证”指 ZIP、哈希、Manifest 和签名的技术检查，尚未通过官方发布渠道独立比对原版来源。

原版签名证书 SHA-256：`004e3a22eff942887ad9cd5c81c2c4d0e3482ee47fd296bfca66ba601da95539`。个人 MOD 使用不同的本地测试证书，不能直接覆盖官方签名应用。

## 真实资源

- 297 个 `.btl`：123 个 stage、117 个 operation、45 个 challenge、9 个 conquest、3 个 tutorials。总数与分类均从实际 ZIP 清单统计，首个小端 uint32 均为 3。
- 9 个 `conquest1001.btl` 至 `conquest1009.btl`。
- 30 个 `.bin`，包括 `world.bin`、`map1.bin`、`map1_hd.bin`、`maptext.bin` 和动画数据。
- 403 个 XML，648 个 PNG，273 个 PVR，12 个 PKM，39 个 WebP，66 个 FNT。
- 5 个 `stringtable_*.ini`：简中、繁中、英文、日文、韩文。
- 38 个 `.json`：其中 `assets/data/` 下的 37 个不是明文 JSON；`assets/com.tencent.open.config.json` 是明文 SDK 配置。
- 44 个 WAV、4 个 MP3；无独立 CSV 文件。

精确路径、大小、压缩方式、CRC 和每项 SHA-256 见 `workspace/analysis/inventory.json`。不要根据扩展名直接选择 JSON 解析器。

## 可复查的输出

```powershell
python scripts/setup.py
python scripts/inspect.py
python scripts/native_inspect.py
python scripts/decompile.py
```

输出分别位于 `workspace/analysis/environment.json`、`apk.json`、`inventory.json`、`game-data.json`、`btl-inventory.json`、`world-records.json`、`native-libraries.json`。原版检测脚本遇到多个根目录 APK 时要求明确选择。

## 工具环境

Python 3.13.3、OpenJDK 25.0.3、Git 2.51.0 已存在。新工具均装在项目 `tools/`：Android Build Tools 35.0.0、Platform Tools 37.0.1、Apktool 3.0.3、JADX 1.5.6。PySide6 6.12.0 与 Pillow 13.0.0 位于 `tools/python/`。

Google 工具 ZIP 与官方仓库索引中的 SHA-1 比对通过；Apktool/JADX 资源与官方 GitHub Release API 提供的 SHA-256 比对通过。下载来源和本地哈希完整记录在 `tools/downloads/provenance.json`。这些检查保证下载与发布记录一致，不声称来源提供了它没有提供的独立校验值。

实际雷电目录为 `D:\leidian\LDPlayer14`。已有实例中存在同版本游戏；本次新建 `WC3-Mod-Test` 用于 MOD 安装，没有卸载原有游戏。
