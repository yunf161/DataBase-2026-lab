"""校验本项目可信交付包并在空环境中复现。

默认读取 output/v2.0-week13.zip。--check-only 仅核对清单、内容和 README 命令。
完整验证会执行包内代码，在临时目录建虚拟环境、安装依赖、创建并清理随机测试库。
"""
import argparse
import hashlib
import http.cookiejar
import io
import json
import os
import re
import secrets
import shlex
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

from tools.package import ARCHIVES, ROOT, extract_files, read_archive

PASSWORD = "Campus2026!"
PYTHON = r".\.venv\Scripts\python.exe"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def readme_commands(text, setup):
    """兼容历史的第 4 节及新版包根 README。只允许约定的 5 条命令。"""
    section = re.search(r"(?m)^##\s+(?:\d+\.\s*)?从空环境复现[^\n]*$", text)
    block = section and re.search(r"```powershell\s*\n(.*?)```", text[section.end():], re.S)
    if not block:
        raise ValueError("缺少 README 中的空环境复现步骤")
    commands = [line.strip() for line in block[1].splitlines() if line.strip() and not line.strip().startswith("#")]
    expected = [
        "python -m venv .venv",
        PYTHON + " -m pip install -r requirements-lock.txt",
        PYTHON + ' -m tools.doctor --server "."',
        PYTHON + ' -m tools.' + setup + ' --server "."',
        PYTHON + " -m app --port 5070",
    ]
    if commands != expected:
        raise ValueError("README 空环境复现步骤和包内工具不一致")
    return commands


def package_commands(name, files):
    legacy = "code/tools/setup_database.py" not in files
    setup = "prepare_week7" if legacy else "setup_database"
    checks = []
    if name == ARCHIVES["v2.0"]:
        if not legacy:
            checks.append(("数据库验证", "verify_database", "database"))
        checks.append(("并发验证", "verify_week13" if legacy else "verify_concurrency", "concurrency"))
    required = ["code/app/__main__.py", "code/requirements-lock.txt", "code/tools/doctor.py",
                f"code/tools/{setup}.py", *(f"code/tools/{module}.py" for _, module, _ in checks)]
    for key in required:
        if key not in files:
            raise ValueError("缺少复现文件 " + key)
    text = files["README.md"].decode("utf-8-sig")
    return setup, readme_commands(text, setup), checks


def scrub(text, path):
    text = text.replace(str(path), "<TEMP>").replace(str(path).replace("\\", "\\\\"), "<TEMP>")
    text = re.sub(r"[A-Za-z]:\\Users\\[^\\\s]+", "<USER_HOME>", text)
    return text.replace(PASSWORD, "<DEMO_PASSWORD>")


def tokens(command, code, args):
    words = [word.strip('"') for word in shlex.split(command, posix=False)]
    words[0] = args.python if words[0] == "python" else str(code / ".venv/Scripts/python.exe")
    if "--server" in words:
        words[words.index("--server") + 1] = args.server
    return words


def run_step(name, command, code, env, args, steps, database=None, initial_doctor=False):
    words = tokens(command, code, args)
    notes = []
    if words[0] == args.python:
        notes.append("使用指定的 Python 解释器")
    if "--server" in words:
        notes.append("--server 使用 " + args.server)
    if database:
        words.extend(["--database", database])
        notes.append("指定随机测试库 " + database)
    started = time.monotonic()
    completed = subprocess.run(words, cwd=code, env=env, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
    output = scrub((completed.stdout + completed.stderr).strip(), code.parent.parent)
    ok = completed.returncode == 0
    if initial_doctor:
        failures = [line for line in output.splitlines() if line.startswith("[失败]")]
        ok = (completed.returncode == 1 and any("settings.json" in line for line in failures)
              and all("settings.json" in line or "开发库" in line for line in failures))
    step = {"step": name, "readme_command": command, "replacements": notes, "exit_code": completed.returncode,
            "seconds": round(time.monotonic() - started, 1), "output_tail": output.splitlines()[-30:], "ok": ok}
    steps.append(step)
    print(("通过" if ok else "失败") + "：" + name, flush=True)
    if not ok:
        raise RuntimeError(name + "未通过，请查看运行记录")
    return step


def http_json(opener, url, body=None, token=None):
    request = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode("utf-8"),
                                     method="GET" if body is None else "POST")
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("X-CSRF-Token", token)
    try:
        with opener.open(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def login_check(port, process):
    base = f"http://127.0.0.1:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                         urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline and process.poll() is None:
        try:
            status, payload = http_json(opener, base + "/api/auth/session")
            if status == 200:
                break
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(0.5)
    else:
        raise RuntimeError("临时应用未正常启动")
    status, payload = http_json(opener, base + "/api/auth/login",
                                {"username": "admin", "password": PASSWORD}, payload["data"]["csrf_token"])
    role = (payload.get("data") or {}).get("user", {}).get("role")
    products_status, products = http_json(opener, base + "/api/products?page_size=5")
    return {"url": base, "started": True, "login_status": status, "role": role, "products_status": products_status,
            "products_total": (products.get("data") or {}).get("total"),
            "ok": status == 200 and role == "ADMIN" and products_status == 200}


def cleanup_database(setup, code, env, server, database):
    # 模块名仅来自 package_commands 的两种固定值。数据库和实例均按独立参数传递。
    script = f"""import sys
from contextlib import closing
from tools.{setup} import administrative_connection, drop_owned_database
server, name = sys.argv[1:]
drop_owned_database(server, name)
with closing(administrative_connection(server)) as conn:
    if conn.execute("SELECT DB_ID(?);", name).fetchone()[0] is not None:
        sys.exit("测试库清理未完成")
"""
    dropped = subprocess.run([str(code / ".venv/Scripts/python.exe"), "-c", script, server, database],
                             cwd=code, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if dropped.returncode:
        raise RuntimeError(dropped.stderr.strip() or "无法清理测试库")


def reproduce(args, name, files, setup, commands, checks):
    venv, install, doctor, prepare, start = commands
    database = "CampusStoreDB_W7_Test_" + secrets.token_hex(6)
    port = free_port()
    env = {**os.environ, "PYTHONUTF8": "1"}
    for key in ("CAMPUS_SETTINGS", "CAMPUS_DB_SERVER", "CAMPUS_DB_DATABASE", "CAMPUS_DB_DRIVER", "CAMPUS_SECRET_KEY",
                "CAMPUS_TEST_SERVER", "VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)
    version = subprocess.run([args.python, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    steps, first_doctor, second_doctor = [], {}, {}
    process = None
    created = False
    temporary = tempfile.TemporaryDirectory(prefix="campus-smoke-")
    work = Path(temporary.name)
    code = work / name / "code"
    try:
        extract_files(code.parent, files)
        run_step("1 建虚拟环境", venv, code, env, args, steps)
        run_step("2 安装依赖", install, code, env, args, steps)
        first_doctor = run_step("3 建库前预检", doctor, code, env, args, steps, initial_doctor=True)
        run_step("4 准备数据库", prepare, code, env, args, steps, database=database)
        created = True
        second_doctor = run_step("5 建库后预检", doctor, code, env, args, steps)
        process = subprocess.Popen(tokens(start.replace("5070", str(port)), code, args), cwd=code, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        login = login_check(port, process)
        steps.append({"step": "6 启动并用 admin 登录", "readme_command": start,
                      "replacements": [f"端口 5070 → {port}"], "ok": login["ok"], "detail": login})
        if not login["ok"]:
            raise RuntimeError("管理员登录或商品查询未通过")
        print("通过：6 启动并用 admin 登录", flush=True)
        for index, (title, module, folder) in enumerate(checks, 7):
            command = f'{PYTHON} -m tools.{module} --server "." --output output/{folder}'
            step = run_step(f"{index} {title}", command, code, env, args, steps)
            summary = json.loads((code / "output" / folder / "summary.json").read_text(encoding="utf-8-sig"))
            step["ok"] = summary.get("passed") is True and summary.get("test_database_cleaned") is True
            if not step["ok"]:
                raise RuntimeError(title + "或测试库清理未通过")
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
        steps.append({"step": "执行中止", "ok": False, "detail": scrub(str(error), work)})
    finally:
        cleanup = {"database": database, "database_dropped": None, "temp_directory_removed": False}
        if process is not None:
            try:
                process.terminate()
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        if created:
            try:
                cleanup_database(setup, code, env, args.server, database)
                cleanup["database_dropped"] = True
            except (OSError, RuntimeError) as error:
                cleanup.update(database_dropped=False, database_error=scrub(str(error), work))
        try:
            temporary.cleanup()
            cleanup["temp_directory_removed"] = not work.exists()
        except OSError as error:
            cleanup["temp_error"] = scrub(str(error), work)
        steps.append({"step": f"{len(steps)+1} 清理",
                      "ok": cleanup["database_dropped"] is not False and cleanup["temp_directory_removed"],
                      "detail": cleanup})
        print("清理：" + json.dumps(cleanup, ensure_ascii=False), flush=True)
    return {
        "run_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "interpreter": version, "server": args.server, "database": database, "port": port,
        "doctor_before_prepare_failed_items": [line for line in first_doctor.get("output_tail", [])
                                              if line.startswith("[失败]")],
        "doctor_after_prepare_passed_checks": sum(line.startswith("[通过]") for line in second_doctor.get("output_tail", [])),
        "steps": steps, "passed": all(step["ok"] for step in steps),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, default=ROOT / "output" / (ARCHIVES["v2.0"] + ".zip"))
    parser.add_argument("--server", default=".")
    parser.add_argument("--python", default=getattr(sys, "_base_executable", sys.executable),
                        help="用来创建虚拟环境的真实 Python 解释器")
    parser.add_argument("--output", type=Path, default=ROOT / "output/package-smoke.json")
    parser.add_argument("--check-only", action="store_true", help="只校验 ZIP 和复现命令，不解压、不安装依赖、不访问数据库")
    args = parser.parse_args()
    try:
        data = args.zip.read_bytes()
        name, files = read_archive(io.BytesIO(data))
        setup, commands, checks = package_commands(name, files)
        print(f"包内校验通过，{name} 共 {len(files)-1} 个文件（不含校验清单）", flush=True)
        if args.check_only:
            return 0
        if args.output.exists() or args.output.is_symlink():
            parser.error("验证记录已存在，请用 --output 指定新的文件")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        result = reproduce(args, name, files, setup, commands, checks)
        result["package"] = {"file": args.zip.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.error(str(error))
    print("结果：" + ("全部通过" if result["passed"] else "有失败项") + "，已写入 " + str(args.output))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
