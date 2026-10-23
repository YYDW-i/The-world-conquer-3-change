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
- 第二阶段已确认 BTL 116 字节头、116 字节国家记录、20 字节建筑记录及坐标映射；证据见 docs/10_PHASE2_CITY_RESOURCES.md。未知区段仍只读。
- 设置表封装常量仅从哈希锁定的本地 ELF 读取，不提交提取常量或解码后的版权表。普通将领必须排除商品表引用，不能修改军校/付费/解锁条件。
- 9999 是战场资源上限，单位零成本是全局规则修改；不得将二者宣传为真正无限资源。
- 第二阶段 GUI 检查：python scripts/gui_phase2_test.py。
- 修改 BTL 时必须自动维护 ch_battle.bin 中对应摘要与目录摘要；不关闭原生检查。摘要目录外 BTL 不开放构建写入。
- 第二阶段运行证据见 research/experiments/phase2-runtime.json；支持状态须区分已实测的生产/雇佣和仅静态验证的字段。
