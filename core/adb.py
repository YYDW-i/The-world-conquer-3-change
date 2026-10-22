"""明确设备选择、同签名更新；不提供卸载或清数据功能。"""
from pathlib import Path
import re
import subprocess
from core.common import ROOT, run, write_json
from core.environment import command
from core.apk import manifest


def devices():
    output = run(command("adb") + ["devices", "-l"], timeout=30)
    return parse_devices(output)


def parse_devices(output):
    result = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] in {"device", "offline", "unauthorized"}:
            result.append({"serial": parts[0], "state": parts[1], "description": " ".join(parts[2:])})
    return result


def choose_device(items, serial):
    if not serial:
        raise ValueError("必须通过 --serial 或界面明确选择测试设备")
    matches = [x for x in items if x["serial"] == serial and x["state"] == "device"]
    if len(matches) != 1:
        raise ValueError("指定设备不存在、未授权或离线")
    return matches[0]


def adb(serial, *args, timeout=120, log=None):
    return run(command("adb") + ["-s", serial, *args], timeout=timeout, log=log)


def device_info(serial, package):
    choose_device(devices(), serial)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+", package):
        raise ValueError("Android 包名格式不合法")
    properties = {}
    for key in ["ro.build.version.release", "ro.build.version.sdk", "ro.product.cpu.abilist", "ro.kernel.qemu", "ro.boot.qemu", "ro.product.manufacturer", "ro.product.model"]:
        properties[key] = adb(serial, "shell", "getprop", key).strip()
    listed = adb(serial, "shell", "pm", "list", "packages", package).splitlines()
    installed = adb(serial, "shell", "pm", "path", package).strip() if "package:" + package in listed else ""
    return {"serial": serial, "properties": properties, "package_paths": installed.splitlines(), "installed": installed.startswith("package:")}


def certificate(path):
    output = run(command("apksigner") + ["verify", "--print-certs", path])
    values = re.findall(r"Signer #\d+ certificate SHA-256 digest: ([0-9a-f]+)", output)
    if not values:
        raise ValueError("无法读取 APK 签名证书")
    return values


def screenshot(serial, path):
    choose_device(devices(), serial)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(command("adb") + ["-s", serial, "exec-out", "screencap", "-p"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode or not result.stdout.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("截图失败：" + result.stderr.decode("utf-8", errors="replace"))
    from core.mods import png_info
    png_info(result.stdout)
    path.write_bytes(result.stdout)
    return str(path)


def install(path, serial, allow_update=False):
    """仅在显式选择、模拟器属性和证书检查通过后调用 adb install。"""
    path = Path(path).resolve()
    info = manifest(path)
    cert = certificate(path)
    device = device_info(serial, info["package"])
    if not any(device["properties"][key] == "1" for key in ("ro.kernel.qemu", "ro.boot.qemu")):
        raise ValueError("设备未确认是模拟器，拒绝自动安装")
    if device["installed"]:
        if not allow_update:
            raise ValueError("已安装游戏。请先确认这是独立测试实例，再用 --allow-update；绝不自动卸载")
        installed = ROOT / "workspace/analysis" / (re.sub(r"[^A-Za-z0-9_-]", "_", serial) + "-installed.apk")
        installed_path = device["package_paths"][0].removeprefix("package:")
        adb(serial, "pull", installed_path, str(installed))
        if certificate(installed) != cert:
            raise ValueError("签名冲突：不能覆盖原版。请使用空白测试实例；本工具不会卸载或清除存档")
    output = adb(serial, "install", *( ["-r"] if device["installed"] else []), str(path), timeout=180)
    if "Success" not in output:
        raise RuntimeError("ADB 未返回安装成功：" + output)
    result = {"status": "installed", "serial": serial, "apk": str(path), "package": info["package"],
              "device": device, "output": output, "runtime_verified": False}
    write_json(ROOT / "output/logs/latest-install.json", result)
    return result


def launch_and_collect(path, serial, label="test"):
    choose_device(devices(), serial)
    info = manifest(path)
    label = re.sub(r"[^A-Za-z0-9_-]", "_", label)
    start = adb(serial, "shell", "am", "start", "-W", "-n", info["package"] + "/" + info["launcher"])
    pid = adb(serial, "shell", "pidof", info["package"]).strip()
    # 当前日志只取最近部分；不执行 logcat -c。
    logs = adb(serial, "logcat", "-d", "-t", "600", timeout=45)
    log_path = ROOT / f"output/logs/{label}-logcat.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(logs, encoding="utf-8")
    image = screenshot(serial, ROOT / f"output/screenshots/{label}.png")
    result = {"serial": serial, "start_output": start, "pid_at_capture": pid, "screenshot": image,
              "logcat": str(log_path), "runtime_verified": False,
              "note": "启动/进程存在不等于修改已生效；须检查截图及游戏界面"}
    write_json(ROOT / f"output/logs/{label}-runtime.json", result)
    return result
