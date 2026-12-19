"""用 Git 暂存区构建完整学期包，保留仓库相对路径。--verify 可独立检查现成 ZIP。"""

import argparse
import hashlib
import io
import json
import re
import stat
import subprocess
import zipfile
from pathlib import Path

from .package import MANIFEST, ROOT, isreserved

PREFIX = "v3.0-week17/"
REQUIRED = {
    "README.md",
    "requirements-lock.txt",
    "requirements-forecast.txt",
    "app/__main__.py",
    "tools/setup_database.py",
    "tools/package_v3.py",
    "docs/user-manual.md",
    "submissions/README.md",
    "database/procedures/procedure.sql",
    "database/functions/function.sql",
    "database/triggers/trigger.sql",
    "database/queries/window_query.sql",
    "database/queries/recursive_query.sql",
    "database/transactions/order_transaction.sql",
    "database/transactions/restock_transaction.sql",
    "database/transactions/forecast_restock.sql",
    "analytics/nl2sql/generate_sql.py",
    "analytics/sales/feature_dataset.sql",
    "analytics/forecast/train_predict.py",
    "analytics/restock/run.py",
    "coursework/phase4/results/nl2sql-selected/comparison.html",
    "coursework/phase4/results/week15/train.csv",
    "coursework/phase4/results/week15/test.csv",
    "coursework/phase4/results/week16/prediction_result.csv",
    "analytics/restock/demo.py",
    "analytics/restock/check_restock.sql",
    "tests/analytics/verify_restock.py",
    "coursework/phase4/results/week17/feedback.csv",
    "coursework/phase4/results/week17/receipts.csv",
    "coursework/phase4/results/week17/prediction_run.csv",
    "coursework/phase4/results/week17/verification.json",
    "coursework/phase4/results/week17/demo.html",
    "coursework/phase4/report/学期项目总结.md",
    "coursework/phase4/report/个人课程总结模板.md",
    "coursework/phase4/report/小组分工.md",
    "coursework/phase4/report/week17.md",
    "coursework/phase4/ai_log/week17.md",
    *(f"coursework/phase{i}/README.md" for i in range(1, 5)),
    *(
        f"tests/concurrency/{kind}_{side}.sql"
        for kind in ("wait", "dirty", "repeat", "deadlock")
        for side in ("a", "b")
    ),
}
PRIVATE = {
    "instance",
    "output",
    "venv",
    "node_modules",
    "__pycache__",
    "desktop.ini",
    "thumbs.db",
    "settings.json",
    "local_settings.py",
    "nl2sql-key.txt",
    "credentials",
    "secrets",
    "id_rsa",
    "id_ed25519",
}
SECRET = re.compile(
    rb"sk-[a-z0-9_-]{15,}|gh[pousr]_[a-z0-9]{18,}|github_pat_[a-z0-9_]{18,}|"
    rb"-----BEGIN [A-Z ]*PRIVATE KEY|Bearer\s+[a-z0-9_.-]{15,}|"
    rb"""(?:api[_-]?key|secret[_-]?key|access[_-]?token|password)['"]?\s*[:=]\s*['"][a-z0-9_/-]{16,}""",
    re.I,
)


def allowed(name):
    parts = name.casefold().split("/")
    if any(
        not p
        or p in (".", "..")
        or p.endswith((" ", "."))
        or isreserved(p)
        or re.search(r'[\\:*?"<>|\x00-\x1f]', p)
        for p in parts
    ):
        raise ValueError("不安全的路径 " + name)
    if name in {".gitignore", ".gitattributes"}:
        return True
    return not (
        any(p.startswith((".", "~$")) or p in PRIVATE for p in parts)
        or parts[-1].startswith(("credentials.", "secrets.", "api_key.", "api-key."))
        or ".local." in parts[-1]
        or parts[-1].endswith(
            ("~", ".key", ".pem", ".pfx", ".p12", ".env", ".pyc", ".tmp", ".bak", ".log")
        )
    )


def indexed_files():
    """直接读取索引对应的 blob，避免本地换行转换、未暂存的密钥和符号链接。"""
    git = ["git", "--no-optional-locks", "-c", f"safe.directory={ROOT.as_posix()}"]
    listing = subprocess.check_output([*git, "ls-files", "--stage", "-z"], cwd=ROOT)
    objects = {}
    for record in listing.split(b"\0")[:-1]:
        entry, path = record.split(b"\t", 1)
        mode, oid, stage = entry.split()
        name = path.decode()
        if stage != b"0" or mode not in (b"100644", b"100755"):
            raise ValueError("存在未合并文件或非普通文件 " + name)
        if allowed(name):
            objects[name] = oid
    output = subprocess.check_output(
        [*git, "cat-file", "--batch"], cwd=ROOT, input=b"\n".join(objects.values()) + b"\n"
    )
    stream = io.BytesIO(output)
    for name, oid in objects.items():
        actual, kind, size = stream.readline().split()
        data = stream.read(int(size))
        if actual != oid or kind != b"blob" or stream.read(1) != b"\n":
            raise ValueError("无法读取 Git 对象 " + name)
        yield name, data


def checksum(name, data):
    if not data.startswith((b"PK\x03\x04", b"\x89PNG\r\n\x1a\n")) and SECRET.search(data):
        raise ValueError("检测到疑似凭据，已停止打包 " + name)
    return hashlib.sha256(data).hexdigest()


def verify(source):
    sums, seen = {}, set()
    with zipfile.ZipFile(source) as archive:
        for entry in archive.infolist():
            name = entry.filename.removeprefix(PREFIX)
            if (
                not entry.filename.startswith(PREFIX)
                or not allowed(name)
                or name.casefold() in seen
                or stat.S_ISLNK(entry.external_attr >> 16)
            ):
                raise ValueError("非法或重复条目 " + entry.filename)
            seen.add(name.casefold())
            if name != MANIFEST:
                sums[name] = checksum(name, archive.read(entry))
        missing = REQUIRED - sums.keys()
        if missing:
            raise ValueError("缺少交付文件 " + ", ".join(sorted(missing)))
        if "submissions/README.md" in sums:
            index = archive.read(PREFIX + "submissions/README.md").decode("utf-8")
            for path, digest in re.findall(r"\]\(([^)]+\.zip)\).*?([a-f0-9]{64})", index):
                if sums.get("submissions/" + path) != digest:
                    raise ValueError("历史包缺失或摘要不符 " + path)
        if (
            PREFIX + MANIFEST not in archive.namelist()
            or json.loads(archive.read(PREFIX + MANIFEST)) != sums
        ):
            raise ValueError("文件或 SHA-256 与清单不一致")
    return sums


def build(destination):
    buffer = io.BytesIO()
    sums = {}
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in indexed_files():
            sums[name] = checksum(name, data)
            archive.writestr(zipfile.ZipInfo(PREFIX + name), data, compress_type=zipfile.ZIP_DEFLATED)
        manifest = json.dumps(sums, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        archive.writestr(
            zipfile.ZipInfo(PREFIX + MANIFEST), manifest, compress_type=zipfile.ZIP_DEFLATED
        )
    verify(buffer)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if verify(destination) != sums:
            raise FileExistsError("保留原包，请另选 --output 路径")
    else:
        with destination.open("xb") as stream:
            stream.write(buffer.getbuffer())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--output", type=Path, default=ROOT / "output/v3.0-week17.zip")
    group.add_argument("--verify", type=Path)
    args = parser.parse_args()
    path = args.verify or args.output
    try:
        if not args.verify:
            build(path)
        print(f"校验通过，共 {len(verify(path))} 个文件（不含清单）。{path}")
        print("ZIP SHA-256", hashlib.sha256(path.read_bytes()).hexdigest())
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
