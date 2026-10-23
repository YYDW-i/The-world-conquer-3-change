# 第一里程碑交付报告

此为第一阶段历史报告，能力范围以 [第二阶段报告](10_PHASE2_CITY_RESOURCES.md) 和 [当前支持状态](06_SUPPORTED_FEATURES.md) 为准。

2026-10-22，项目路径 `D:\The world conquer`。

## 实际完成

基于原始 WC3 1.10.6 / versionCode 29，完成 **原版分析→配置修改→局部补丁→打包→对齐→签名→验证→独立雷电安装→启动→实际画面验证**。

最终 APK：`output/signed/my_first_mod.apk`。

SHA-256：`65e9e95a429389230a9770a80a3dcf227c73c58da39f8f31c5ffd3598dfb9a7c`。

模拟器内已安装 APK 的 SHA-256 与该输出完全相同；助手已读取 `output/screenshots/mod-final-main.png`，确认显示 **MOD 征服世界**。原版根文件和 original/ 备份哈希始终一致。原有官方签名实例没有被覆盖或卸载。

## 数据与地图

- 1957 个实际 ZIP 条目，297 个 BTL v3，9 个征服文件。
- 静态年份标签包括 1939、1943、1950、1960、1975；额外四个征服文件的界面映射仍待确认。
- world.bin 满足 134×48 条、每条 12 字节的记录长度方程；不宣称已经恢复地理语义。
- 1939 真实运行中能从欧洲平移到中国，截图见乌鲁木齐、拉萨、重庆、武汉、北京、南京、上海。
- 37 个游戏 JSON 实为二进制封装，算法尚未确认，不支持直接编辑。

## 已测试的工程能力

14 项单元/真实 APK 集成测试全部通过，最终运行耗时 110.231 秒。连续两次构建的未签名 APK 和签名 APK 分别哈希一致，v1/v2/v3 签名和 zipalign 均通过。

GUI 真实按钮测试通过：加入变更、保存、撤销、重做、恢复原值、QThread 异步校验结果返回、原始记录点击与索引对应。记录矩阵、文本页和剧本证据页均有实际截图。

同一独立雷电实例已完成“MOD→无内容修改重签名对照→MOD”更新。对照截图 `baseline-main.png` 显示原始文字，`mod-final-main.png` 显示修改文字。更新检查实际拉取已安装 APK 并核对证书，没有清除数据。

英文文本与 PNG 替换经过静态测试；本次未逐一在游戏中观察。也没有对所有游戏流程、年份或长期存档做回归测试。早期曾出现 Java 内存不足报告和测试 VM 掉线，二者因果未单独复现；调整本次新实例资源后已恢复，不把这段失败隐瞒为成功。

## 如何继续使用

双击根目录 `启动编辑器.cmd`，或：

```powershell
Set-Location 'D:\The world conquer'
python scripts/editor.py
```

在项目页复制到 `mods/my_second_mod/mod.json`，编辑白名单文本或合规 PNG，保存，进入构建页校验和构建。详细步骤见 `03_MOD_GUIDE.md`。命令行：

```powershell
python scripts/validate.py --mod mods/my_second_mod/mod.json
python scripts/build.py --mod mods/my_second_mod/mod.json
python scripts/install.py --list
```

安装时必须填写实际检测到的独立测试实例序列号。不要尝试用不同证书覆盖原版。

## 尚未支持与下一步

国家、城市、军队、将领、地形、外交和胜利条件没有经过证实的二进制字段映射，因此没有可写按钮。完整全球覆盖、横向循环和所有年份的地图绑定尚未验证。

下一步只聚焦：**从 WC3 原生加载逻辑确认 BTL 城市坐标字段，并与 world.bin 记录、重庆/武汉的真实画面建立交叉映射**。确认后再开放一个最小、可撤销、经过运行验证的地图编辑操作。
