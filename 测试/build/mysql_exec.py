# -*- coding: utf-8 -*-
"""调用本机 mysql 客户端执行脚本与查询，供建库与测试运行器复用。

不依赖第三方驱动：以文件重定向方式喂 stdin，避免命令行转义与中文路径问题。
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

BIN = os.environ.get("EDU_MYSQL_BIN") or shutil.which("mysql") or "mysql"
HOST = os.environ.get("EDU_MYSQL_HOST", "127.0.0.1")
SOCKET = os.environ.get("EDU_MYSQL_SOCKET")
USER = os.environ.get("EDU_MYSQL_USER", "root")
PASSWORD = os.environ.get("EDU_MYSQL_PASSWORD", "")
DEFAULT_DB = "edu_system"

# 07_grant.sql 建出来的测试账号，权限测试以它们连库，验证视图与过程的边界
APP_PASSWORD = "Edu_T#2026"
ACCOUNTS = {
    "student": "edu_student",
    "teacher": "edu_teacher",
    "admin": "edu_admin",
    "report": "edu_report",
}


def _base(db, batch=True, user=None):
    args = [BIN, "--no-defaults", f"--user={user or USER}", "--default-character-set=utf8mb4"]
    if SOCKET:
        args += ["--protocol=SOCKET", f"--socket={SOCKET}"]
    else:
        args += [f"--host={HOST}", "--port=" + os.environ.get("EDU_MYSQL_PORT", "3306")]
    if batch:
        args += ["--batch", "--raw", "--skip-column-names"]
    if db:
        args.append(db)
    return args


def _env(password=None):
    env = dict(os.environ)
    env["MYSQL_PWD"] = password or PASSWORD
    return env


def run_file(path, db=DEFAULT_DB):
    """执行一个 SQL 文件，返回 (成功与否, 输出文本)。"""
    path = Path(path).resolve()
    with open(path, "rb") as fh:
        proc = subprocess.run(_base(db, batch=False), stdin=fh,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=_env())
    out = proc.stdout.decode("utf-8", "replace").strip()
    err = proc.stderr.decode("utf-8", "replace").strip()
    return proc.returncode == 0 and not err, (out + "\n" + err).strip()


def _run_text(sql, db=DEFAULT_DB, user=None, password=None):
    with tempfile.NamedTemporaryFile("wb", suffix=".sql", delete=False) as fh:
        fh.write(sql.encode("utf-8"))
        tmp = fh.name
    try:
        with open(tmp, "rb") as fh:
            proc = subprocess.run(_base(db, user=user), stdin=fh,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  env=_env(password))
        return (proc.returncode == 0,
                proc.stdout.decode("utf-8", "replace").strip(),
                proc.stderr.decode("utf-8", "replace").strip())
    finally:
        Path(tmp).unlink(missing_ok=True)


def query(sql, db=DEFAULT_DB):
    """执行查询，返回行列表（每行是字段列表）。"""
    ok, out, err = _run_text(sql, db)
    if not ok:
        raise RuntimeError(f"查询失败：{err}\nSQL: {sql[:200]}")
    return [line.split("\t") for line in out.splitlines() if line]


def scalar(sql, db=DEFAULT_DB):
    rows = query(sql, db)
    return rows[0][0] if rows else None


def execute(sql, db=DEFAULT_DB):
    ok, out, err = _run_text(sql, db)
    if not ok:
        raise RuntimeError(f"执行失败：{err}\nSQL: {sql[:200]}")
    return True


def recreate(db=DEFAULT_DB):
    execute(
        f"DROP DATABASE IF EXISTS `{db}`; "
        f"CREATE DATABASE `{db}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;",
        db=None,
    )


# ---------------------------------------------------------------------
# 以业务账号执行：权限测试要看"这个账号能不能做"，报错原文就是结论
# ---------------------------------------------------------------------
def attempt_as(sql, account, db=DEFAULT_DB):
    """以指定业务账号执行一条语句，返回 (是否成功, 输出, 错误文本)，不抛异常。"""
    ok, out, err = _run_text(sql, db=db, user=ACCOUNTS[account], password=APP_PASSWORD)
    return ok, out, err


def cli(db=DEFAULT_DB, batch=False):
    """给需要自己起会话的调用方（并发用例）提供命令行参数与环境变量。"""
    return _base(db, batch=batch), _env()
