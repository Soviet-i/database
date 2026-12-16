# 逻辑模型与物理模型（PowerDesigner）

第 6 章的图源在这一目录：正文的图 6-1（LDM）、图 6-2（PDM），附录 B 的九张分域物理图（图 B-1～B-9），以及对应的 PowerDesigner 模型文件。

```
09_逻辑物理模型/
├── 模型/   教务系统逻辑模型.ldm、教务系统物理模型.pdm、逻辑模型的手工排版副本、两张 EMF 矢量原件
├── 截图/   图6-1、图6-2、图B-1～B-9 十一张 PNG
├── build/  规格解析与出图流水线
└── README.md
```

## 1　模型从哪来

`build/spec_doc.py` 逐字解析 `../../设计说明书.md` 附录 C 里的表 C-1（64 张表的主键、候选键、外键、域）与 30 张附表（20 张核心表的完整字段、5 张分域汇总、1 张取值口径、4 张补充表），类型口径按表 6-6，`build/build_spec.py` 再把概念模型的属性类型标记合并进来，得到 `build/model.json`：64 张表、520 列、114 条外键。两处口径写死在这两个脚本里，改口径要改脚本而不是手改模型：

1. 主键与外键列名取附录 C.1 的名字（`college_code`、`open_no`、`enroll_no`），概念模型里 `CODE`／`NO`／`ID` 一类通用属性码按同名规则对上；正文改了名的键列（`PERIOD`→`period_no`、`VER_NO`→`gpa_ver_no`）按自有属性顺序对号。
2. M:N 联系表（方案适用专业、课程先修、教学班授课、教学班合班、教学班限选专业、考试覆盖教学班、监考安排）由正文补出，携带的联系属性（授课角色、承担学时、先修类型、最低成绩、监考角色、是否主修方案）只有名字没有类型，按表 6-6 的标记补 `A1`、`I`、`N5,1`、`BL`、`DT`。

## 2　模型怎么出

`build/emit.py` 直接写 PowerDesigner 16.5 的 XML：逻辑模型是 `o:Entity`＋`o:Relationship`，物理模型是 `o:Table`＋`o:Column`＋`o:Key`＋`o:Reference`＋`o:Index`；物理模型的 MySQL 5.0 定义整段内嵌（`build/mysql_dbms.txt`，取自 PowerDesigner 自带样例，PD 只认内嵌的 DBMS，快捷方式解析不到）。模型按 MySQL 5.0 方言导出，目标库为 MySQL 8.0，两者差异仅在排序规则、生成列与类型别名的写法。

版面在 `build/layout.py`：两个模型都按九个域分成九块，九块与概念模型的九个域一一对应，块号就是域号（图 B-1 是①组织与人员，图 B-9 是⑨审批与审计），格位也照抄图 7-1 的概念全局图（②课程与选课居中、①组织与人员在其右侧、③成绩在左上）；物理模型的框只包住本域内容，逻辑模型的框拉齐到整行整列。块内按列堆叠，列宽取该列最宽的框。框的尺寸由 PD 自己适配报回（`pd_export.ps1` 先导出图再保存一份），写回 `build/layout.json` 后固定下来。

域的归属写死在附录 C.1 的域列，`build_spec.py` 原样带进 `model.json`，`layout.py` 只认域号排块：改分工要改正文的域列，不在这里改。

外键连线由 `build/route2.py` 走：先按外键关系给每条线分配一个落在框边的出入口（匈牙利分配，朝向来框、互不重叠，出框方向留不下一段直路就换一面），再在 400 单位的网格上做 A*，绕开表框、禁止复用线段，拐弯与交叉各计代价；114 条引用全部走通，端点都在框边上、首末段垂直出入。每条线出框、入框先直行再拐弯：PowerDesigner 把圆圈、短线和鸦脚画在离框边一千五百单位上下，方向按端头那一段摆正，钩子短于这个距离记号就压到拐角外，看上去横线歪在一边、圆圈和鸦脚离框很远；所以钩子优先留 5 格（2000 单位），至少 4 格（1600 单位），不够的换一对端口重走，末段也不能紧贴别的表框。自联系的两个端口同样按 5 格绕出。`build/check_glyph.py` 按这几条规则扫一遍模型，缺一条就报错。

PowerDesigner 自己那套布线在这里用不了：把折线交给它（或端点没落在框边上），它会在导出图片时全部重算，实测 116 条时全部直穿表框；当前 114 条沿用同一走线规则。所以出图用的模型里折线必须写完整——端点贴框边、且点序与连线符号的源／目标一致，PD 才会照用。基数记号画在端点处，会有一部分压到框上；处理办法是图里先写连线、后写表框：PD 按 `<c:Symbols>` 的先后叠放，后写的框把压到框上的那一段盖住，鸦脚只在框外露出、尖角停在框边，与概念模型的观感一致。顺序反过来，鸦脚就压在框和标题上。拐角样式写 `<a:CornerStyle>1`（直角），2 是圆角、3 是更大的圆角。

## 3　复现

在 Windows 上用 32 位 PowerShell 调 PowerDesigner（16.5 装在 `D:\Program Files\Sybase\PowerDesigner16`），Python 3.11：

```powershell
python build\spec_doc.py ..\..\设计说明书.md build\spec_doc.json
python build\build_spec.py
python build\layout.py
python build\emit.py --phase final --layout build\layout.json --out build\试\out
# 模型先出到暂存目录，再覆盖到 模型\：覆盖用共享写方式，避开占用锁
$src = (Resolve-Path 'build\试\out\教务系统物理模型.pdm').Path
[IO.File]::WriteAllBytes((Resolve-Path '模型\教务系统物理模型.pdm').Path, [IO.File]::ReadAllBytes($src))
& "$env:SystemRoot\SysWOW64\WindowsPowerShell\v1.0\powershell.exe" -File build\pd_export.ps1 `
    -ModelPath 模型\教务系统物理模型.pdm -EmfPath 模型\图6-2_物理模型.emf
python build\crop_panels.py 模型\图6-2_物理模型.emf build\layout.json 截图 2.0 pdm
python build\check_glyph.py
```

逻辑模型同理，把参数换成 `.ldm`、`图6-1_逻辑模型.emf`，`crop_panels.py` 末位给 `ldm`：出全局图 `截图/图6-1_逻辑数据模型.png`。分域图按需从同一份 EMF 现裁，输出目录临时指定即可（例如 `python build\crop_panels.py 模型\图6-1_逻辑模型.emf build\layout.json 截图 2.0 ldm --no-global`），不落成固定文件，免得模型改了副本没跟上；正文与答辩的分域图分别用图 7-2～7-9 与图 B-1～B-9。

分域图的裁切范围按 `layout.json` 的面板矩形算，模型坐标到像素的比例与偏移由九块面板的边框色一并拟合（边框色只在面板框的最外层出现，它的外接框就是面板矩形）：连线会跑出面板，按整幅墨迹的宽度换算比例会偏，单块标题条标定又会把一两个像素的误差放大成远端十几像素的偏移。

框尺寸变化后要重跑一轮：`emit.py --phase final --adjust` 让 PD 重新适配，再 `pd_export.ps1` 带 `-SavedModelPath` 存一份，`layout.py` 读回尺寸，最后 `emit.py --phase final` 固定版面。

## 4　手工排版

`模型\教务系统逻辑模型-人工排版.ldm` 是给一页 PPT 用的版面：去掉九个分域外框，64 个实体框按 16:9 铺满一屏，同域的框连成一片，联系多的（教学班、课程、选课记录、培养方案、教师）落在中间，联系少的散到两侧。版面的排法在 `build\repack.py`：按列堆叠、列高用二分逼近 16:9，域按总连接度从中间向外交替摆，框与框留 6 格过道。

位置摆好、存盘关闭之后跑：

```powershell
python build\reroute.py 模型\教务系统逻辑模型-人工排版.ldm
```

脚本按模型里当前的框位置重排 114 条线：先把每条边对齐到 400 单位网格（每边最多挪 200，框不重新排布，对齐后压在一起会报错停下），再走第 2 节那套 A*——只从框边出入、不穿框、允许交叉——另存为 `模型\教务系统逻辑模型-人工排版-出图.ldm`。物理模型换成 `.pdm` 一样能用。

模型里开着自动布线、折线又是写全的，PD 打开先按折线画，拖动实体时才接管重排；排到一半觉得线碍事，跑 `python build\reroute.py 模型\教务系统逻辑模型-人工排版.ldm --free` 把折线取掉即可。出图仍按第 3 节，把模型路径换成 `-出图.ldm`，即 `pd_export.ps1` 导出 EMF 后再 `crop_panels.py` 转 PNG。

## 5　文件说明

| 路径 | 作用 |
| --- | --- |
| `模型/教务系统逻辑模型.ldm` | 64 张表、520 列、114 条联系，列出全部属性，主键标 `<pi>` |
| `模型/教务系统逻辑模型-人工排版.ldm` | 一页 PPT 用的 16:9 版面，64 个实体、114 条联系，无分域外框 |
| `模型/教务系统逻辑模型-人工排版-出图.ldm` | 按手工位置重排连线后的出图副本，跑 `reroute.py` 时生成 |
| `模型/教务系统物理模型.pdm` | 64 张表、520 列、114 条外键、18 条索引（其中 2 条由候选键生成唯一索引，其余 16 条在 `02_index.sql` 里单独建），按 MySQL 5.0 方言导出，目标库 MySQL 8.0 |
| `模型/图6-1_逻辑模型.emf`、`图6-2_物理模型.emf` | PD 导出的矢量原件，PNG 由它们转出 |
| `截图/图6-1_逻辑数据模型.png` | 5827×9400 px，逻辑模型全局图 |
| `截图/图6-2_物理数据模型.png` | 7155×9320 px，物理模型全局图 |
| `截图/图B-1`～`图B-9` | 由全局图按面板裁出，宽 889～2843 px，高随各域表数变化；小域图按自然像素宽嵌进正文，不放大 |
| `build/spec_doc.py` | 解析正文表格，产出 `spec_doc.json` |
| `build/build_spec.py` | 合并概念模型类型，产出 `model.json`（64 表／520 列／114 外键） |
| `build/layout.py` | 分面板排版，产出 `layout.json` |
| `build/emit.py` | 写 `.ldm`／`.pdm`（含面板底纹、标题条、符号与连线） |
| `build/route2.py` | 网格 A* 正交走线 |
| `build/check_glyph.py` | 扫模型查连线端头：离框、贴边跑、出框直段偏短 |
| `build/reroute.py` | 手工排版后按当前框位置重排连线；`--free` 取掉折线 |
| `build/repack.py` | 把实体框重排成一屏 16:9 的版面，去掉分域外框 |
| `build/pd_open_save.ps1`、`pd_export.ps1` | 打开／保存／导出 EMF（32 位 PowerShell） |
| `build/crop_panels.py` | EMF → PNG、裁边、按面板切分域图 |
| `build/mysql_dbms.txt` | MySQL 5.0 的 DBMS 定义（PD 要求内嵌） |

## 6　注意

- PowerDesigner 的 COM 自动化只能从 32 位 PowerShell 发；64 位进程 `New-Object -ComObject PowerDesigner.Application` 会失败。
- 表框的显示口径在 `build/pdm_prefs.txt`、`build/ldm_prefs.txt` 里（取自 PD 自带样例的完整显示偏好再改几项）：物理模型列显示「类型＋主外键标记」，逻辑模型列只显示「标识符标记」，都不显示类型以外的冗余列。
- 表、列、外键这些内容由脚本生成，不手改；要改内容先改脚本，再按第 3 节重跑。版面可以手工调，连线按第 4 节重排。
