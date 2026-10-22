"""assets 最小差异重打包。Manifest、DEX、SO 和未知资源保持原内容。"""
from pathlib import Path
import copy
import re
import secrets
import zipfile
from core.common import ROOT, sha256, run, write_json
from core.apk import verify_original, check_zip, manifest
from core.environment import command
from core.mods import apply_config


def signature_entry(name):
    return bool(re.fullmatch(r"META-INF/[^/]+\.(?:MF|SF|RSA|DSA|EC)", name, re.IGNORECASE))


def diff_apks(original, output, expected):
    with zipfile.ZipFile(original) as a, zipfile.ZipFile(output) as b:
        check_zip(b)
        an, bn = set(a.namelist()), set(b.namelist())
        removed, added = sorted(an - bn), sorted(bn - an)
        all_changed = sorted(n for n in an & bn if a.read(n) != b.read(n))
        changed = [n for n in all_changed if not signature_entry(n)]
        if changed != sorted(expected) or any(not signature_entry(n) for n in removed + added):
            raise ValueError(f"APK 出现计划外差异：changed={changed}, removed={removed}, added={added}")
        for name, raw in expected.items():
            if b.read(name) != raw:
                raise ValueError("构建内容与补丁不符")
        return {"changed_entries": changed, "changed_signature_entries": [n for n in all_changed if signature_entry(n)],
                "removed_signature_entries": removed, "added_signature_entries": added,
            "all_other_entry_contents_identical": True}


def ensure_key(log):
    directory = ROOT / "tools/keys"
    directory.mkdir(parents=True, exist_ok=True)
    keystore, password = directory / "local-test.p12", directory / "password.txt"
    if keystore.exists() and not password.exists():
        raise ValueError("测试密钥存在但密码文件丢失，拒绝覆盖")
    if not keystore.exists():
        if not password.exists():
            password.write_text(secrets.token_urlsafe(32), encoding="ascii")
        run(command("keytool") + ["-genkeypair", "-keystore", keystore, "-storetype", "PKCS12", "-alias", "wc3-local-test",
                                  "-keyalg", "RSA", "-keysize", "2048", "-validity", "3650", "-storepass:file", password,
                                  "-dname", "CN=WC3 Local Personal Test, OU=Offline, O=Personal, C=CN"], log=log)
    return keystore, password


def sign(aligned, output, min_sdk, log):
    keystore, password = ensure_key(log)
    run(command("apksigner") + ["sign", "--ks", keystore, "--ks-pass", "file:" + str(password),
                               "--ks-key-alias", "wc3-local-test", "--min-sdk-version", str(min_sdk),
                               "--v1-signing-enabled", "true", "--v2-signing-enabled", "true",
                               "--v3-signing-enabled", "true", "--v4-signing-enabled", "false", "--out", output, aligned], log=log)
    return run(command("apksigner") + ["verify", "--verbose", "--print-certs", output], log=log)


def build(config_path, unsigned_only=False):
    import datetime
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    log = ROOT / f"output/logs/build-{stamp}.log"
    report_path = ROOT / f"output/logs/build-{stamp}.json"
    result = {"config": str(Path(config_path).resolve()), "status": "failed", "log": str(log)}
    try:
        config, patches, details = apply_config(config_path)
        result["config_sha256"] = sha256(config_path)
        lock = verify_original()
        slug = Path(config_path).resolve().parent.name
        slug = re.sub(r"[^A-Za-z0-9_-]", "_", slug) or "mod"
        unsigned = ROOT / f"output/unsigned/{slug}-unsigned.apk"
        aligned = ROOT / f"output/unsigned/{slug}-aligned.apk"
        signed = ROOT / f"output/signed/{slug}.apk"
        pending = signed.with_name(signed.stem + ".pending.apk")
        unsigned.parent.mkdir(parents=True, exist_ok=True)
        signed.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(lock["backup"]) as source, zipfile.ZipFile(unsigned, "w", allowZip64=True) as target:
            target.comment = source.comment
            for item in source.infolist():
                if signature_entry(item.filename):
                    continue
                info = copy.copy(item)
                target.writestr(info, patches.get(item.filename, source.read(item)))
        differences = diff_apks(lock["backup"], unsigned, patches)
        result.update(unsigned=str(unsigned), unsigned_sha256=sha256(unsigned), modifications=details, differences=differences,
                      original_sha256=lock["sha256"])
        if unsigned_only:
            result["status"] = "unsigned_only"
        else:
            run(command("zipalign") + ["-P", "16", "-f", "4", unsigned, aligned], log=log)
            run(command("zipalign") + ["-P", "16", "-c", "4", aligned], log=log)
            info = manifest(lock["backup"])
            verification = sign(aligned, pending, info["min_sdk"], log)
            differences = diff_apks(lock["backup"], pending, patches)
            if manifest(pending)["package"] != info["package"]:
                raise ValueError("构建后包名变化")
            pending.replace(signed)
            result.update(status="signed_and_verified", signed=str(signed), signed_sha256=sha256(signed),
                          signature_verification=verification, differences=differences)
        verify_original()
        write_json(ROOT / "output/latest-build.json", result)
        return result
    except Exception as error:
        result["error"] = str(error)
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as stream:
            stream.write(str(error) + "\n")
        raise
    finally:
        write_json(report_path, result)
        write_json(ROOT / "output/latest-build.json", result)
