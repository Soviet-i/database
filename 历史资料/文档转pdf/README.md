# 文档转 PDF

把仓库根目录的两份 Markdown 说明书转成 PDF，产出就在本目录：

| 产出 | 对应源文件 |
| --- | --- |
| `需求规格说明书.pdf` | `../需求规格说明书.md` ＋ `../需求规格说明书-附录/*.md` |
| `设计说明书.pdf` | `../设计说明书.md` ＋ `../设计说明书-附录/*.md` |

## 怎么跑

```powershell
cd 文档转pdf
python build_pdf.py            # 两份都转
python build_pdf.py req        # 只转需求规格说明书
python build_pdf.py design     # 只转设计说明书
```

## 管线

```
Markdown ──pandoc──> LaTeX ──xelatex -no-pdf──> .xdv ──xdvipdfmx──> PDF
```

选这条路的原因是本机环境：无头 Chrome/Edge 起不来（沙箱里 crashpad 无法启动进程间管道），
而 xelatex 自动调用 xdvipdfmx 时写不出 PDF，拆成 `xelatex -no-pdf` 加手动 `xdvipdfmx` 就正常了。

## 脚本做了什么

1. 拆掉 YAML front matter，取出标题、项目组、成员表，用来生成封面（`titlepage`，无页码）。
2. 正文与附录按顺序拼成一份；附录各分册的 `#` 标题当作一级标题，每个都另起一页。
3. 标题整体不编号（编号本来就写在标题文字里，如「6.1.2　关系模式清单」），避免出现两套编号。
4. 表格：按各列内容长度算列宽（并扣掉 `\tabcolsep`，否则宽表会顶出版心），列数 ≥6 的用 `\footnotesize`；
   表题挪进表格首行，保证表题不单独留在页底；跨页表格的续页重复表头并标「（续）」。
   单元格里的长标识符允许在 `_`、`,` 处折行，否则会压到右边一列上叠字。
5. 图片：`![说明|740](…)` 的 `|740` 换算成正文宽度的百分比，另加 `height=0.84\textheight` 上限，
   防止竖长流程图撑出页面；图片先转成干净的 RGB PNG（原图是 RGBA 带 ICC，xdvipdfmx 会认错格式）。
6. 符号：带圈数字 ①-⑳、罗马数字、∧∈★ 交给中文字体，⇒ 和 ✓ 用一个带全字形的符号字体，
   否则 PDF 里会变成方框。

## 目录说明

- `_build/<req|design>/`：中间产物（合并后的 `.md`、`.tex`、`.log`、`.xdv`、转换后的图片）。
  排版出问题时先看这里的 `.log`，搜 `Missing character`、`Overfull`。
- 正文改完直接重跑脚本即可；`.log` 里 `Missing character` 应为 0。

## 字体

正文宋体（SimSun）、标题黑体（SimHei），西文 Times New Roman / Arial，符号 Segoe UI Symbol，均为系统自带。
