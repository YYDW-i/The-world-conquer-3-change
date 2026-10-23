# 构建、签名与雷电测试

第二阶段示例为 `mods/city_lab/mod.json`，输出 `output/signed/city_lab.apk`；以下第一阶段命令中的配置路径可换为该路径。新增检查 `python scripts/scenarios.py` 与 `python scripts/gui_phase2_test.py`。第二阶段核心回归 23 项通过，包含 297 BTL 精确分段、37 表加密回写、177 条剧本摘要、城市与未知字节保留、资源边界、普通将领筛选和数值白名单。游戏中新开 1939 已实际显示城市 MOD01、三级工厂/机场和三种资源各 9999。

## 构建路径

本里程碑只修改 `assets/`。直接保留原版 Manifest、DEX、SO、resources.arsc 和所有未改条目的内容，重新写入 ZIP，去掉旧签名条目，再对齐和签名。这样避免不必要的 Android 资源重编译差异。Apktool 已成功实际解码；当前构建不依赖 Apktool 重建，也未宣称已验证完整资源重编译。

```powershell
Set-Location 'D:\The world conquer'
python scripts/validate.py --mod mods/my_first_mod/mod.json
python scripts/build.py --mod mods/my_first_mod/mod.json
```

流程：验证原版/备份→检查版本和资源哈希→检查补丁冲突→从原版生成 ZIP→审计内容差异→`zipalign -P 16`→本地测试证书签名→`apksigner verify`→再次审计→输出。

本机成功输出：`D:\The world conquer\output\signed\my_first_mod.apk`。未签名结果在 `output/unsigned/`。逐次日志和失败记录在 `output/logs/build-*.log/json`，最新结果在 `output/latest-build.json`。未通过校验的 `.pending.apk` 不能作为成功产物。配置或资源改动后，界面要求重新构建。

本地 RSA 2048 测试密钥、随机密码文件位于 `tools/keys/`，排除在 Git 外。密码通过文件传给工具，不打印密码。保留密钥才能继续对同一测试安装做更新。

签名方案实测：v1/v2/v3 均为 true；v4 关闭；minSdk 由真实 Manifest 读取。本版验证 16KB SO 对齐，但未测试 Android 15/16 真机运行。

apksigner 对原样保留的部分 META-INF 元数据提示 JAR/v1 不保护这些条目；完整输出保留在日志。v2/v3 签名验证通过。没有为了清理警告而删除非签名资源。

## 明确选择设备

```powershell
python scripts/install.py --list
python scripts/install.py --inspect --serial 这里填实际设备序列号
python scripts/install.py --apk output/signed/my_first_mod.apk --serial 这里填测试实例序列号 --launch
```

以上“这里填…”必须换成检测得到的值。代码未写死端口或序列号。本次独立实例是 `emulator-5556`，原有实例是 `emulator-5554`，重启或换机器可能变化。

安装器读取 `ro.kernel.qemu` 或 `ro.boot.qemu` 确认模拟器。安装前验证 APK 签名。若设备已安装游戏，默认拒绝更新；只有显式 `--allow-update` 才进一步拉取已安装 APK 并比较证书，不同证书仍然拒绝。没有卸载或清数据命令。

仅对自己新建的测试实例更新：

```powershell
python scripts/install.py --apk output/signed/my_first_mod.apk --serial emulator-5556 --allow-update --launch
python scripts/screenshot.py --serial emulator-5556 --output output/screenshots/check.png
```

本次新建 `WC3-Mod-Test` 实例，原版实例没有被覆盖。本机同时运行两台模拟器及 JADX 时出现过内存不足和测试 VM 掉线。之后关闭本次启动的原实例，将新实例调整为 2 核、2048MB 后重新启动，恢复游戏检查。未修改系统分页文件。

## 自动测试与证据层级

```powershell
python scripts/test.py
python scripts/gui_test.py
python scripts/editor.py --smoke-test
```

第一条运行单元及真实 APK 集成测试；第二条通过真实 Qt 按钮检查保存、加入变更、撤销/重做、恢复原值和视图；第三条只验证启动及截图，不等于业务功能全部通过。

测试覆盖原版哈希、APK 识别、1957 项文件清单、版本不兼容、297 个 BTL 的版本和原样回写、5 个语言表原样回写、world.bin 结构和边界、补丁重复应用、冲突、错误旧值、越界路径、多文本偏移、真实 PNG 替换、图片尺寸错误、APK 构建、输出存在性、签名、两次构建一致性、设备选择。核心操作使用真实本地文件，没有 mock 掉构建和签名。

`output/logs/tests.txt/json` 保存准确测试数量、命令结果与时间。最终核心测试为 14 项全部通过，110.231 秒。GUI 真实控件与 QThread 异步校验也通过，结果在 `gui-test.json`。开发中的 GUI 测试曾因手动轮询未正常驱动 Qt 事件循环而超时，已改为真实 QEventLoop 后重新运行通过。

运行时成功的判据是助手实际读取截图，看到菜单从“征服世界”变成“MOD 征服世界”，而不是仅依 `am start`、进程存在或安装返回 Success。见 `mod-after-start.png`。英文文本、PNG 替换及其他所有可编辑键未逐项做游戏内验证。

还进行了同一测试实例的对照更新：先安装 `mods/baseline/mod.json` 生成的无游戏内容修改重签名 APK，截图 `baseline-main.png` 显示“征服世界”；再以相同测试证书更新回 MOD。此过程保留测试实例的数据，原有官方签名实例没有被覆盖。


## 第三阶段补充（2026-10-23）

前文14项是第一阶段历史结果。当前核心28项全部通过，三组GUI检查通过：`python scripts/gui_test.py`、`python scripts/gui_phase2_test.py`、`python scripts/gui_phase3_test.py`。实际HQ99、资源消费不减、999装备奖章、原版战场生产费用及关闭雷电后恢复证据见[第三阶段](11_ACCOUNT_AND_SAVES.md)。

当前默认配置为 `mods/city_lab/mod.json`，签名APK为 `output/signed/city_lab.apk`。原生补丁仅针对哈希锁定的AArch64库，所有其他ABI、Manifest和DEX保持原样；当前差异共8个条目，逐一进入构建审计。
