# 开发日志

## 2026-10-22：第一里程碑

1. 根目录找到唯一 APK，大小 97,484,483 字节。建立 `original/` 备份，原文件与备份 SHA-256 一致，ZIP CRC 全部通过。建立 Git 排除规则，避免 APK、资源、密钥、工具进入仓库。
2. 使用 Python ZIP 分析和官方 aapt，确认 WC3 中文版 1.10.6 / 29，包名 `com.easytech.wc3.chn`，minSdk 21、targetSdk 34，3 种 CPU 架构。
3. 下载项目专用 Google Build Tools / Platform Tools、Apktool、JADX；保存来源和可用校验值。安装项目专用 PySide6 / Pillow / pyelftools / capstone，没有修改系统 PATH。
4. 生成逐条资源清单、297 个 BTL 原始头字、9 个征服清单和 world.bin 记录导出。发现 37 个游戏 JSON 为二进制封装，不按明文编辑。
5. 阅读指定参考项目固定修订，确认它只实现 WC4 v1 入口，没有可用 WC3 v3 解码器；没有复用 WC4 字段。
6. 发现 world.bin 的 `YSAE` 头、134/48 头字和 12 字节记录长度方程。保留全部未知字节，只读查看。发现配置中两个不存在的资源引用，说明不能仅根据 XML 复原运行时。
7. 对比语言表与布局 XML，选择 `text5_main_conquest` 作为首个安全修改；简中增加 `MOD `，英文同样增加 `MOD `。精确记录偏移、旧值、长度和前后哈希。
8. 原版语言表存在重复键，解析器改为保留，禁止编辑重复目标。修复入口脚本遮蔽标准库 inspect。首次签名差异审计将重建的 MANIFEST.MF 当作非预期变化，已明确区分签名条目与游戏内容，仍检查全部非签名条目。
9. 首次完成从原版重新打 ZIP、对齐、本地签名、v1/v2/v3 验证和逐文件内容审计。除了中英文语言表，所有非签名条目的内容逐字节相同。
10. 启动已有雷电实例只读检测，确认原版同版本并截取主菜单。另建 `WC3-Mod-Test` 安装 MOD，安装返回 Success，实际截图显示 `MOD 征服世界`，首个真实修改闭环成立。
11. 14 项单元/真实 APK 集成测试通过；连续两次未签名、签名结果分别哈希一致。GUI 真实按钮测试覆盖加入、保存、撤销、重做、恢复原值。
12. 游戏征服页显示四个所需年份入口。平移 1939 真实地图看到乌鲁木齐、拉萨、重庆、武汉。中国区域的存在得到运行时证据；未声称已完整审计全球覆盖或恢复地理格网。
13. 两台模拟器与默认 JADX 同开时发生内存不足、测试 VM 掉线。关闭本次启动的原实例，把新实例改为 2 核/2048MB 后恢复。JADX 改为项目缓存、DEX 单类分析、受限 JVM，实际输出 LauncherActivity，未绕过授权或支付逻辑。
14. 审核白名单的全部布局引用，发现 HQ 和 close 两个语言键没有布局直接绑定证据，移除可写支持；最终只保留 5 个有 11 套布局引用证据的键。结构化证据见 `research/binary_notes/evidence-index.json`。
15. 同实例安装无内容修改的重签名对照 APK，实际看到原始菜单文字；再通过证书匹配的更新路径恢复 MOD。每次更新均未卸载或清数据。
16. 加入真实 QThread 校验测试，初次轮询测试发生超时；改为真实 QEventLoop 驱动后重跑通过。最终 14 项核心测试全部通过（110.231 秒），GUI 加入变更、保存、撤销、重做、恢复、异步返回及视图截图均通过。

## 可复查的证据文件

- `workspace/analysis/original.json`：原版锁定和备份信息。
- `workspace/analysis/apk.json`、`inventory.json`：真实 APK 信息和文件清单。
- `game-data.json`、`world-records.json`、`btl-inventory.json`：结构化格式研究。
- `native-libraries.json`：ELF 架构、动态符号数量和资源字符串证据。
- `output/logs/tests.txt/json`、`gui-test.json`：测试结果。
- `output/logs/build-*.log/json`：构建、签名、差异和失败记录。
- `output/screenshots/original.png`、`mod-after-start.png`：真实修改前后画面。
- `output/screenshots/mod-map-east.png`：中国区域真实画面。

## 下一阶段优先项

只聚焦一个技术问题：定位 **WC3 v3 BTL 城市坐标读取逻辑，与 world.bin 记录及真实中国城市画面建立可复查映射**。先用两个城市交叉确认记录、坐标轴和偏移，再做一个可撤销的最小坐标实验。不要先堆国家、军队、将领的空编辑面板。
