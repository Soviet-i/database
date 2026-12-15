# 00 周境与总图（TikZ 源）

本目录只剩组长那张**系统周境图**，用 **TikZ + XeLaTeX** 画，源文件与成品同名同目录：

| 图号 | 图名 | 源 | 成品 | 用在 |
|---|---|---|---|---|
| 图 2-1 | 系统周境图 | `图2-1_系统周境图.tex` | `.pdf` + `.png`（300 dpi） | 《需求规格大纲》2.1 |

图 3-1 总用例图已改为 PlantUML 横版，与 图 3-2～3-5、图 4-1 同属一套版式，源与成品都在 `../01_用例图/图3-1_教务系统总用例图.*`，
渲染用 `../01_用例图/render_puml.py`；版式规矩见 `../08_PlantUML统一模板/README.md`。

## 怎么改、怎么重出图

只改 `.tex`，然后在本目录执行：

```bash
python render_figs.py           # 全部重编译
python render_figs.py 图2-1     # 只重编译文件名含“图2-1”的
python render_figs.py --dpi 400 # 换导出分辨率
```

PNG 直接嵌在 Markdown 里，PDF 给打印/Word 用。**不要手改 PNG**，改了也会被下次渲染覆盖。

## 两条本机环境限制（脚本里已绕过，手工编译时要注意）

1. **xelatex 直呼时 xdvipdfmx 写不出 PDF。** 表现为 `xdvipdfmx:fatal: Unable to open "xxx.pdf"` 或 `Error 1 (driver return code)`。脚本改成两步：`xelatex -no-pdf` 出 `.xdv`，再由 Python 直接调 `xdvipdfmx` 出 `.pdf`。
2. **中文路径不友好。** 在含中文的 cwd 里编译会失败，脚本一律先复制到 `%TEMP%\dsh-figbuild` 用 ASCII 名 `fig.tex` 编译，再把 PDF/PNG 复制回本目录。手工编译时请照此办理。

其他：`shadows.blur` 等 TikZ 库在本机 TinyTeX 未安装，图上只用 `positioning / arrows.meta / calc / fit / backgrounds / shapes.geometric`；中文字体走 `ctex` 的 `fontset=windows`。

## 口径（与其他图一致，改图时别破坏）

- 参与者只有 **教务管理员、教师、学生** 三类；教务管理员不拆参与者，岗位（院系岗／教务处岗）写在图注与 3.1、表 3-2 里。
- 图 2-1 只画边界：左侧三类角色，右侧六个外部系统（统一身份认证、招生数据源、财务缴费、消息／邮件网关、可信电子凭证签章、人事），内部结构不展开。
- 图 3-1 只到**模块级**：8 个模块椭圆 + 5 个公共子流程（UC-00-01 身份校验与角色鉴权、UC-00-02 时间片占用与冲突校验、UC-00-03 名额占用、UC-00-04 名额释放、UC-00-05 两级审批流转），另有 X1 评教准入校验。M1–M8 全部 `include` UC-00-01；M1／M2／M5 `include` UC-00-02；M1 另 `include` UC-00-03、UC-00-04，审批类用例共用 UC-00-05；X1 对 M3 是 `extend`（条件：学生存在未完成的必评任务）。总图只连**主要参与者**，次要参与关系见 图 3-2～3-5（b）。该图口径写在 `../01_用例图/图3-1_教务系统总用例图.puml` 的注释里。
