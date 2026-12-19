"""构造 90 天小卖部数据，用真实数据库事务验证后导出。可保留独立实验库供后续周次使用。"""

import argparse
import secrets
from contextlib import closing
from pathlib import Path

import pyodbc

from tools.setup_database import administrative_connection, drop_owned_database, provision_database
from .export import bundle
from .history import load

DATABASE = "CampusStoreDB_W7_Week15"


def export_files(output, files):
    output.mkdir(parents=True, exist_ok=True)
    for filename, data in files.items():
        target = output / filename
        if target.exists() and target.read_bytes() != data:
            raise FileExistsError(f"{target} 与新结果不同，保留原记录。请另选 --output 目录")
    for filename, data in files.items():
        target = output / filename
        if not target.exists():
            with target.open("xb") as stream:
                stream.write(data)


def run(server, output, keep):
    if keep:
        with closing(administrative_connection(server)) as master:
            if master.execute("SELECT DB_ID(?)", DATABASE).fetchval() is not None:
                raise ValueError(f"{DATABASE} 已存在，拒绝覆盖。复核数据请去掉 --keep-database")
    name = "CampusStoreDB_W7_Test_" + secrets.token_hex(6)
    provision_database(server, name)
    published = False
    try:
        with closing(administrative_connection(server, name)) as db:
            db.timeout = 180
            load(db)
            files = bundle(db)
        export_files(output, files)
        print("数据检查通过，结果目录", output)
        if keep:
            # 仅重命名刚创建并核验的随机副本。目标名固定，不改开发库与 Web 配置。
            with closing(administrative_connection(server)) as master:
                master.execute(f"ALTER DATABASE [{name}] MODIFY NAME = [{DATABASE}]")
                published = True
            print("已保留独立数据库", DATABASE)
    finally:
        if not published:
            drop_owned_database(server, name)
            print("已清理临时数据库", name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    parser.add_argument("--output", type=Path, default=Path("output/week15"))
    parser.add_argument("--keep-database", action="store_true", help=f"首次生成后保留 {DATABASE}")
    args = parser.parse_args()
    pyodbc.pooling = False
    run(args.server, args.output, args.keep_database)


if __name__ == "__main__":
    main()
