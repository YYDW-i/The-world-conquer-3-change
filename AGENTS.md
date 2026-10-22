# 本地 WC3 MOD 工程约束

- 使用中文说明、注释和用户界面。先阅读 README 和 docs/06_SUPPORTED_FEATURES.md。
- 游戏基础只能是本机原始 APK。原件及 original/ 备份必须先校验哈希，绝不覆盖。
- 不上传 APK、提取资源、签名密钥和大型输出。保持 .gitignore 的本地资料排除规则。
- 未验证的 BTL/world 字段只读。禁止把 WC4/WC2 的字段或推断当成 WC3 已知布局。
- 写入功能须绑定实际文件、字段证据与测试。保留未知字节，任何计划外 APK 内容差异必须报错。
- 运行时成功必须有实际截图或明确运行证据。安装 Success 和进程存在不能代替画面验证。
- ADB 必须明确选设备；不卸载、清数据、绕过内购/授权或解锁规则。原版与测试实例分开。
- 命令从项目根目录执行；入口加载 scripts/_bootstrap.py，依赖在 tools/python。
- 核心检查：python scripts/test.py；GUI 检查：python scripts/gui_test.py。变更后更新中文文档和日志。
- 本工程当前地图预览是原始记录矩阵，没有已验证的地理语义。下一步聚焦 WC3 v3 城市坐标到真实画面的映射。
