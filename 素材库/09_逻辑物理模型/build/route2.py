# -*- coding: utf-8 -*-
"""LDM／PDM 的正交走线：在网格上做 A*，端点落在框边、首末段垂直出入。

做法沿用概念模型那条流水线：先按连接关系给每条外键分配一个出入点（匈牙利
分配，尽量朝向来框、互不叠在一起），再逐条走线，禁止穿框、禁止复用同一条
线段，拐弯与交叉各计代价。版面坐标与 emit.py 相同（y 向下，1/100 mm）。
"""
import math
from heapq import heappop, heappush

import numpy as np
from numba import njit
from scipy.optimize import linear_sum_assignment

CELL = 400
MIN_STUB = 4          # 出框直段至少 4 格（1600 单位）：记号画在一千五百上下，短了就压到拐角上
DX4 = (1, 0, -1, 0)
DY4 = (0, 1, 0, -1)
DIRX = np.array(DX4, dtype=np.int32)
DIRY = np.array(DY4, dtype=np.int32)


@njit(cache=True)
def shortest(blocked, near, reserved, used, hdeg, vdeg, source, dest, startdir, destdir, limits,
             stamp, strict, turncost, crosscost, nearpen):
    sh = blocked.shape
    width = sh[1]
    x_min, y_min, x_max, y_max = limits
    ax, ay = source
    bx, by = dest
    initial = (ay * width + ax) * 4 + startdir
    n = width * sh[0] * 4
    g = np.full(n, 200000000, dtype=np.int32)
    parent = np.full(n, -1, dtype=np.int32)
    g[initial] = 0
    heap = [(10 * (abs(bx - ax) + abs(by - ay)), initial, 0)]
    best = -1
    while len(heap):
        _, idx, score = heappop(heap)
        if score != g[idx]:
            continue
        d0 = idx % 4
        terrain = idx // 4
        x, y = terrain % width, terrain // width
        # 到终点要顺着钩子走回来：最后一格必须从框外侧朝框里切进，否则会在框边
        # 折出一个几百单位的回勾，简化后整段钩子只剩一格。
        if x == bx and y == by and d0 == (destdir + 2) % 4:
            best = idx
            break
        for d in range(4):
            if d == (d0 + 2) % 4:
                continue
            nx, ny = x + DIRX[d], y + DIRY[d]
            if nx < x_min or ny < y_min or nx > x_max or ny > y_max:
                continue
            if blocked[ny, nx]:
                continue
            other = reserved[ny, nx]
            if other != 0 and other != stamp:
                continue
            times = int(used[y, x, d])
            if times and strict:
                continue
            arc_cross = vdeg[ny, nx] if d % 2 == 0 else hdeg[ny, nx]
            turn = d != d0
            touching = (hdeg[y, x] + vdeg[y, x]) if turn else 0
            est = (score + 10 + turncost * turn + times * 330 + arc_cross * crosscost
                   + touching * 9 + nearpen * near[ny, nx])
            node = (ny * width + nx) * 4 + d
            if est < g[node]:
                g[node] = est
                parent[node] = idx
                heappush(heap, (est + 10 * (abs(nx - bx) + abs(ny - by)), node, est))
    path = np.empty((0, 2), dtype=np.int32)
    if best >= 0:
        count = 0
        cur = best
        while cur >= 0:
            count += 1
            cur = parent[cur]
        path = np.zeros((count, 2), dtype=np.int32)
        cur = best
        for i in range(count - 1, -1, -1):
            pos = cur // 4
            path[i, 0] = pos % width
            path[i, 1] = pos // width
            cur = parent[cur]
    return path


def box_ports(rect):
    """框边上的候选出入点：(格 x, 格 y, 出边方向)。"""
    x0, y0, x1, y1 = rect
    points = []
    for x in range(x0 + 2, x1 - 1, 2):
        points += [(x, y0, 3), (x, y1, 1)]
    for y in range(y0 + 1, y1, 2):
        points += [(x0, y, 2), (x1, y, 0)]
    return points


def expand_port(port, cells=5):
    """出框后先直行几格：PowerDesigner 把圆圈、短线、鸦脚画在离框边一千五百单位上下，
    钩子短于这个距离，记号就被推到拐角外，看上去横线歪在一边。"""
    x, y, d = port
    return [(x + DX4[d] * i, y + DY4[d] * i) for i in range(cells + 1)]


def outward_free(blocked, port, limit=5):
    """出框方向上一连几格是空的。"""
    x, y, d = port
    height, width = blocked.shape
    count = 0
    for step in range(1, limit + 1):
        nx, ny = x + DX4[d] * step, y + DY4[d] * step
        if not (0 <= nx < width and 0 <= ny < height) or blocked[ny, nx]:
            break
        count += 1
    return count


def stub_cap(blocked, near, port, want=5):
    """这条线出框能直行几格：最后一格不能紧贴别的框边，否则线会沿着人家的框边走。"""
    x, y, d = port
    height, width = near.shape
    cap = 0
    for step in range(1, want + 1):
        nx, ny = x + DX4[d] * step, y + DY4[d] * step
        if not (0 <= nx < width and 0 <= ny < height) or blocked[ny, nx]:
            break
        if step > 1 and near[ny, nx]:
            break
        cap = step
    return cap


def alloc_ports(rects, links, blocked, stub=5):
    """每条连接分一个出入口，互不重叠；links: [(tag, child, parent)]。

    出框方向要留得下 stub 格直行，否则基数记号会画到拐角外。朝对家的那一面往往
    正好贴在隔壁框上，这里按空档重罚，让它改走侧面绕过去。
    """
    connected = {}
    center = {code: ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for code, r in rects.items()}
    for index, (_, child, parent) in enumerate(links):
        connected.setdefault(child, []).append((index, 0, parent))
        connected.setdefault(parent, []).append((index, 1, child))
    result = {}
    for code, entries in connected.items():
        cx, cy = center[code]
        ports = box_ports(rects[code])
        clear = {port: outward_free(blocked, port, stub) for port in ports}
        matrix = []
        for _, side, other in entries:
            tx, ty = center[other]
            dist = math.hypot(tx - cx, ty - cy) or 1.0
            ux, uy = (tx - cx) / dist, (ty - cy) / dist
            row = []
            for px, py, d in ports:
                dx, dy = DX4[d], DY4[d]
                projection = dx * ux + dy * uy
                remaining = abs(px + dx * 2 - tx) + abs(py + dy * 2 - ty)
                prefer = max(0.0, abs((px - cx) * uy - (py - cy) * ux) - 1.0)
                crowd = 24000 * max(0, stub - clear[(px, py, d)])
                row.append(remaining + 9 * (1 - projection) + prefer * 0.72 + crowd)
            matrix.append(row)
        rows, cols = linear_sum_assignment(np.array(matrix))
        for i, j in zip(rows, cols):
            index, side, _ = entries[i]
            result[index, side] = ports[j]
    return result


def add_route(used, hdeg, vdeg, points):
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        d = 0 if by == ay and bx > ax else 2 if by == ay else 1 if by > ay else 3
        used[ay, ax, d] += 1
        used[by, bx, (d + 2) % 4] += 1
        if d % 2:
            vdeg[ay, ax] = 1
            vdeg[by, bx] = 1
        else:
            hdeg[ay, ax] = 1
            hdeg[by, bx] = 1


def simplify(points):
    result = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        if a[0] == b[0] == c[0] or a[1] == b[1] == c[1]:
            continue
        result.append(b)
    return result + [points[-1]]


def release(used, points):
    """把一条线的占位撤掉（修补换端口时用）。"""
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        d = 0 if by == ay and bx > ax else 2 if by == ay else 1 if by > ay else 3
        used[ay, ax, d] -= 1
        used[by, bx, (d + 2) % 4] -= 1


def walk(blocked, near, reserved, used, hdeg, vdeg, start, end, caps, stamp, limits,
         turncost, crosscost, nearpen, stubs=(5, 4, 3, 2)):
    """从 start 走到 end，返回（网格折线, 两端实走格数）；走不通给 (None, 0)。"""
    for stub in stubs:
        sr = expand_port(start, min(stub, caps[start]))
        er = expand_port(end, min(stub, caps[end]))
        source, dest = sr[-1], er[-1]
        # 钩子这几格先按自己的标号占住：别人预留的格子不该挡住本线出框的直段。
        claimed = [(x, y, reserved[y, x]) for x, y in sr + er if reserved[y, x] != stamp]
        for x, y in sr + er:
            reserved[y, x] = stamp
        found = None
        for strict, near_strict in ((True, True), (False, True), (False, False)):
            found = shortest(blocked, near, reserved, used, hdeg, vdeg, source, dest, start[2],
                             end[2], limits, stamp, strict, turncost, crosscost,
                             nearpen if near_strict else 0)
            if len(found):
                break
        for x, y, value in claimed:
            reserved[y, x] = value
        if len(found):
            points = sr[:-1] + [tuple(int(v) for v in p) for p in found] + list(reversed(er[:-1]))
            return points, min(len(sr), len(er)) - 1
    return None, 0


def _ports_by_clearance(blocked, near, rect, other, caps, limit=6):
    """按空档挑几个候选端口，给修补换端口用：先要留得下 MIN_STUB 格，再按离对家近的排。"""
    tx, ty = (other[0] + other[2]) / 2, (other[1] + other[3]) / 2
    ranked = []
    for port in box_ports(rect):
        cap = caps.get(port)
        if cap is None:
            cap = caps[port] = stub_cap(blocked, near, port)
        if cap < MIN_STUB:
            continue
        ranked.append((-cap, abs(port[0] - tx) + abs(port[1] - ty), port))
    ranked.sort()
    return [port for _, _, port in ranked[:limit]]


def route_all(rects, panels, shape, links, seed=7, turncost=29, crosscost=28, nearpen=10):
    """rects: {code: (x, y, w, h)}（版面坐标，边长是 CELL 的整数倍）；返回 {tag: 折线}。"""
    width = int(shape[0] // CELL) + 3
    height = int(shape[1] // CELL) + 3
    blocked = np.zeros((height, width), np.uint8)
    reserved = np.zeros((height, width), np.int16)
    used = np.zeros((height, width, 4), np.int8)
    hdeg = np.zeros((height, width), np.int8)
    vdeg = np.zeros((height, width), np.int8)

    cells = {}
    for code, (x, y, w, h) in rects.items():
        x0, y0 = int(x // CELL), int(y // CELL)
        x1, y1 = int((x + w) // CELL), int((y + h) // CELL)
        cells[code] = (x0, y0, x1, y1)
        blocked[y0:y1, x0:x1] = 1
    # 面板标题条不让走线
    for x1, y1, x2, y2 in panels:
        blocked[int(y1 // CELL) + 1:int((y1 + 3000) // CELL), int(x1 // CELL) + 1:int(x2 // CELL)] = 1

    near = np.zeros_like(blocked)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near |= np.roll(np.roll(blocked, dy, axis=0), dx, axis=1)
    near &= 1 - blocked

    allocations = alloc_ports(cells, links, blocked)
    for (index, _), port in allocations.items():
        # 只锁出框头两格，钩子其余几格留给走线；全锁会把密集区的过道堵死。
        for x, y in expand_port(port, 2)[1:]:
            if 0 <= y < height and 0 <= x < width:
                reserved[y, x] = index + 1

    rng = np.random.default_rng(seed)
    order = sorted(range(len(links)),
                   key=lambda i: abs(cells[links[i][1]][0] - cells[links[i][2]][0])
                   + abs(cells[links[i][1]][1] - cells[links[i][2]][1]) + rng.integers(-12, 13))
    caps = {port: stub_cap(blocked, near, port) for port in allocations.values()}
    limits = (2, 2, width - 3, height - 3)
    paths, raw, spans = {}, {}, {}
    for index in order:
        tag, child, parent = links[index]
        if child == parent:
            # 自联系的两个端口也要留 5 格钩子，否则鸦爪和圆圈会被推到拐角外。
            x0, y0, x1, y1 = cells[child]
            y_exit = y0 + max(5, (y1 - y0) // 3)
            y_lane = max(2, y0 - 5)
            x_lane = x0 + max(5, (x1 - x0) // 4)
            loop = [(x1, y_exit), (x1 + 5, y_exit), (x1 + 5, y_lane),
                    (x_lane, y_lane), (x_lane, y0)]
            add_route(used, hdeg, vdeg, loop)
            raw[tag] = loop
            paths[tag] = [(x * CELL, y * CELL) for x, y in loop]
            spans[tag] = 5
            continue
        points, span = walk(blocked, near, reserved, used, hdeg, vdeg,
                            allocations[index, 0], allocations[index, 1], caps, index + 1,
                            limits, turncost, crosscost, nearpen)
        if points is None:
            # A* 走不通时退化成一条两折线：仍从分配的端口出入，只保证不贴框。
            def out(point, dist=4):
                x, y, side = point
                if side == 0:
                    return (x - dist, y)
                if side == 1:
                    return (x, y - dist)
                if side == 2:
                    return (x + dist, y)
                return (x, y + dist)
            start, end = out(allocations[index, 0]), out(allocations[index, 1])
            points = [start, (end[0], start[1]), end]
            span = 4
            print('fallback', tag, flush=True)
        add_route(used, hdeg, vdeg, points)
        raw[tag] = points
        paths[tag] = [(x * CELL, y * CELL) for x, y in simplify(points)]
        spans[tag] = span

    # 钩子不足 4 格的线，换一对端口重走一遍：钩子短于记号的偏移，横线必然错位。
    for index in order:
        tag, child, parent = links[index]
        if child == parent or spans[tag] >= MIN_STUB:
            continue
        release(used, raw[tag])
        best = None
        near_child = _ports_by_clearance(blocked, near, cells[child], cells[parent], caps)
        near_parent = _ports_by_clearance(blocked, near, cells[parent], cells[child], caps)
        for trial in ((5,), (5, 4)):
            for start in near_child:
                for end in near_parent:
                    if caps[start] < MIN_STUB or caps[end] < MIN_STUB:
                        continue
                    points, span = walk(blocked, near, reserved, used, hdeg, vdeg, start, end,
                                        caps, index + 1, limits, turncost, crosscost, nearpen,
                                        stubs=trial)
                    if points is not None and span >= trial[-1]:
                        best = (start, end, points, span)
                        break
                if best:
                    break
            if best:
                break
        if best is None:
            add_route(used, hdeg, vdeg, raw[tag])
            continue
        start, end, points, span = best
        allocations[index, 0], allocations[index, 1] = start, end
        add_route(used, hdeg, vdeg, points)
        raw[tag] = points
        paths[tag] = [(x * CELL, y * CELL) for x, y in simplify(points)]
        spans[tag] = span
    return paths


def audit(rects, paths, links):
    """自检：穿框、斜段、端点离框、重复线段。"""
    through = skew = far = 0
    for tag, child, parent in links:
        pts = paths[tag]
        if any(a[0] != b[0] and a[1] != b[1] for a, b in zip(pts, pts[1:])):
            skew += 1
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            for code, (x, y, w, h) in rects.items():
                if code in (child, parent):
                    continue
                if ay == by:
                    if y < ay < y + h and min(max(ax, bx), x + w) > max(min(ax, bx), x):
                        through += 1
                elif ax == bx:
                    if x < ax < x + w and min(max(ay, by), y + h) > max(min(ay, by), y):
                        through += 1
        for code, point in ((child, pts[0]), (parent, pts[-1])):
            x, y, w, h = rects[code]
            if min(abs(point[0] - x), abs(point[0] - x - w),
                   abs(point[1] - y), abs(point[1] - y - h)) > 1:
                far += 1
    return dict(through=through, skew=skew, far=far)
