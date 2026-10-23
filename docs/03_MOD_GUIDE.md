# 制作下一个 MOD

第二阶段的城市、国家初始资源、单位零成本和普通将领价格操作见 [城市与资源指南](10_PHASE2_CITY_RESOURCES.md)。双击启动脚本默认打开 city_lab 示例；以下 my_first_mod 为第一阶段文本示例。

## 使用界面

```powershell
Set-Location 'D:\The world conquer'
python scripts/editor.py
```

也可双击 `启动编辑器.cmd`。

1. “项目与能力”→“复制 / 导出项目”，保存为 `D:\The world conquer\mods\my_second_mod\mod.json`。它会连同配置引用的 PNG 复制到新项目。
2. 进入“界面文本编辑”，语言选择 `assets/stringtable_cn.ini`，键选择 `text5_main_conquest`。
3. 将新值改为 `MOD2 征服世界`，点击“加入变更”，然后保存。
4. 可以撤销、重做，或“恢复此键原值”来移除补丁。配置变更不会立即写入 APK。
5. “构建与模拟器”→校验差异→构建。成功后会显示签名验证及输出路径。
6. 检测设备，明确选择自己的独立测试实例。仅在确认这是测试实例时勾选允许更新同签名应用。

新建项目得到空 operations；复制示例项目会保留示例中的中英文两项修改。打开另一个配置前应保存当前工作；本版没有未保存工作自动恢复。

## 配置结构

`mods/my_first_mod/mod.json` 是已运行验证的实际例子。`compatibility` 保存完整 APK 哈希、包名和版本，拒绝误用于其他游戏版本。

```json
{
  "type": "text_set",
  "path": "assets/stringtable_cn.ini",
  "expected_sha256": "原始资源的完整SHA-256",
  "key": "text5_main_conquest",
  "expected": "征服世界",
  "value": "MOD2 征服世界"
}
```

以上为字段说明；实际完整哈希请保留示例配置中的值，不要把说明文字作为真实哈希。可以只改 `name`、`version` 和 `value`，不要猜测 expected 或文件哈希。

同一个语言文件可以包含多个不同键的修改，所有偏移都按原版计算并倒序应用。重复修改同一键会报错，不按“后者覆盖前者”处理。

## 替换 PNG

在“资源浏览与 PNG”搜索并选择 `assets/` 内的非付费 `.png`，先导出原图。在图像软件中保留尺寸和颜色模式，编辑后选择“加入 PNG 替换”。工具把你的 PNG 复制到 MOD 的 `assets/` 文件夹，并记录原始 SHA-256。

本版只检查图片格式、尺寸、模式及文件差异；图片是否在某个游戏画面中使用、图集排版是否合适，仍需游戏截图验证。未声称所有 PNG 都已运行验证。

`png_replace` 配置使用 `source` 指向 MOD 文件夹内的相对路径。不允许 `..` 越出项目。替换结果中的文件名必须与原 APK 条目相同，不能任意增加未知资源。

## 命令行流程

```powershell
python scripts/new_mod.py mods/my_second_mod/mod.json --name '我的第二个MOD'
python scripts/validate.py --mod mods/my_second_mod/mod.json
python scripts/build.py --mod mods/my_second_mod/mod.json
python scripts/install.py --list
```

空项目不会产生游戏内容修改。需要先在界面加入文本/图片操作再构建。若要创建演示项目可对一个尚不存在的目标文件使用 `--demo`，不要覆盖已有 MOD。

最终 APK 名称取 MOD 配置所在文件夹名，例如 `output/signed/my_second_mod.apk`。每轮构建都从 `original/` 的原版备份开始，绝不叠加前一轮 APK。
