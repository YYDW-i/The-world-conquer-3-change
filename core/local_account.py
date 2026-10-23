"""仅对同签名测试模拟器应用执行离线 HQ 备份与初始化；不自动开启 root。"""
import datetime
import re
import shlex
import tarfile
import time
import uuid
from pathlib import Path
from core import adb
from core.common import ROOT, sha256, write_json, read_json
from core.profile import HeadquarterSave

PACKAGE = "com.easytech.wc3.chn"
DIRECTORY = "/data/data/" + PACKAGE + "/files"


def initialize(serial, apk):
    apk = Path(apk).resolve()
    report = read_json(ROOT / 'output/latest-build.json')
    if (report.get('status') != 'signed_and_verified' or Path(report.get('signed', '')).resolve() != apk or
            report.get('signed_sha256') != sha256(apk)):
        raise ValueError("只允许使用本工程最近一次已校验的签名构建；请先构建当前项目")
    config = read_json(report['config'])
    if report.get('config_sha256') != sha256(report['config']) or not any(o.get('type') == 'offline_storage' for o in config['operations']):
        raise ValueError("配置已变化或尚未启用离线存储修复；请重新构建")
    info = adb.device_info(serial, PACKAGE)
    if not info['installed'] or not any(info['properties'][k] == '1' for k in ('ro.kernel.qemu', 'ro.boot.qemu')):
        raise ValueError("必须明确选择已安装测试版的模拟器")
    token = uuid.uuid4().hex
    local = ROOT / "output/account-backups" / (datetime.datetime.now().strftime('%Y%m%d-%H%M%S-') + token[:8])
    local.mkdir(parents=True, exist_ok=False)
    installed = local / 'installed.apk'
    adb.adb(serial, 'pull', info['package_paths'][0].removeprefix('package:'), str(installed))
    if adb.certificate(installed) != adb.certificate(apk):
        raise ValueError("测试版签名不匹配，拒绝修改原版账号")
    def root(command):
        return adb.adb(serial, 'shell', 'su -c ' + shlex.quote(command))
    if 'uid=0' not in root('id'):
        raise ValueError("需要用户明确允许的临时 root；工具不会自行开启")
    # 先让游戏走正常暂停保存流程，再停止进程，防止随后旧内存覆盖文件。
    adb.adb(serial, 'shell', 'input', 'keyevent', '3')
    time.sleep(1)
    adb.adb(serial, 'shell', 'am', 'force-stop', PACKAGE)
    remote = '/data/local/tmp/wc3-account-' + token
    root(f'tar -cf {remote}.tar -C {DIRECTORY} .')
    archive = local / 'files-before.tar'
    adb.adb(serial, 'pull', remote + '.tar', str(archive))
    with tarfile.open(archive) as tar:
        matches = [m for m in tar.getmembers() if m.name in ('headquarter.sav', './headquarter.sav') and m.isfile()]
        if len(matches) != 1:
            raise ValueError("尚无 HQ 存档；请先进入 HQ 选择初始将领并正常返回桌面")
        before = tar.extractfile(matches[0]).read()
    save = HeadquarterSave(before)
    after = save.boost()
    target = local / 'headquarter-after.sav'
    target.write_bytes(after)
    owner = root(f'stat -c %u:%g {DIRECTORY}/headquarter.sav').strip()
    if not re.fullmatch(r'\d+:\d+', owner):
        raise ValueError("无法确认存档属主，停止写回")
    adb.adb(serial, 'push', str(target), remote + '.sav')
    staged = DIRECTORY + '/headquarter.phase3-new'
    root(f'cp {remote}.sav {staged}')
    root(f'chown {owner} {staged}')
    root(f'chmod 600 {staged}')
    if root(f'sha256sum {staged}').split()[0] != sha256(after):
        raise ValueError("模拟器暂存文件哈希不符，未替换存档")
    root(f'mv {staged} {DIRECTORY}/headquarter.sav')
    result = {'serial': serial, 'backup': str(archive), 'before_sha256': sha256(before),
              'after_sha256': sha256(after), 'before': save.describe(), 'after': HeadquarterSave(after).describe(),
              'note': '已保留完整原存档备份；未修改付费字段、绑定信息和战局存档。请重新启动游戏。'}
    write_json(local / 'report.json', result)
    return result
