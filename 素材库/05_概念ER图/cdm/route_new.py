
from __future__ import annotations
from pathlib import Path
from collections import defaultdict, Counter
from itertools import combinations
from heapq import heappop, heappush
import math
import re
import sys
import json
import xml.etree.ElementTree as ET
import numpy as np
from scipy.optimize import linear_sum_assignment
from numba import njit

SOURCE_DIR = Path(__file__).resolve().parent
MODEL_SPEC = SOURCE_DIR / 'model' / 'model.py'
sys.path.insert(0, str(MODEL_SPEC.parent))
import engine
NS = {'a':'attribute','c':'collection','o':'object'}
A, C, O = ('{'+NS[k]+'}' for k in ('a','c','o'))
UNIT = 400
MARGIN = 11
TITLE = '教务系统概念数据模型 · 全局 E-R 图'
LEGEND = '蓝线跨域　灰线域内　圆圈：可选　短线：一　鸦脚：多　D：识别依赖'
PANEL_TITLE={
    'ORG':'① 组织与人员','KC':'② 课程与选课','CJ':'③ 成绩管理','KS':'④ 考试管理',
    'XJ':'⑤ 学籍管理','ZY':'⑥ 教室与时间资源','BS':'⑦ 毕业设计','PJ':'⑧ 评教管理','HUB':'⑨ 审批与审计',
}
FILL={'ORG':'#e6f0fa','KC':'#fff1d3','CJ':'#e0edf9','KS':'#eee8f8','XJ':'#e6f2e3',
      'ZY':'#e9eef2','BS':'#fbe9df','PJ':'#f7e7ed','HUB':'#e6efef'}
BORDER={'ORG':'#7390aa','KC':'#a68952','CJ':'#6283a0','KS':'#8f79a7','XJ':'#709273',
        'ZY':'#788995','BS':'#b78268','PJ':'#ad758d','HUB':'#679390'}
CROSS='#345a78'
INNER='#657581'

def entity_ports(r):
    x0,y0,x1,y1=r
    p=[]
    for x in range(x0+2,x1-1,2):
        p += [(x,y0,3),(x,y1,1)]
    for y in range(y0+1,y1,2):
        p += [(x0,y,2),(x1,y,0)]
    return p

def alloc_ports(rects, rels):
    connected=defaultdict(list)
    center={c:((r[0]+r[2])/2,(r[1]+r[3])/2) for c,r in rects.items()}
    for i,r in enumerate(rels):
        connected[r.a].append((i,0,r.b))
        connected[r.b].append((i,1,r.a))
    result={}
    for code,links in connected.items():
        cx,cy=center[code]
        ports=entity_ports(rects[code])
        matrix=[]
        for _,side,other in links:
            tx,ty=center[other]
            if code==other:
                tx,ty=cx+(3 if side else -3),cy-9
            dist=math.hypot(tx-cx,ty-cy)
            ux,uy=(tx-cx)/dist,(ty-cy)/dist
            row=[]
            for px,py,d in ports:
                dx,dy=DX4[d],DY4[d]
                # Penalize exiting away from the target and crowding at a corner.
                projection=(dx*ux+dy*uy)
                px2,py2=px+dx*4,py+dy*4
                remaining=abs(px2-tx)+abs(py2-ty)
                prefer=max(0,abs((px-cx)*uy-(py-cy)*ux)-1.0)
                if code==other:
                    val=abs(px-tx)+abs(py-ty)+12*(d!=3)+prefer*.45
                else:
                    val=remaining+9*(1-projection)+prefer*.72
                row.append(val)
            matrix.append(row)
        ii,jj=linear_sum_assignment(np.array(matrix))
        if len(ii)!=len(links): raise ValueError((code,len(links),len(ports)))
        for i,j in zip(ii,jj):
            idx,side,_=links[i]
            result[idx,side]=ports[j]
    return result

DX4=(1,0,-1,0)
DY4=(0,1,0,-1)
DIRX=np.array(DX4,dtype=np.int32)
DIRY=np.array(DY4,dtype=np.int32)

@njit(cache=True)
def shortest(blocked, reserved, used, hdeg, vdeg, zone, source, dest, startdir, enddir, limits,
             stamp, mode, aa, bb, strict, turncost, crosscost):
    sh=blocked.shape
    width=sh[1]
    x_min,y_min,x_max,y_max=limits
    ax,ay=source
    bx,by=dest
    initial=(ay*width+ax)*4+startdir
    n=width*sh[0]*4
    g=np.full(n,200000000,dtype=np.int32)
    parent=np.full(n,-1,dtype=np.int32)
    g[initial]=0
    heap=[(10*(abs(bx-ax)+abs(by-ay)),initial,0)]
    best=-1
    while len(heap):
        _,idx,score=heappop(heap)
        if score!=g[idx]:
            continue
        d0=idx%4
        terrain=idx//4
        x,y=terrain%width,terrain//width
        if x==bx and y==by:
            if d0 != enddir:
                best=idx
                break
        for d in range(4):
            if d==(d0+2)%4:continue
            nx,ny=x+DIRX[d],y+DIRY[d]
            if nx<x_min or ny<y_min or nx>x_max or ny>y_max:continue
            if blocked[ny,nx]:continue
            other=reserved[ny,nx]
            if other!=0 and other!=stamp:continue
            times=int(used[y,x,d])
            if times and strict: continue
            new_region=zone[ny,nx]
            extra=0
            if mode==1 and new_region and new_region!=aa and new_region!=bb:
                extra=5
            arc_cross=(vdeg[ny,nx] if d%2==0 else hdeg[ny,nx])
            prev_cross=(vdeg[y,x] if d0%2==0 else hdeg[y,x])
            turn = d!=d0
            touching = (hdeg[y,x]+vdeg[y,x]) if turn else 0
            # Cheap aisle travel; penalize bends and true crossovers separately.
            est=score+10+extra+turncost*turn+times*330+arc_cross*crosscost+touching*9
            # Avoid approaching the end opposite its final intake.
            if nx==bx and ny==by and d==enddir: est+=75
            node=(ny*width+nx)*4+d
            if est<g[node]:
                g[node]=est
                parent[node]=idx
                key=est+10*(abs(nx-bx)+abs(ny-by))
                heappush(heap,(key,node,est))
    path=np.empty((0,2),dtype=np.int32)
    if best>=0:
        count=0
        cur=best
        while cur>=0:
            count+=1
            cur=parent[cur]
        path=np.zeros((count,2),dtype=np.int32)
        cur=best
        for i in range(count-1,-1,-1):
            pos=cur//4
            path[i,0]=pos%width
            path[i,1]=pos//width
            cur=parent[cur]
    return path

def expand_port(p, stub=5):
    # 出框后先直行 stub 个版面单位（默认 5 个 = 2000 个 CDM 单位）：PowerDesigner 的
    # 基数记号沿线段画在离框边约 1500 单位处，钩子短于这个距离时圆圈、短线会被推到拐角外。
    x,y,d=p
    return [(x+DX4[d]*i,y+DY4[d]*i) for i in range(stub+1)]

def add_route(used,hdeg,vdeg,pts):
    for (a,b),(x,y) in zip(pts,pts[1:]):
        d=DX4.index(x-a) if y==b else (1 if y>b else 3)
        if y==b: d=0 if x>a else 2
        used[b,a,d]+=1
        used[y,x,(d+2)%4]+=1
        if d%2:
            vdeg[b,a]=1
            vdeg[y,x]=1
        else:
            hdeg[b,a]=1
            hdeg[y,x]=1

def simplify(pts):
    q=[pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        if a[0]==b[0]==c[0] or a[1]==b[1]==c[1]:continue
        q.append(b)
    return q+[pts[-1]]

def routes_for(rects, panels, shape, model, seed, turncost=29, crosscost=28):
    width,height=shape
    blocked=np.zeros((height+1,width+1),np.uint8)
    zone=np.zeros((height+1,width+1),np.int8)
    reserved=np.zeros((height+1,width+1),np.int16)
    used=np.zeros((height+1,width+1,4),np.int8)
    hdeg=np.zeros(blocked.shape,np.int8)
    vdeg=np.zeros(blocked.shape,np.int8)
    zones={d:i+1 for i,d in enumerate(panels)}
    for d,(x,y,w,h) in panels.items():
        zone[y:h+1,x:w+1]=zones[d]
        blocked[y+1:y+6,x+2:w-1]=1
    for x,y,r,b in rects.values():
        blocked[y:b+1,x:r+1]=1
    blocked[2:9,MARGIN:width-MARGIN]=1
    rs=model.rels
    allocations=alloc_ports(rects,rs)
    for (idx,side),p in allocations.items():
        for x,y in expand_port(p)[1:]:
            reserved[y,x]=idx+1
    paths={}
    local=[]
    cross=[]
    for i,r in enumerate(rs):
        a,b=rects[r.a],rects[r.b]
        dist=abs(a[0]-b[0])+abs(a[1]-b[1])
        da,db=model.entities[r.a].domain,model.entities[r.b].domain
        (local if da==db else cross).append((i,dist,da,db))
    rng=np.random.default_rng(seed)
    def rank(es,weights,reverse=False):
        return sorted(es,key=lambda e:(-1 if reverse else 1)*e[1]+rng.integers(-weights,weights+1))
    hard=0
    def rel_index(a, b, name):
        for i, r in enumerate(rs):
            if {r.a, r.b} == {a, b} and r.name == name:
                return i
        raise KeyError((a, b, name))

    # 占用表横跨三个域，凡与它相连的联系都要穿过 ZY 面板间的走线带；
    # 其中排课占用与教室占用画成一条水平直线，端口取三框重叠的中间高度。
    route_ids = tuple(i for i, r in enumerate(rs)
                      if 'TIMESLOT_OCCUPANCY' in (r.a, r.b))
    straight_ids = (rel_index('CLASS_SESSION', 'TIMESLOT_OCCUPANCY', '排课占用'),
                    rel_index('TIMESLOT_OCCUPANCY', 'ROOM', '占用'))
    wall=blocked.copy()
    if False:
        for yy in range(panels['ZY'][1]-2,panels['ZY'][3]+3):
            wall[yy, MARGIN-1:]=1
    else:
        blocked[:17,:]=1
    for idx,dist,da,db in rank(local,12)+[z for z in rank(cross,35) if z[0] in route_ids]+[z for z in rank(cross,35) if z[0] not in route_ids]:
        if idx in straight_ids:
            continue
        map_=wall if idx in route_ids else blocked
        start,end=allocations[idx,0],allocations[idx,1]
        if da==db and panels:
            px,py,rx,ry=panels[da]
            limits=(px+1,py+5,rx-1,ry-1)
        else:
            limits=(3,9,width-3,height-3)
        rst=[]
        # 排课占用与教室占用两条线要求是一根直线（没有拐角），不需要出框钩子。
        for stub in ((2,) if idx in straight_ids else (5,4,3,2)):
            sr,er=expand_port(start,stub),expand_port(end,stub)
            xa,ya=sr[-1]; xb,yb=er[-1]
            rst=shortest(map_,reserved,used,hdeg,vdeg,zone,
                         (xa,ya),(xb,yb),start[2],end[2],limits,idx+1,int(da!=db),
                         zones.get(da,0),zones.get(db,0),True,turncost,crosscost)
            if len(rst)==0:
                rst=shortest(map_,reserved,used,hdeg,vdeg,zone,
                         (xa,ya),(xb,yb),start[2],end[2],(2,9,width-2,height-2),idx+1,int(da!=db),
                         zones.get(da,0),zones.get(db,0),True,turncost,crosscost)
            if len(rst)==0:
                rst=shortest(map_,reserved,used,hdeg,vdeg,zone,
                         (xa,ya),(xb,yb),start[2],end[2],(2,9,width-2,height-2),idx+1,int(da!=db),
                         zones.get(da,0),zones.get(db,0),False,turncost,crosscost)
                if len(rst): hard+=1
            if len(rst): break
        if len(rst)==0: raise RuntimeError(('unrouted',rs[idx],allocations[idx,0],allocations[idx,1]))
        pts=sr[:-1]+[tuple(map(int,x)) for x in rst]+list(reversed(er[:-1]))
        add_route(used,hdeg,vdeg,pts)
        paths[idx]=simplify(pts)
    if panels:
        # 排课占用与教室占用两条线在版面里共用一根水平线（不留拐角）：端口取三框重叠的中间高度。
        straight=straight_ids
        boxes=[rects[rs[i].a] for i in straight]+[rects[rs[i].b] for i in straight]
        ylo=max(min(b[1],b[3]) for b in boxes)
        yhi=min(max(b[1],b[3]) for b in boxes)
        y=(ylo+yhi)//2
        for i in straight:
            ra,rb=rects[rs[i].a],rects[rs[i].b]
            xa,xb=(ra[0],rb[2]) if ra[0]>rb[0] else (ra[2],rb[0])
            paths[i]=[(xa,y),(xb,y)]
    unique_cross=int(((hdeg>0)&(vdeg>0)).sum())
    # Turns generate both directional marks. Score shared crossings independently below.
    return paths,hard

def segments(r):
    return zip(r,r[1:])

def compare_geometry(rects, paths):
    crosses=overlap=through=outside_ports=0
    length=bends=0
    for k,path in paths.items():
        length+=sum(abs(a[0]-b[0])+abs(a[1]-b[1]) for a,b in segments(path))
        bends+=len(path)-2
        for a,b in segments(path):
            for x0,y0,x1,y1 in rects.values():
                if a[1]==b[1]:
                    through+=int(y0<a[1]<y1 and min(max(a[0],b[0]),x1)>max(min(a[0],b[0]),x0))
                elif a[0]==b[0]:
                    through+=int(x0<a[0]<x1 and min(max(a[1],b[1]),y1)>max(min(a[1],b[1]),y0))
    for ka,kb in combinations(paths,2):
        for a,b in segments(paths[ka]):
            for c,d in segments(paths[kb]):
                horizontal=a[1]==b[1]
                other=c[1]==d[1]
                if horizontal and other:
                    if a[1]==c[1]:
                        overlap+=max(0,min(max(a[0],b[0]),max(c[0],d[0]))-max(min(a[0],b[0]),min(c[0],d[0])))
                elif not horizontal and not other:
                    if a[0]==c[0]:
                        overlap+=max(0,min(max(a[1],b[1]),max(c[1],d[1]))-max(min(a[1],b[1]),min(c[1],d[1])))
                else:
                    (e,f),(g,h)=((a,b),(c,d)) if horizontal else ((c,d),(a,b))
                    if (min(e[0],f[0]) < g[0] < max(e[0],f[0]) and min(g[1],h[1]) < e[1] < max(g[1],h[1])):
                        crosses+=1
    return {'crossings':crosses,'shared_segment':overlap,'box_hits':through,'bends':bends,'length':length}

def native_rect(r):
    x,y,z,t=(int(v*UNIT) for v in r)
    return f'(({x},{SHEET_Y-y}),({z},{SHEET_Y-t}))'

def native_bounds(pts,pad=110):
    return f'(({min(p[0] for p in pts)*UNIT-pad},{SHEET_Y-min(p[1] for p in pts)*UNIT+pad}),' \
           f'({max(p[0] for p in pts)*UNIT+pad},{SHEET_Y-max(p[1] for p in pts)*UNIT-pad}))'

def points(path):
    return '('+','.join(f'({x*UNIT},{SHEET_Y-y*UNIT})' for x,y in path)+')'

def bgr(hex_):
    return str(int(hex_[5:7]+hex_[3:5]+hex_[1:3],16))

def put(node,k,v):
    tag=A+k
    child=node.find(tag)
    if child is None:
        child=ET.SubElement(node,tag)
    child.text=str(v)

def make_annotation(symbols,index,id_,kind,rect,label,line,fill,font,panel=False):
    el=ET.Element(O+kind,{'Id':id_})
    values={'Rect':native_rect(rect), 'TextStyle':4130, 'AutoAdjustToText':0,
            'LineColor':bgr(line),'FillColor':bgr(fill),'ShadowColor':16777215,
            'FontName':font,'BrushStyle':4 if panel else 0}
    if panel: values['BaseSymbol.Flags']=4
    if label: values={'Text':label,**values}
    for k,v in values.items(): put(el,k,v)
    symbols.insert(index,el)

def serialize(original,payload,symbol_delta):
    # Write the modified diagram block only. All model definitions and ten detail diagrams stay byte-identical.
    for k,v in NS.items(): ET.register_namespace(k,v)
    body=ET.tostring(payload,encoding='unicode')
    body=re.sub(r'^<o:ConceptualDiagram[^>]*>', '<o:ConceptualDiagram Id="oDG_GLOBAL">', body, count=1)
    sep='\r\n' if b'\r\n' in original[:200] else '\n'
    body=body.replace('\n',sep)
    re_global=rb'<o:ConceptualDiagram Id="oDG_GLOBAL">.*?</o:ConceptualDiagram>'
    final,n=re.subn(re_global,lambda _:body.encode('utf-8'),original,count=1,flags=re.S)
    assert n==1
    final=re.sub(rb'Symbols="(\d+)"',lambda m:f'Symbols="{int(m[1])+symbol_delta}"'.encode(),final,count=1)
    return final

def write_native(src, dst, chosen, model):
    global SHEET_Y
    SHEET_Y=chosen['shape'][1]*UNIT
    orig=src.read_bytes()
    root=ET.fromstring(orig)
    m=root.find('.//o:Model',NS)
    diagram=m.find('c:ConceptualDiagrams/o:ConceptualDiagram[@Id="oDG_GLOBAL"]',NS)
    symbols=diagram.find(C+'Symbols')
    entities={e.get('Id'):e.findtext(A+'Code') for e in m.findall('c:Entities/o:Entity',NS)}
    rel_index={r.get('Id'):i for i,r in enumerate(m.findall('c:Relationships/o:Relationship',NS))}
    map_box={}
    for el in symbols.findall(O+'EntitySymbol'):
        code=entities[el.find('c:Object/o:Entity',NS).get('Ref')]
        map_box[el.get('Id')]=code
        r=chosen['rects'][code]
        d=model.entities[code].domain
        put(el,'Rect',native_rect(r))
        put(el,'ShadowStyle',0)
        put(el,'AutoAdjustToText',0)
        put(el,'FillColor',bgr(FILL[d]))
        put(el,'LineColor',bgr(BORDER[d]))
    for el in symbols.findall(O+'RelationshipSymbol'):
        i=rel_index[el.find('c:Object/o:Relationship',NS).get('Ref')]
        r=model.rels[i]
        a=map_box[el.find('c:SourceSymbol/o:EntitySymbol',NS).get('Ref')]
        b=map_box[el.find('c:DestinationSymbol/o:EntitySymbol',NS).get('Ref')]
        assert (a,b) in {(r.a,r.b),(r.b,r.a)}
        pts=chosen['paths'][i]
        if (a,b)!=(r.a,r.b): pts=pts[::-1]
        put(el,'Rect',native_bounds(pts))
        put(el,'ListOfPoints',points(pts))
        put(el,'LineColor',bgr(CROSS if model.entities[r.a].domain!=model.entities[r.b].domain else INNER))
    w,h=chosen['shape']
    put(diagram,'PaperSize',f'({w*UNIT},{h*UNIT})')
    display=diagram.findtext(A+'DisplayPreferences')
    display=display.replace('Activate automatic link routing=Yes','Activate automatic link routing=No')
    display=display.replace('Show Page Delimiter=Yes','Show Page Delimiter=No')
    display=display.replace('Adjust to text=Yes','Adjust to text=No')
    display=display.replace('Relationship.Entity1ToEntity2RoleCardinality=Yes','Relationship.Entity1ToEntity2RoleCardinality=No')
    display=display.replace('Relationship.Entity2ToEntity1RoleCardinality=Yes','Relationship.Entity2ToEntity1RoleCardinality=No')
    display=display.replace('Entity.Attributes._Columns=Stereotype IdentifierIndicator DomainOrDataType NullIndicator','Entity.Attributes._Columns=')
    display=display.replace('Entity.Identifiers=Yes','Entity.Identifiers=No')
    put(diagram,'DisplayPreferences',display)
    # Native comments and colored bands are presentation-only symbols.
    for d,(x,y,xx,yy) in chosen['panels'].items():
        make_annotation(symbols,0,'oBG_GLOBAL_'+d,'RectangleSymbol',(x,y,xx,yy),'',BORDER[d],'#ffffff','Microsoft YaHei,11,B',True)
    psm=len(symbols)
    for d,(x,y,xx,yy) in chosen['panels'].items():
        make_annotation(symbols,psm,'oTITLE_GLOBAL_'+d,'RectangleSymbol',(x+2,y+1,xx-2,y+5),PANEL_TITLE[d],BORDER[d],FILL[d],'Microsoft YaHei,12,B')
        psm+=1
    make_annotation(symbols,psm,'oGLOBAL_TITLE','RectangleSymbol',(MARGIN,2,MARGIN+92,8),TITLE,'#203a56','#ffffff','Microsoft YaHei,18,B')

    dst.write_bytes(serialize(orig,diagram,20))
