# -*- coding: utf-8 -*-
"""Build the defence deck on top of the school template.

Twelve pages follow PPT/PPT文案规划.md. Every content page is a clone of the
template's own content page (light gradient background + blue title bar), so the
visual language of the template is preserved; only the text and the figures are
new. Cloning keeps the group/auto-shape XML intact, which python-pptx could not
reproduce from scratch.
"""
import copy
import os

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt
from lxml import etree

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PPT_DIR = os.path.join(BASE, "PPT")
TEMPLATE = os.path.join(PPT_DIR, "PPT模板(PPT还没开始做).pptx")
OUTPUT = os.path.join(PPT_DIR, "高校教务管理系统数据库设计-答辩PPT.pptx")

def res(rel):
    """Resolve a plan-relative image path against the PPT directory."""
    return os.path.normpath(os.path.join(PPT_DIR, rel))

# ---------------------------------------------------------------- palette
BLUE = "064AF4"
DARK = "262626"
BODY = "404040"
MUTED = "7F7F7F"
PANEL = "EAF1FE"
WHITE = "FFFFFF"
FONT = "微软雅黑"

W, H = 12192000, 6858000


def rgb(hexstr):
    from pptx.dml.color import RGBColor
    return RGBColor.from_string(hexstr)


# ---------------------------------------------------------------- text utils
def style_run(run, size, bold=False, color=DARK, font=FONT):
    f = run.font
    f.size = Pt(size)
    f.bold = bold
    f.color.rgb = rgb(color)
    f.name = font
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", font)


def set_bullet(p, char="•", color=BLUE, mar=200025, hang=200025):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(mar))
    pPr.set("indent", str(-hang))
    for tag in ("a:buClr", "a:buSzPct", "a:buFont", "a:buChar", "a:buNone"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    clr = etree.SubElement(pPr, qn("a:buClr"))
    srgb = etree.SubElement(clr, qn("a:srgbClr"))
    srgb.set("val", color)
    size = etree.SubElement(pPr, qn("a:buSzPct"))
    size.set("val", "90000")
    fnt = etree.SubElement(pPr, qn("a:buFont"))
    fnt.set("typeface", "Arial")
    bu = etree.SubElement(pPr, qn("a:buChar"))
    bu.set("char", char)


def fill_tf(tf, paras):
    tf.clear()
    for i, spec in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = spec.get("align", PP_ALIGN.LEFT)
        if spec.get("spacing"):
            p.line_spacing = spec["spacing"]
        if spec.get("before") is not None:
            p.space_before = Pt(spec["before"])
        if spec.get("after") is not None:
            p.space_after = Pt(spec["after"])
        if spec.get("bullet"):
            set_bullet(p, color=spec.get("bullet_color", BLUE))
        run = p.add_run()
        run.text = spec["text"]
        style_run(run, spec.get("size", 14), spec.get("bold", False),
                  spec.get("color", BODY), spec.get("font", FONT))


def textbox(slide, l, t, w, h, paras, anchor=MSO_ANCHOR.TOP,
            margins=(0, 0, 0, 0), wrap=True):
    box = slide.shapes.add_textbox(Emu(l), Emu(t), Emu(w), Emu(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left, tf.margin_top = Emu(margins[0]), Emu(margins[1])
    tf.margin_right, tf.margin_bottom = Emu(margins[2]), Emu(margins[3])
    fill_tf(tf, paras)
    return box


def panel(slide, l, t, w, h, paras, fill=PANEL, radius=0.055, anchor=MSO_ANCHOR.MIDDLE,
          margins=(260000, 90000, 200000, 90000)):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Emu(l), Emu(t), Emu(w), Emu(h))
    shp.adjustments[0] = radius
    shp.fill.solid()
    shp.fill.fore_color.rgb = rgb(fill)
    shp.line.fill.background()
    shp.shadow.inherit = False
    shp.text_frame.word_wrap = True
    tf = shp.text_frame
    tf.vertical_anchor = anchor
    tf.margin_left, tf.margin_top = Emu(margins[0]), Emu(margins[1])
    tf.margin_right, tf.margin_bottom = Emu(margins[2]), Emu(margins[3])
    fill_tf(tf, paras)
    return shp


# ---------------------------------------------------------------- geometry
def pic_size(path, max_w, max_h):
    with Image.open(path) as im:
        pw, ph = im.size
    ratio = pw / ph
    if max_w / max_h > ratio:
        hh = max_h
        ww = int(round(hh * ratio))
    else:
        ww = max_w
        hh = int(round(ww / ratio))
    return ww, hh


def place_pic(slide, path, box_l, box_t, box_w, box_h, halign="center", valign="middle"):
    ww, hh = pic_size(path, box_w, box_h)
    l = box_l + (int((box_w - ww) / 2) if halign == "center" else 0)
    t = box_t + (int((box_h - hh) / 2) if valign == "middle" else 0)
    slide.shapes.add_picture(path, Emu(l), Emu(t), Emu(ww), Emu(hh))
    return l, t, ww, hh


def caption(slide, l, t, w, text, size=10.5):
    textbox(slide, l, t, w, 260000,
            [{"text": text, "size": size, "color": MUTED, "align": PP_ALIGN.CENTER,
              "align": PP_ALIGN.CENTER}])


# ---------------------------------------------------------------- page frame
def clone_page(prs, base_index, keep_ids):
    base = prs.slides[base_index]
    new = prs.slides.add_slide(prs.slide_layouts[0])
    tree = new.shapes._spTree
    for child in list(tree):
        if child.tag.split("}")[-1] in ("sp", "pic", "graphicFrame", "grpSp", "cxnSp"):
            tree.remove(child)
    for sh in base.shapes:
        if sh.shape_id in keep_ids:
            tree.append(copy.deepcopy(sh._element))
    return new


def find(slide, shape_id):
    for sh in slide.shapes:
        if sh.shape_id == shape_id:
            return sh
    raise KeyError(shape_id)


def set_title(slide, text, size=28, color=DARK, shape_id=43):
    sh = find(slide, shape_id)
    tf = sh.text_frame
    tf.word_wrap = True
    fill_tf(tf, [{"text": text, "size": size, "bold": True, "color": color,
                  "align": PP_ALIGN.LEFT}])


# ---------------------------------------------------------------- build
prs = Presentation(TEMPLATE)
KEEP_CONTENT = {2, 39, 43}      # gradient background, blue title bar, title box

pages = []


def content_page(title):
    s = clone_page(prs, 3, KEEP_CONTENT)   # template slide 4 is the clean content page
    set_title(s, title)
    pages.append(s)
    return s


# ---- 1 封面 -------------------------------------------------------------
NAMES_1 = "郑瑞杭 2024211388　龚旭 2024211426　吴周锦 2024211407"
NAMES_2 = "殷白玉 2024211469　蔡融汉 2024211401（组长）"

s = clone_page(prs, 0, {2, 3, 6, 7, 19})
pages.append(s)
t = find(s, 19)
fill_tf(t.text_frame, [
    {"text": "高校教务管理系统", "size": 47, "bold": True, "color": WHITE, "align": PP_ALIGN.CENTER},
    {"text": "数据库设计", "size": 47, "bold": True, "color": WHITE, "align": PP_ALIGN.CENTER},
])
textbox(s, 2349591, 2960000, 7492819, 420000,
        [{"text": "数据库系统原理课程设计", "size": 20, "color": WHITE,
          "align": PP_ALIGN.CENTER}], anchor=MSO_ANCHOR.MIDDLE)
textbox(s, 1600000, 3480000, 9000000, 960000,
        [{"text": NAMES_1, "size": 15, "color": WHITE, "align": PP_ALIGN.CENTER, "spacing": 1.7},
         {"text": NAMES_2, "size": 15, "color": WHITE, "align": PP_ALIGN.CENTER, "spacing": 1.7}],
        anchor=MSO_ANCHOR.MIDDLE)

# ---- 2 需求分析 ---------------------------------------------------------
s = content_page("需求分析：三个角色、八个业务域")
place_pic(s, res("../素材库/00_周境与总图/图2-1_系统周境图.png"),
          400000, 930000, 7600000, 4150000)
textbox(s, 400000, 5180000, 7600000, 1500000, [
    {"text": "三类角色：教务管理员、教师、学生", "size": 13.5, "bullet": True, "spacing": 1.35},
    {"text": "八个业务域：课程管理、考试管理、成绩管理、学籍管理、教室管理、教师管理、评教管理、毕业设计",
     "size": 13.5, "bullet": True, "spacing": 1.35, "before": 6},
    {"text": "右边是六个外部系统，教务管理系统会与它们交换信息",
     "size": 13.5, "bullet": True, "spacing": 1.35, "before": 6},
])
y = 930000
thumbs = [
    ("../素材库/01_用例图/图3-1_教务系统总用例图.png", "图 3-1　总用例图", 1150000),
    ("../素材库/02_业务流程图/图5-1_成绩提交与审核流程.png", "图 5-1　成绩提交与审核流程图", 1500000),
    ("../素材库/04_数据流图/图6-3_选课二层DFD.png", "图 6-3　选课二层数据流图", 1350000),
]
for rel, cap, hh in thumbs:
    path = res(rel)
    ww, hh2 = pic_size(path, 3500000, hh)
    place_pic(s, path, 8400000, y, 3500000, hh2)
    y += hh2 + 60000
    caption(s, 8400000, y, 3500000, cap, size=9.5)
    y += 400000

# ---- 3 设计理念 ---------------------------------------------------------
s = content_page("设计理念：具有普适性的教务系统")
l, t, ww, hh = place_pic(s, res("../素材库/10_设计图/图3-1_系统架构与部署图.png"),
                         380000, 960000, 7450000, 4450000)
caption(s, 380000, t + hh + 60000, 7450000, "图 3-1　系统架构与部署图")
textbox(s, 8100000, 930000, 3800000, 5600000, [
    {"text": "具有普适性：同一套模型支撑不同学校的教务规则，作息、选课轮次、成绩构成、绩点计算规则都存在表里面",
     "size": 14, "bullet": True, "spacing": 1.45},
    {"text": "全库用一套时间坐标：学年学期、周次、星期、节次；排课、排考、借教室、选课按同一套坐标沿来源表关系判定冲突",
     "size": 14, "bullet": True, "spacing": 1.45, "before": 14},
    {"text": "系统分四层：表示层、业务服务层、数据访问层、数据存储层，应用只能通过视图、存储过程、触发器读写数据",
     "size": 14, "bullet": True, "spacing": 1.45, "before": 14},
], anchor=MSO_ANCHOR.MIDDLE)

# ---- 4..7 分域逻辑模型 ---------------------------------------------------
IMG_TOP, IMG_H = 780000, 4400000
CAP_Y = 5210000
TEXT_TOP = 5520000
LINE = 262000


def domain_pair(title, left_img, left_cap, right_img, right_cap,
                plain, adjustable):
    s = content_page(title)
    place_pic(s, res(left_img), 200000, IMG_TOP, 5800000, IMG_H)
    place_pic(s, res(right_img), 6200000, IMG_TOP, 5800000, IMG_H)
    caption(s, 200000, CAP_Y, 5800000, left_cap)
    caption(s, 6200000, CAP_Y, 5800000, right_cap)
    if plain:
        textbox(s, 430310, TEXT_TOP, 11318680, 900000,
                [{"text": p, "size": 12.5, "bullet": True, "spacing": 1.25, "before": 4}
                 for p in plain])
    n = len(adjustable)
    ph = n * LINE + 130000
    panel(s, 430310, 6720000 - ph, 11318680, ph,
          [{"text": p, "size": 12.5, "bullet": True, "spacing": 1.25, "before": 4}
           for p in adjustable])
    return s


domain_pair("课程与选课、教室与时间资源",
            "../学生手动截图/课程与选课.png", "课程与选课分域逻辑模型（19 张表）",
            "../学生手动截图/教室与时间资源.png", "教室与时间资源分域逻辑模型（5 张表）",
            ["开课线：培养方案、开课计划、教学班与上课安排；修读线从选课记录开始，成绩、考试、评教都接在它后面"],
            ["每节课多长、课间多长、一天有多少节、一学期几周，都可以在节次基准和学期表中调整",
             "可以自行设置选课分几轮：有的学校只有一轮正选，有的有预选、正选、补选、退选好几轮"])

domain_pair("考试、成绩",
            "../学生手动截图/考试.png", "考试分域逻辑模型（6 张表）",
            "../学生手动截图/成绩.png", "成绩分域逻辑模型（10 张表）",
            ["一门课可以有多条成绩记录：正考、补考、缓考、重修各一条，用成绩标记和对应考试区分"],
            ["课程分数组成可以自由填写：有的课没有期中占比，有的课有实验占比",
             "绩点换算可以自己规定：有的学校用 4 分制，有的学校用优、良这种等级制"])

domain_pair("组织与人员、学籍",
            "../学生手动截图/组织与人员.png", "组织与人员分域逻辑模型（8 张表）",
            "../学生手动截图/学籍.png", "学籍分域逻辑模型（6 张表）",
            ["学生表只存人本身：学号、姓名、性别、入学年份；在哪个学院、哪个专业、哪个班级、什么学籍状态，都在学籍表里，一人一条",
             "学籍异动只追加不覆盖：异动单上存原值快照与目标值，审批通过才改学籍，生效前再比一次快照"],
            ["学籍异动的种类和状态转移规则可以自己设置：能加“休学”“复学”这样的种类，也能存“休学的人不能转专业”这样的规则"])

domain_pair("评教、毕业设计",
            "../学生手动截图/评教.png", "评教分域逻辑模型（3 张表）",
            "../学生手动截图/毕业设计.png", "毕业设计分域逻辑模型（6 张表）",
            ["评教结果按修读记录与教师逐行保存，逐题答案存 JSON",
             "毕业设计走课题、选题、任务、阶段材料、变更五段，总评记在任务上，与课程成绩分开"],
            ["毕设流程可自行调整：不同学校的流程个数和流程名字不同"])

# ---- 8 审批与审计 -------------------------------------------------------
s = content_page("审批与审计")
l, t, ww, hh = place_pic(s, res("../学生手动截图/审批与审计.png"),
                         400000, 780000, 6800000, 5500000)
caption(s, 400000, t + hh + 60000, 6800000, "审批与审计分域逻辑模型（7 张表）")
textbox(s, 7400000, 2250000, 4350000, 1200000, [
    {"text": "十类业务单各自记录当前环节与审批状态，环节固定两环：院系岗初审、教务处岗终审",
     "size": 12.5, "bullet": True, "spacing": 1.25},
    {"text": "六张分域审批记录只追加，触发器拦住改和删；v_approval 只读汇总",
     "size": 12.5, "bullet": True, "spacing": 1.25, "before": 8},
])
panel(s, 7400000, 3620000, 4350000, 700000,
      [{"text": "“申请—审批”类业务的申请类型可扩展，比如扩展一个“竞赛加分”的申请类型",
        "size": 12.5, "bullet": True, "spacing": 1.25}])

# ---- 9 全局逻辑数据模型 -------------------------------------------------
s = clone_page(prs, 3, {2})
pages.append(s)
path = res("../素材库/09_逻辑物理模型/截图/教务系统逻辑模型-16比9重排版.png")
ww, hh = pic_size(path, W, H)
s.shapes.add_picture(path, Emu(int((W - ww) / 2)), Emu(int((H - hh) / 2)), Emu(ww), Emu(hh))
bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(0), Emu(0), Emu(W), Emu(700000))
bar.fill.solid()
bar.fill.fore_color.rgb = rgb(WHITE)
bar.fill.transparency = 0.18
bar.line.fill.background()
bar.shadow.inherit = False
textbox(s, 560000, 120000, 10600000, 460000,
        [{"text": "全局逻辑数据模型", "size": 28, "bold": True, "color": DARK}],
        anchor=MSO_ANCHOR.MIDDLE)

# ---- 10 测试怎么组织 ----------------------------------------------------
s = content_page("测试怎么组织：两种分析方法")
p1 = res("../测试/图/图T-1_排课冲突决策表.png")
p2 = res("../测试/图/图T-2_边界值分析.png")
w1, h1 = pic_size(p1, 5500000, 3400000)
w2, h2 = pic_size(p2, 5500000, 3400000)
top1 = 1080000 + int((3400000 - h1) / 2)
top2 = 1080000 + int((3400000 - h2) / 2)
s.shapes.add_picture(p1, Emu(420000 + int((5500000 - w1) / 2)), Emu(top1), Emu(w1), Emu(h1))
s.shapes.add_picture(p2, Emu(6180000 + int((5500000 - w2) / 2)), Emu(top2), Emu(w2), Emu(h2))
caption(s, 420000, 4560000, 5500000, "图 T-1　排课冲突决策表")
caption(s, 6180000, 4560000, 5500000, "图 T-2　边界值分析")
textbox(s, 430310, 4960000, 11318680, 1500000, [
    {"text": "决策表：排课冲突有六项条件，组合起来六十多种情况，归并成七条规则，每条规则写一条用例",
     "size": 14.5, "bullet": True, "spacing": 1.45},
    {"text": "边界值：选取边界点、出界点、正常的点",
     "size": 14.5, "bullet": True, "spacing": 1.45, "before": 12},
])

# ---- 11 测试发现的问题与迭代 --------------------------------------------
s = content_page("测试发现的问题与迭代")
rows = [
    ("测试中发现的问题", "修复方式"),
    ("调课申请只有事由，记不下目标周次、节次与教室", "另立调课单承载目标时段，审批通过后停用原周段并登记新安排"),
    ("评教分值只按表级 0–100 校验，题目声明的分制管不住", "按题目分制加触发器校验，超界整次撤销"),
    ("同一成绩项可同时挂两条在办的查卷申请", "触发器限制同一成绩项至多一条在办申请"),
    ("缓考标记没有获准的缓考申请也能写入", "触发器要求缓考标记须以获准申请为依据"),
    ("成绩单视图漏了发布时间条件，未发布成绩被学生读到", "视图补上发布时间条件"),
    ("教室借用终审靠另写占用记录生效，撤销与到期需同步维护", "改为借用单审批状态通过即计入教室时间安排，撤销只改审批状态"),
]
shape = s.shapes.add_table(len(rows), 2, Emu(430310), Emu(940000), Emu(11318680), Emu(5700000))
tbl = shape.table
tbl.first_row = True
tbl.horz_banding = False
tbl.columns[0].width = Emu(4750000)
tbl.columns[1].width = Emu(6568680)
for ri, (a, b) in enumerate(rows):
    tbl.rows[ri].height = Emu(830000 if ri else 700000)
    for ci, text in enumerate((a, b)):
        cell = tbl.cell(ri, ci)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Emu(150000)
        cell.margin_right = Emu(120000)
        cell.margin_top = Emu(40000)
        cell.margin_bottom = Emu(40000)
        cell.fill.solid()
        if ri == 0:
            cell.fill.fore_color.rgb = rgb(BLUE)
        else:
            cell.fill.fore_color.rgb = rgb("F5F8FF" if ri % 2 else WHITE)
        tf = cell.text_frame
        tf.word_wrap = True
        fill_tf(tf, [{"text": text, "size": 12.5 if ri else 13.5,
                      "bold": ri == 0, "color": WHITE if ri == 0 else BODY,
                      "align": PP_ALIGN.LEFT, "spacing": 1.25}])

# ---- 12 谢谢大家 --------------------------------------------------------
s = clone_page(prs, 15, {2, 3, 6, 7, 16, 17, 18, 19})
pages.append(s)
t = find(s, 19)
t.left, t.top, t.width, t.height = Emu(2349591), Emu(2300000), Emu(7492819), Emu(1100000)
fill_tf(t.text_frame, [{"text": "谢谢大家", "size": 66, "bold": True, "color": WHITE,
                        "align": PP_ALIGN.CENTER}])
t.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
textbox(s, 1600000, 3500000, 9000000, 960000,
        [{"text": NAMES_1, "size": 15, "color": WHITE, "align": PP_ALIGN.CENTER, "spacing": 1.7},
         {"text": NAMES_2, "size": 15, "color": WHITE, "align": PP_ALIGN.CENTER, "spacing": 1.7}],
        anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- reorder
sldIdLst = prs.slides._sldIdLst
ids = list(sldIdLst)
new_ids = ids[-len(pages):]
for el in new_ids:
    sldIdLst.remove(el)
for el in new_ids:
    sldIdLst.append(el)
for el in ids[: len(ids) - len(pages)]:
    rId = el.get(qn("r:id"))
    prs.part.drop_rel(rId)
    sldIdLst.remove(el)

prs.save(OUTPUT)
print("saved", OUTPUT, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))
