# 概念 E-R 图（全属性版）

第 7 章的图源都在这一个目录：10 张成品图（图 7-2～7-9b 九幅局部 + 图 7-1 全局）、一份 PowerDesigner 16.5 可编辑的全属性版 CDM，以及把 `cdm/model/model.py` 的模型排成这份 CDM 的源码。

```
05_概念ER图/
├── 截图/   10 张 PNG（PowerDesigner 图件）
├── 模型/   教务系统概念模型.cdm
├── cdm/    排版源码（model/ 数据源、inputs/ 模型与布局、*.py 流水线）
└── README.md
```

## 1　查看与编辑

打开 `模型/` 下的 CDM，默认显示图 7-1；其余模块视图对应图 7-2 至图 7-9b（CDM 里图 7-2 分「课程与选课」与「课程与选课（选课侧）」两个视图，成图合并为一幅；图 7-9 分 a、b）。所有视图都显示完整的实体属性，线端沿用 PowerDesigner 原生的圆圈（可选）、短线（一）、鸦脚（多）与（D）识别联系记号。实体和属性可以直接编辑，走线随重新排版生成。

## 2　排版方法

全局图按业务域排成三行等高的九宫格，把排课主链放在中排。脚本依据属性名称长度和 PowerDesigner 实际行距计算框的尺寸，为末行保留余量。

`route_new.py` 计算直角走线，`global_view.py` 把选定坐标写进全局视图（保留原生联系符号，只换位置与走线），`verify_attributes.py` 复核框线穿插、同轨重叠与属性是否都在框内。每条连线出框、入框先直行 5 个版面单位（2000 个 CDM 单位）再拐弯：PowerDesigner 把圆圈、短线和鸦脚沿线段画在离框边约 1500 单位处，钩子短于这个距离，记号就会被推到拐角外、看着没和连线接上。局部图不另排：成品图里的九幅是全局图按域裁出来的，裁切范围跟着各域实体框走，域内容少的不会留大片空白。

## 3　复现

在 Windows 上使用 Python 3.11 和微软雅黑字体，进入本目录后运行：

```powershell
python -m pip install -r cdm/requirements.txt
python cdm/run.py
```

重建的 CDM 先写到 `--output` 指定的临时目录，核对后覆盖 `模型/` 下的成品。如需重算全局布局，运行 `python cdm/run.py --recompute-layout --output rerouted`（16 组候选参数都要走一遍 A* 走线搜索，装好 numba 约 8 分钟）。

`截图/` 的 10 张 PNG 都出自 PowerDesigner，三两步跑完（PowerDesigner 16.5 装在 `D:\Program Files\Sybase\PowerDesigner16`）：

```powershell
# 1) 从 CDM 导出全局视图的 EMF（必须 32 位 PowerShell，PD 开着也不影响，脚本打开临时副本）
& "$env:SystemRoot\SysWOW64\WindowsPowerShell\v1.0\powershell.exe" -File cdm\export_emf.ps1 `
    -ModelPath 模型\教务系统概念模型.cdm -EmfPath 模型\图7-1_全局视图.emf
# 2) 按 2 倍尺寸渲染成 PNG（EMF 里内容只占页面左上四分之一，裁边在后面做）
& "$env:SystemRoot\SysWOW64\WindowsPowerShell\v1.0\powershell.exe" -File cdm\emf_to_png.ps1 `
    -EmfPath 模型\图7-1_全局视图.emf -PngPath "$env:TEMP\全局@2x.png" -Scale 2.0
# 3) 按非白像素裁边出图 7-1，再按各域标题条与实体框切出九幅局部图
python cdm\crop_panels.py "$env:TEMP\全局@2x.png" cdm\inputs\selected-layout.json 截图
```

图 7-1 取整张裁边后的全局图；图 7-2～7-9b 从同一张渲染图里裁出，左右以本域标题条为准各留 6 个单位（九幅的宽度因此只在 2325～2352 px 之间浮动），上沿在标题条上方留 1.5 个单位，下沿跟到本域最低实体框再留 5 个单位并让到空白行上——所以高度随各域内容在 1985～3537 px 之间变化。版面单位到像素的映射由九个标题条实测标定，不用整图墨迹外框（连线会越出版面，用它标定整幅图会偏约 5 个单位）。成图 7-2 取「课程与选课」整块，不再拆 a／b。

> **注意**：PowerDesigner 的 COM 自动化只能从 32 位 PowerShell 里发；64 位进程 `New-Object -ComObject PowerDesigner.Application` 会失败。

图内记号全部用 PowerDesigner 原生的圆圈（可选）、短线（一）、鸦脚（多）与（D）识别联系，不另画数字标签，也不再有图例批注。

## 4　各文件做什么

| 路径 | 作用 |
| --- | --- |
| `模型/教务系统概念模型.cdm` | 成品模型：63 实体 / 112 联系 / 468 属性 / 11 张图，PD 16.5 打开即用 |
| `模型/图7-1_全局视图.emf` | PD 导出的全局视图（矢量原件），图 7-1 与九幅局部图都由它转出 |
| `截图/图7-2`～`图7-9b` | 九张模块局部图（图 7-2 合并、7-9 分 a／b），报告插图用 |
| `截图/图7-1_全局ER_全属性版.png` | 全局图，全属性版（7234×11082 px，由 `模型/图7-1_全局视图.emf` 转出） |
| `cdm/run.py` | 一键重建：选布局 → 编译模型 → 写全局视图 → 校验 → 写 CDM |
| `cdm/route_new.py` | 直角走线、跨域/域内配色、面板与配色常量 |
| `cdm/compile_model.py` | 把 `model/model.py` 编译成 `rebuilt.cdm` |
| `cdm/global_view.py` | 把选定布局写进全局视图（保留原生联系符号，角落样式写直角） |
| `cdm/layout_attributes.py` | 重算全局布局候选，供 `--recompute-layout` 调用 |
| `cdm/verify_attributes.py` | 校验：只换了全局视图、63/468/112/11 计数不变、走线与属性无穿插 |
| `cdm/model/model.py` | **模型唯一数据源**（域、实体、属性、联系），改模型只改这里 |
| `cdm/model/engine.py` | 引擎：校验 → 布局 → 写 CDM XML |
| `cdm/model/display_prefs.txt` | PD 图形显示偏好，写进 CDM |
| `cdm/inputs/selected-layout.json` | 选定的全局布局，`run.py` 默认用它，不重算 |
| `cdm/inputs/previous-layout.json` | 上一版布局，`layout_attributes.py` 的输入 |
| `cdm/export_emf.ps1` | 用 PD COM 把 `GLOBAL` 视图导成 EMF（32 位 PowerShell） |
| `cdm/emf_to_png.ps1` | EMF → PNG，可指定倍数（本目录按 2 倍渲染） |
| `cdm/crop_panels.py` | 裁边 + 按各域实体框与标题条切出图 7-1 与九幅局部图 |
| `cdm/requirements.txt` | numpy / scipy / numba / Pillow |

## 5　铁律：内容、排版、成品各管一段

三样东西分三处，改哪一样就动哪一处，不要交叉手改：

1. **内容**（实体、属性、联系）→ 改 `cdm/model/model.py`，跑 `cdm/run.py` 重新生成。
2. **排版**（坐标、走线）→ 在 `cdm/inputs/selected-layout.json` 里，或 `--recompute-layout` 重算；`previous-layout.json` 只是上一版对照。
3. **成品** → `模型/*.cdm` 和 `截图/*.png` 都是产物，不手改。在 PD 里临时拖动只为看图，`run.py` 一跑就覆盖——要留住修改，必须落回 `model.py` 或布局 json。

在 PD 里直接改模型也可以，但**改完要手工把改动同步回 `cdm/model/model.py`**（本目录没有回写脚本），否则下次 `run.py` 会按 `model.py` 重新生成、把 PD 里的改动丢掉。备份：改动前把 `模型/` 下的 CDM 另存一份，可作对照或回滚点。

## 6　校验与常见坑

- `cdm/verify_attributes.py` 断言 `global-draft.cdm` 与 `rebuilt.cdm` 除全局视图外逐字节一致，并核对 63 实体 / 468 属性 / 112 联系 / 11 个视图、112 条原生联系符号的端点与走线都在选定坐标上、没有任何数字标注残留；不符会直接 `AssertionError`。
- 图件来自 PowerDesigner 的 EMF：图 7-1 为 7234×11082 px；九幅局部图宽 2325～2352 px、高 1985～3537 px（宽度随标题条浮动，高度跟着各域内容走）；报告里局部图按 650 px 宽、图 7-1 按 740 px 宽插入。
- 重算全局布局（`--recompute-layout`）要 numba：`route_new.shortest` 是 `@njit` 的 A* 搜索，没有 numba 会退化成纯 Python、十几分钟跑不出一个候选。`layout_attributes.py` 一次要试 16 组参数，装好 numba 后约 8 分钟出全部候选。
- 联系线的拐角写 `<a:CornerStyle>1`，是直角；2、3 都是圆角。
- 识别联系（弱实体）按 PD 的 `DependentRole` 语义写入，PD 生成 PDM 时会把父实体主键并入子实体主键（学籍＝学号，教室＝教学楼号＋教室号等）。
- 实体代码别用 MySQL 8 保留字（`RANK`、`SYSTEM`、`LEAD`…），它同时是表名。
