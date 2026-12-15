"""把本目录的用例图 .puml 渲染成 .svg 与 .png。

用法：
    python render_puml.py                 # 目录内全部 .puml
    python render_puml.py 图3-2           # 只渲染文件名含该串的

用本机已全局安装的 PlantUML（jar + plantuml.cmd + 用户 PATH，见 08_PlantUML统一模板/README.md）。
找不到 jar 时才退回官方服务端。

要点：
- PlantUML 按 `@startuml` 后面的名字给输出文件命名，不一定等于 .puml 文件名，
  所以每次在临时目录里渲染，再取目录里唯一产出的 svg。
- 含 `straighten` 字样的 .puml 渲染完要过一遍 straighten_svg.py（同目录）。
- 中文：源码统一 UTF-8，调 jar 时带 -charset UTF-8；SVG 转 PNG 由 MuPDF 处理，
  中文字体由系统回退，不会变方块。
"""
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zlib
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import straighten_svg  # noqa: E402  （同目录的排版后处理）

JAR_CANDIDATES = [
    Path(r"C:\Users\MR\.plantuml\plantuml.jar"),
    Path(os.environ.get("TEMP", ".")) / "dsh-plantuml" / "plantuml.jar",
]
JAR = next((p for p in JAR_CANDIDATES if p.exists() and p.stat().st_size > 5_000_000),
           JAR_CANDIDATES[-1])
SERVER = "https://www.plantuml.com/plantuml/svg/"
PNG_SCALE = 3.0
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"


def render_local(puml: Path) -> str:
    """用本地 plantuml.jar 出 SVG。"""
    work = Path(tempfile.mkdtemp(prefix="puml_"))
    try:
        proc = subprocess.run(
            ["java", "-Dfile.encoding=UTF-8", "-jar", str(JAR),
             "-tsvg", "-charset", "UTF-8", "-o", str(work), str(puml)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace",
        )
        made = list(work.glob("*.svg"))
        if len(made) != 1:
            sys.exit("LOCAL RENDER FAILED: %s (svg: %s)\n%s"
                     % (puml.name, [p.name for p in made], proc.stdout[-1500:]))
        shutil.copyfile(made[0], puml.with_suffix(".svg"))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    note = proc.stdout.strip().splitlines()
    extra = " [" + " ".join(note)[:100] + "]" if note else ""
    return "local jar " + JAR.parent.name + extra


def _encode64(data: bytes) -> str:
    out, i, n = [], 0, len(data)
    while i < n:
        b1 = data[i]
        b2 = data[i + 1] if i + 1 < n else 0
        b3 = data[i + 2] if i + 2 < n else 0
        i += 3
        out.append(ALPHABET[(b1 >> 2) & 0x3F])
        out.append(ALPHABET[((b1 & 0x03) << 4) | ((b2 & 0xF0) >> 4)])
        out.append(ALPHABET[((b2 & 0x0F) << 2) | ((b3 & 0xC0) >> 6)])
        out.append(ALPHABET[b3 & 0x3F])
    return "".join(out)


def render_server(puml: Path) -> str:
    src = puml.read_text(encoding="utf-8")
    comp = zlib.compressobj(9, zlib.DEFLATED, -15)
    url = SERVER + _encode64(comp.compress(src.encode("utf-8")) + comp.flush())
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            svg = resp.read()
    except Exception as exc:  # noqa: BLE001
        sys.exit("SERVER RENDER FAILED: %s (%s: %s)" % (puml.name, type(exc).__name__, exc))
    puml.with_suffix(".svg").write_bytes(svg)
    return "plantuml.com (fallback)"


def main() -> None:
    pattern = sys.argv[1] if len(sys.argv) > 1 else ""
    files = sorted(p for p in HERE.glob("*.puml") if pattern in p.name)
    if not files:
        sys.exit("ERROR: no .puml matched " + repr(pattern))

    use_local = JAR.exists() and JAR.stat().st_size > 5_000_000
    if not use_local:
        print("NOTE: no local jar, falling back to plantuml.com")

    for puml in files:
        print("==> " + puml.name)
        how = render_local(puml) if use_local else render_server(puml)
        svg_path = puml.with_suffix(".svg")
        if "straighten" in puml.read_text(encoding="utf-8"):
            straighten_svg.straighten_file(svg_path)
            how += " + straighten"
        doc = pymupdf.open(svg_path)
        page = doc[0]
        pix = page.get_pixmap(matrix=pymupdf.Matrix(PNG_SCALE, PNG_SCALE), alpha=False)
        pix.save(puml.with_suffix(".png"))
        w, h = page.rect.width / 72 * 2.54, page.rect.height / 72 * 2.54
        doc.close()
        print("    %s | %.1f x %.1f cm | PNG %d x %d px" % (how, w, h, pix.width, pix.height))


if __name__ == "__main__":
    main()
