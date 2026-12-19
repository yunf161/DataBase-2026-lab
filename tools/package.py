"""从仓库生成可独立复现的 v2.0 包。--version v1.0 仅复制并核验历史原包。

默认写入 output/。新包和同名展开目录都必须尚不存在，历史提交始终保留。
"""
import argparse
import hashlib
import json
import posixpath
import re
import shutil
import zipfile
from pathlib import Path
from urllib.parse import unquote

try:
    from ntpath import isreserved
except ImportError:  # Python 3.10–3.12
    from pathlib import PureWindowsPath

    def isreserved(name):
        return PureWindowsPath(name).is_reserved()

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = {"v1.0": "v1.0-final", "v2.0": "v2.0-week13"}
MANIFEST = "SHA256SUMS.json"
PHASE3 = "coursework/phase3"
TREE_TARGETS = {
    "app": "code/app",
    "database": "code/database",
    "tests": "code/tests",
    "tools": "code/tools",
    "docs": "docs",
    "coursework": "coursework",
}
CODE_FILES = ("requirements.txt", "requirements-dev.txt", "requirements-lock.txt", "pytest.ini")
EXCLUDE = {
    "instance", "output", "archive", "archives", "submissions", "node_modules", "__pycache__",
    "settings.json", "credentials.json", "secrets.json", "local_settings.py", "desktop.ini",
}
TEXT = {
    ".md", ".txt", ".json", ".jsonl", ".xml", ".csv", ".svg", ".drawio", ".sql", ".py", ".ps1",
    ".cjs", ".ini", ".html", ".css", ".js",
}
INCLUDE = TEXT | {".png", ".jpg", ".jpeg", ".pdf", ".docx", ".pptx"}
SEP = r"(?:\\\\|\\|/)"
REPO_PATH = re.compile(r"[A-Za-z]:" + SEP + "class" + SEP + "grade3" + SEP + "database" + SEP + "repos", re.I)
HOME_PATH = re.compile(r"[A-Za-z]:" + SEP + r"Users" + SEP + r"[^\\/\s\"'<>|:*?,;)\]]+", re.I)
LINK = re.compile(r"(!?\[[^\]\n]*\]\()([^)\s]+)((?:\s+\"[^\"]*\")?\))")
EXTERNAL = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|#|<)")
QUICKSTART = r"""# 校园小卖部进销存系统 v2.0

解压后，以本文件所在目录为起点，打开 PowerShell 并执行 `cd code`。
下文的运行命令均以 `code/` 为工作目录。需要 Python 3.10 或更高版本、
SQL Server、ODBC Driver for SQL Server 和有权创建实验数据库的 Windows 账号。

## 从空环境复现

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m tools.doctor --server "."
.\.venv\Scripts\python.exe -m tools.setup_database --server "."
.\.venv\Scripts\python.exe -m app --port 5070
```

默认实例使用 `"."`。如果使用 Express，请把两条 `--server` 参数改为 `".\SQLEXPRESS"`。
首次预检可能提示缺少开发库和 `instance/settings.json`，建库后再次运行预检即可。
如果开发库已存在，建库时可以添加 `--database CampusStoreDB_W7_Group2` 指定另一个新名称。
在浏览器访问 [本机应用](http://127.0.0.1:5070)，用 `admin`、`staff`、`customer`
或 `customer2` 登录。课程演示密码为 `Campus2026!`，仅限本地实验。

## 验证数据库与并发

在 `code/` 中另开一个 PowerShell 窗口。验证程序使用独立测试库，运行记录保存在 `code/output/`。

```powershell
.\.venv\Scripts\python.exe -m tools.verify_database --server "." --output output/database
.\.venv\Scripts\python.exe -m tools.verify_concurrency --server "." --output output/concurrency
```

[工程说明](docs/project.md)和[第三阶段验收说明](coursework/phase3/README.md)保留了仓库中的操作背景。
在交付包中，源码目录为 `code/`，第三阶段的[报告](report/)、[实验结果](results/)和
[AI 使用记录](ai_log/)均位于包根目录。`SHA256SUMS.json` 列出除清单本身以外的全部文件。

---

"""


def skipped(path):
    parts = tuple(part.lower() for part in path.parts)
    return (
        # v2.0 只收录第 1–13 周，避免把第四阶段材料或缺少对应程序的测试混进旧版。
        parts[:2] in {("coursework", "phase4"), ("tests", "analytics")}
        or any(part.startswith((".", "~$")) or part in EXCLUDE for part in parts)
        or ".local." in parts[-1]
        or path.suffix.lower() not in INCLUDE
    )


def collect():
    """仅收录声明的源码与课程资料树。旧提交、运行输出和本机配置均不参与打包。"""
    mapping = {"README.md": "docs/project.md", **{name: "code/" + name for name in CODE_FILES}}
    for folder, target in TREE_TARGETS.items():
        source = ROOT / folder
        if not source.is_dir():
            raise ValueError("缺少目录 " + folder)
        for path in sorted(source.rglob("*")):
            relative = path.relative_to(ROOT)
            if skipped(relative) or not path.is_file():
                continue
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("不收录链接文件 " + str(relative))
            suffix = path.relative_to(source).as_posix()
            if folder == "coursework" and suffix.startswith(("phase3/results/", "phase3/report/", "phase3/ai_log/")):
                location = suffix.removeprefix("phase3/")
            else:
                location = target + "/" + suffix
            mapping[relative.as_posix()] = location
    for needed in ("README.md", PHASE3 + "/README.md", "tools/setup_database.py", *CODE_FILES):
        if needed not in mapping or not (ROOT / needed).is_file():
            raise ValueError("缺少文件 " + needed)
    if len({name.casefold() for name in mapping.values()}) != len(mapping):
        raise ValueError("包内目标路径重复，请检查 docs/project.md 等文件")
    return mapping


def sanitize(text):
    for path in (str(ROOT).replace("\\", "\\\\"), ROOT.as_posix(), str(ROOT)):
        text = text.replace(path, "<REPO_ROOT>")
    return HOME_PATH.sub("<USER_HOME>", REPO_PATH.sub("<REPO_ROOT>", text))


def links_and_directories(mapping):
    """目录和文件分别映射，避免 phase3 的子目录提升后指错上级。"""
    targets = dict(mapping)
    targets.update(TREE_TARGETS)
    for source, target in mapping.items():
        while "/" in source and "/" in target:
            source, target = posixpath.dirname(source), posixpath.dirname(target)
            targets.setdefault(source, target)
    targets[PHASE3] = PHASE3
    targets["."] = "."
    return targets


def rewrite_links(text, source, destination, targets, dropped):
    def replace(match):
        opener, href, closer = match.groups()
        if EXTERNAL.match(href):
            return match.group(0)
        path, sep, fragment = unquote(href).partition("#")
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
        if resolved not in targets:
            dropped.add((source, href))
            return opener[:-2].lstrip("!")[1:] + "（包内未收录）"
        link = posixpath.relpath(targets[resolved], posixpath.dirname(destination))
        if path.endswith("/"):
            link += "/"
        return opener + link.replace(" ", "%20") + sep + fragment + closer

    lines, fenced = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            lines.append(line)
        else:
            lines.append(line if fenced else LINK.sub(replace, line))
    return "\n".join(lines)


def build():
    mapping = collect()
    targets = links_and_directories(mapping)
    files, dropped = {}, set()
    for source, destination in mapping.items():
        data = (ROOT / source).read_bytes()
        ext = Path(source).suffix.lower()
        if ext == ".md" or (ext in TEXT and not destination.startswith("code/")):
            text = sanitize(data.decode("utf-8"))
            if ext == ".md":
                if source == PHASE3 + "/README.md":
                    appendix = rewrite_links(text.lstrip("\ufeff"), source, "README.md", targets, dropped)
                    files["README.md"] = (QUICKSTART + appendix).encode("utf-8")
                text = rewrite_links(text, source, destination, targets, dropped)
            data = text.encode("utf-8")
        files[destination] = data
    check_links(files)
    sums = {key: hashlib.sha256(data).hexdigest() for key, data in sorted(files.items())}
    files[MANIFEST] = (json.dumps(sums, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return files, dropped


def check_links(files):
    locations = set(files)
    for filename in files:
        base = posixpath.dirname(filename)
        while base:
            locations.add(base)
            base = posixpath.dirname(base)
    locations.add(".")
    for name, content in files.items():
        if not name.lower().endswith(".md"):
            continue
        fenced = False
        for number, line in enumerate(content.decode("utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                fenced = not fenced
                continue
            if fenced:
                continue
            for match in LINK.finditer(line):
                href = match.group(2)
                if EXTERNAL.match(href):
                    continue
                resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(href).partition("#")[0]))
                if resolved not in locations:
                    raise ValueError(f"失效链接 {name}:{number} → {href}")


def read_archive(archive):
    """先校验路径、文件集合和每份内容的 SHA-256，再把同一份内容交给解压和复现流程。"""
    files, seen = {}, set()
    root = None
    with zipfile.ZipFile(archive) as bundle:
        for entry in bundle.infolist():
            name = entry.filename
            parts = name.rstrip("/").split("/")
            if (parts[0] not in ARCHIVES.values() or (root and root != parts[0])
                    or "\\" in name or ":" in name
                    or any(p in {"", ".", ".."} or p.endswith((" ", ".")) or isreserved(p)
                           for p in parts)):
                raise ValueError("不允许的包内路径 " + name)
            root = parts[0]
            if entry.is_dir():
                continue
            key = "/".join(parts[1:])
            if not key or key.casefold() in seen or key.lower().endswith(".zip"):
                raise ValueError("包内路径重复或无效 " + name)
            seen.add(key.casefold())
            files[key] = bundle.read(entry)
    if MANIFEST not in files or "README.md" not in files:
        raise ValueError("缺少校验清单或包内 README")
    sums = json.loads(files[MANIFEST].decode("utf-8-sig"))
    if not isinstance(sums, dict) or set(sums) != set(files) - {MANIFEST}:
        raise ValueError("包内文件与清单不一致")
    for name, expected in sums.items():
        if hashlib.sha256(files[name]).hexdigest() != expected:
            raise ValueError("校验失败 " + name)
    return root, files


def extract_files(output, files):
    """只向本次新建的目录写入，拒绝重用旧目录。"""
    output.mkdir(parents=True, exist_ok=False)
    for relative, data in files.items():
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)
        if destination.read_bytes() != data:
            raise ValueError("解压后内容不一致 " + relative)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=ROOT / "output")
    parser.add_argument("--version", choices=ARCHIVES, default="v2.0")
    args = parser.parse_args()
    name = ARCHIVES[args.version]
    root = args.output_root.resolve()
    output, archive = root / name, root / (name + ".zip")
    if any(path.exists() or path.is_symlink() for path in (output, archive)):
        parser.error("目标已存在，请用 --output-root 指定新的目录")
    try:
        if args.version == "v1.0":
            original = ROOT / "submissions" / archive.name
            historical_name, files = read_archive(original)
            if historical_name != name:
                raise ValueError("历史压缩包版本不正确")
            root.mkdir(parents=True, exist_ok=True)
            with original.open("rb") as source, archive.open("xb") as dest:
                shutil.copyfileobj(source, dest)
        else:
            files, dropped = build()
            for source, target in sorted(dropped):
                print("包外链接改为纯文本：" + source + " → " + target)
            root.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as bundle:
                for relative in sorted(files):
                    bundle.writestr(name + "/" + relative, files[relative])
        if read_archive(archive) != (name, files):
            raise ValueError("压缩包与打包内容不一致")
        extract_files(output, files)
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        parser.error(str(error))
    print(f"交付包校验通过，共 {len(files)-1} 个文件（不含校验清单）")
    print(f"目录 {output}\n压缩包 {archive}（{archive.stat().st_size} 字节）")


if __name__ == "__main__":
    main()
