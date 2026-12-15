"""全局安装 PlantUML：jar + 命令行入口 plantuml.cmd + 用户 PATH。

已装过则直接跳过。装好后任意目录可用：
    plantuml -tsvg -charset UTF-8 图3-2_M1课程管理用例图.puml

注意：写 C:\\Users\\MR\\.plantuml 与改用户 PATH 都在工作区之外，
       需要放宽沙箱；普通权限运行时若被拒绝，请手工把目录加进 PATH。
本机 PowerShell 的 schannel 不可用，所以下载走 Python 的 OpenSSL 通道。
"""
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

HOME_DIR = Path(r"C:\Users\MR\.plantuml")
JAR = HOME_DIR / "plantuml.jar"
SHIM = HOME_DIR / "plantuml.cmd"
URLS = [
    "https://repo1.maven.org/maven2/net/sourceforge/plantuml/plantuml/1.2024.7/plantuml-1.2024.7.jar",
    "https://github.com/plantuml/plantuml/releases/download/v1.2024.7/plantuml-1.2024.7.jar",
]
SHIM_BODY = '@echo off\r\njava -Dfile.encoding=UTF-8 -jar "%~dp0plantuml.jar" %*\r\n'


def download() -> None:
    if JAR.exists() and JAR.stat().st_size > 5_000_000:
        print("jar 已存在: %s (%.1f MB)" % (JAR, JAR.stat().st_size / 1e6))
        return
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    for url in URLS:
        print("GET " + url)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = resp.read()
        except Exception as exc:  # noqa: BLE001
            print("  failed: %s: %s" % (type(exc).__name__, exc))
            continue
        if not data.startswith(b"PK"):
            print("  not a jar (%d bytes)" % len(data))
            continue
        JAR.write_bytes(data)
        print("OK %s (%.1f MB)" % (JAR, len(data) / 1e6))
        return
    sys.exit("下载失败：网络不通时请手工下载 plantuml.jar 放到 " + str(HOME_DIR))


def install_shim() -> None:
    if SHIM.exists():
        print("入口已存在: " + str(SHIM))
        return
    try:
        SHIM.write_text(SHIM_BODY, encoding="ascii", newline="")
        print("入口: " + str(SHIM))
    except PermissionError:
        print("入口写不进去（沙箱限制），请手工创建 %s，内容：java -jar \"%%~dp0plantuml.jar\" %%*" % SHIM)


def add_to_path() -> None:
    try:
        cur = os.environ.get("USERPROFILE")
        ps = (
            "$d='%s';"
            "$p=[Environment]::GetEnvironmentVariable('Path','User');"
            "if(!$p){$p=''};"
            "if(($p -split ';') -notcontains $d){"
            "[Environment]::SetEnvironmentVariable('Path',((@($p -split ';' | ? {$_}) + $d) -join ';'),'User');"
            "Write-Output 'PATH 已追加'} else {Write-Output 'PATH 已包含'}"
        ) % HOME_DIR
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="gbk", errors="replace")
        print("PATH: " + out.stdout.strip())
    except Exception as exc:  # noqa: BLE001
        print("PATH 设置失败(%s)，请手工把 %s 加入 PATH" % (exc, HOME_DIR))


def main() -> None:
    download()
    install_shim()
    add_to_path()
    print("验证: 新开一个终端执行  plantuml -version")


if __name__ == "__main__":
    main()
