#!/usr/bin/env python3
# Grid router for whatever is still unconnected after the scripted routing
# (route4.py prep + channels.py).  Freerouting 2.x would not finish these, so
# this does a plain A* maze route on a 0.1 mm grid over F.Cu and B.Cu, one
# ratsnest edge at a time, keeping the board's clearances.  Inner layers are
# planes and are never routed.  Written by Claude at Bob Drzyzgula's direction.
# MIT license.
#
#   python3 tools/gridroute.py [board.kicad_pcb]
import os, sys, math, heapq
import numpy as np
import pcbnew
from scipy.ndimage import distance_transform_edt
from matplotlib.path import Path

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
TOMM = pcbnew.ToMM
MM = lambda v: pcbnew.FromMM(float(v))
G = 0.1                       # grid pitch, mm
N = 2000                      # 200 mm / G
MARGIN = 0.09                 # raster error allowance
POWER = {'VBUS_PD', 'VBUS_FUSED', 'PD_SRC', 'VIN_PD', '5V_BUCK', '+5V', 'SW_5V', 'SW_3V3', 'VCC_LED', 'VCC_LED_ADC'}
VIA_D, VIA_DRILL = 0.6, 0.3
VIA_COST = 25.0               # in grid steps
TURN_COST = 2.0
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)

WIDE = {'VBUS_PD', 'VBUS_FUSED', 'PD_SRC', 'VIN_PD'}          # 3 A polyfuse path: as wide as will fit
WIDTHS = {'wide': [1.2, 0.8, 0.6, 0.4], 'pow': [0.6, 0.4], 'sig': [0.2]}

def cells_box(x0, y0, x1, y1):
    i0, i1 = max(0, int(math.floor(y0 / G))), min(N, int(math.ceil(y1 / G)) + 1)
    j0, j1 = max(0, int(math.floor(x0 / G))), min(N, int(math.ceil(x1 / G)) + 1)
    return i0, i1, j0, j1

def paint(li, mask, i0, j0, code, power):
    sub = own[li][i0:i0 + mask.shape[0], j0:j0 + mask.shape[1]]
    clash = mask & (sub >= 0) & (sub != code)
    sub[mask] = code
    sub[clash] = -2
    if power: pw[li][i0:i0 + mask.shape[0], j0:j0 + mask.shape[1]] |= mask

def paint_seg(li, x1, y1, x2, y2, w, code, power):
    r = w / 2
    i0, i1, j0, j1 = cells_box(min(x1, x2) - r, min(y1, y2) - r, max(x1, x2) + r, max(y1, y2) + r)
    yy, xx = np.mgrid[i0:i1, j0:j1] * G
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = np.zeros_like(xx) if L == 0 else np.clip(((xx - x1) * dx + (yy - y1) * dy) / L, 0, 1)
    d = np.hypot(xx - x1 - t * dx, yy - y1 - t * dy)
    paint(li, d <= r, i0, j0, code, power)

def init():
    global b, own, pw, padm, viam, innerz
    b = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    innerz = {}            # net code -> cells where a via lands inside that net's inner-layer zone
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() in ('GND', '+3V3', ''): continue
        for L in (pcbnew.In1_Cu, pcbnew.In2_Cu):
            if not z.IsOnLayer(L): continue
            ps = z.GetFilledPolysList(L)
            m = innerz.setdefault(z.GetNetCode(), np.zeros((N, N), bool))
            for k in range(ps.OutlineCount()):
                ol = ps.Outline(k)
                pts = np.array([(TOMM(ol.CPoint(q).x), TOMM(ol.CPoint(q).y)) for q in range(ol.PointCount())])
                i0, i1, j0, j1 = cells_box(pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())
                yy, xx = np.mgrid[i0:i1, j0:j1] * G
                m[i0:i1, j0:j1] |= Path(pts).contains_points(np.c_[xx.ravel(), yy.ravel()]).reshape(xx.shape)
    for c in innerz:
        innerz[c] = distance_transform_edt(innerz[c]) * G >= VIA_D / 2 + 0.3
    own = [np.full((N, N), -1, np.int32) for _ in LAYERS]   # net code of copper per cell
    pw = [np.zeros((N, N), bool) for _ in LAYERS]           # copper belongs to a power net
    padm = np.zeros((N, N), bool)                           # any pad copper (for via placement)
    viam = np.zeros((N, N), bool)                           # layer-joining copper (PTH pads, vias)
    for o in own:
        e = int(0.4 / G)
        o[:e, :] = o[-e:, :] = o[:, :e] = o[:, -e:] = -3
    for fp in b.GetFootprints():
        for p in fp.Pads():
            code = p.GetNetCode()
            net = p.GetNetname()
            for li, L in enumerate(LAYERS):
                if not p.IsOnLayer(L) and p.GetDrillSize().x == 0: continue
                ps = pcbnew.SHAPE_POLY_SET()
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or not p.IsOnLayer(L):
                    code = -3              # bare hole, no copper: hole clearance (0.25) applies
                    p.TransformHoleToPolygon(ps, MM(0.1), MM(0.005))
                else:
                    p.TransformShapeToPolygon(ps, L, 0, MM(0.005))
                for k in range(ps.OutlineCount()):
                    ol = ps.Outline(k)
                    pts = np.array([(TOMM(ol.CPoint(m).x), TOMM(ol.CPoint(m).y)) for m in range(ol.PointCount())])
                    i0, i1, j0, j1 = cells_box(pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())
                    yy, xx = np.mgrid[i0:i1, j0:j1] * G
                    m = Path(pts).contains_points(np.c_[xx.ravel(), yy.ravel()], radius=0.0).reshape(xx.shape)
                    paint(li, m, i0, j0, code, net in POWER)
                    padm[i0:i1, j0:j1] |= m
                    if p.GetDrillSize().x > 0: viam[i0:i1, j0:j1] |= m

    for t in b.GetTracks():
        code, net = t.GetNetCode(), t.GetNetname()
        if t.GetClass() == 'PCB_VIA':
            x, y, w = TOMM(t.GetPosition().x), TOMM(t.GetPosition().y), TOMM(t.GetWidth())
            for li in range(2): paint_seg(li, x, y, x, y, w, code, net in POWER)
            i, j = int(round(y / G)), int(round(x / G)); viam[i - 2:i + 3, j - 2:j + 3] = True
        else:
            if t.GetLayer() not in LAYERS: continue
            li = LAYERS.index(t.GetLayer())
            paint_seg(li, TOMM(t.GetStart().x), TOMM(t.GetStart().y), TOMM(t.GetEnd().x), TOMM(t.GetEnd().y),
                      TOMM(t.GetWidth()), code, net in POWER)

    # keep routing out of the proto grids' interiors (tracks hidden between the
    # holes would be in the way of anyone building there); the outer ring of
    # pads, where the rails and buses are fed, stays reachable
    for fp in b.GetFootprints():
        if not fp.GetReference().startswith('PROTO'): continue
        xs = [TOMM(p.GetPosition().x) for p in fp.Pads()]; ys = [TOMM(p.GetPosition().y) for p in fp.Pads()]
        i0, i1, j0, j1 = cells_box(min(xs) + 1.27, min(ys) + 1.27, max(xs) - 1.27, max(ys) - 1.27)
        for o in own:
            sub = o[i0:i1, j0:j1]; sub[sub == -1] = -3

# ---------------------------------------------------------------- ratsnest
RATS = r"""
import sys, re, os, json, tempfile, pcbnew
b2 = pcbnew.LoadBoard(sys.argv[1])
codes = {p.GetNetname(): p.GetNetCode() for fp in b2.GetFootprints() for p in fp.Pads()}
pcbnew.ZONE_FILLER(b2).Fill(b2.Zones())
rpt = tempfile.mktemp(suffix='.rpt')
pcbnew.WriteDRCReport(b2, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
out = []
for blk in open(rpt).read().split('\n['):
    if not blk.startswith('unconnected_items'): continue
    it = re.findall(r'@\(([\d.]+) mm, ([\d.]+) mm\): .*?\[([^\]]+)\]', blk)
    if len(it) != 2 or it[0][2] != it[1][2]: continue
    out.append((it[0][2], codes[it[0][2]], float(it[0][0]), float(it[0][1]), float(it[1][0]), float(it[1][1])))
os.remove(rpt)
print('JSON' + json.dumps(out))
"""

def ratsnest():
    """Unconnected pairs from KiCad's DRC (in a subprocess)."""
    import subprocess, json
    r = subprocess.run([sys.executable, '-c', RATS, PCB], capture_output=True, text=True)
    line = [l for l in r.stdout.splitlines() if l.startswith('JSON')][0]
    return [tuple(e) for e in json.loads(line[4:])]

DIRS = [(0, 1, 1.0), (1, 1, 1.4142), (1, 0, 1.0), (1, -1, 1.4142), (0, -1, 1.0), (-1, -1, 1.4142), (-1, 0, 1.0), (-1, 1, 1.4142)]

def route(net, code, ax, ay, zx, zy, w, pad=12.0):
    clr = 0.25 if net in POWER else 0.2
    x0, x1 = max(0, min(ax, zx) - pad), min(200, max(ax, zx) + pad)
    y0, y1 = max(0, min(ay, zy) - pad), min(200, max(ay, zy) + pad)
    i0, i1, j0, j1 = cells_box(x0, y0, x1, y1)
    H, W = i1 - i0, j1 - j0
    okt, okv, mine = [], [], []
    for li in range(2):
        o = own[li][i0:i1, j0:j1]
        foreign = (o != -1) & (o != code)
        fp_ = foreign & pw[li][i0:i1, j0:j1]
        fo_ = foreign & ~pw[li][i0:i1, j0:j1]
        dP = distance_transform_edt(~fp_) * G if fp_.any() else np.full((H, W), 99.0)
        dO = distance_transform_edt(~fo_) * G if fo_.any() else np.full((H, W), 99.0)
        okt.append((dP >= w / 2 + 0.25 + MARGIN) & (dO >= w / 2 + max(clr, 0.2) + MARGIN))
        okv.append((dP >= VIA_D / 2 + 0.25 + MARGIN) & (dO >= VIA_D / 2 + max(clr, 0.2) + MARGIN))
        mine.append(o == code)
    dpad = distance_transform_edt(~padm[i0:i1, j0:j1]) * G
    via_ok = okv[0] & okv[1] & (dpad >= VIA_D / 2 + 0.2)
    def ends(x, y):
        s = []
        ci, cj = int(round(y / G)) - i0, int(round(x / G)) - j0
        for li in range(2):
            for di in range(-3, 4):
                for dj in range(-3, 4):
                    i, j = ci + di, cj + dj
                    if 0 <= i < H and 0 <= j < W and mine[li][i, j]:
                        s.append((li, i, j))
        return s
    from scipy.ndimage import label
    lab = [label(mine[li], structure=np.ones((3, 3)))[0] for li in range(2)]
    # union F/B components through vias and PTH pads
    off = lab[0].max() + 1
    parent = list(range(off + lab[1].max() + 1))
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    vm = viam[i0:i1, j0:j1] & mine[0] & mine[1]
    for a_, b_ in set(zip(lab[0][vm].tolist(), (lab[1][vm] + off).tolist())):
        parent[find(a_)] = find(b_)
    comp = lambda li, i, j: find(lab[li][i, j] + (off if li else 0))
    S, T = ends(ax, ay), ends(zx, zy)
    if not S and T:
        S, T = T, S; ax, ay, zx, zy = zx, zy, ax, ay
    if not S: return None, 'no start copper'
    scomp = {comp(*s_) for s_ in S}
    iz = innerz.get(code)
    izw = iz[i0:i1, j0:j1] & via_ok if iz is not None else np.zeros((H, W), bool)
    if not T:      # e.g. the far end is a zone on an inner layer: aim for any other piece of the net
        T = [(li, i, j) for li in range(2) for i, j in zip(*np.nonzero(mine[li])) if comp(li, i, j) not in scomp]
        if not T and not izw.any(): return None, 'no target copper'
    # start/finish anywhere on the whole connected piece of copper at each end
    def grow(seeds, comps):
        cs = {comp(*q) for q in seeds}
        out = [(li, i, j) for li in range(2) for i, j in zip(*np.nonzero(mine[li])) if comp(li, i, j) in cs]
        return out if len(out) < 40000 else seeds
    S0 = S
    S = grow(S, None)
    if T: T = grow(T, None)
    T = [t_ for t_ in T if comp(*t_) not in scomp]
    S = [s_ for s_ in S if okt[s_[0]][s_[1], s_[2]]] or (S0 if w <= 0.2 else [])
    T = [t_ for t_ in T if okt[t_[0]][t_[1], t_[2]]] or (T if w <= 0.2 else [])
    if T: izw = np.zeros_like(izw)
    if not S or (not T and not izw.any()): return None, 'endpoints too tight'
    if not T:      # land in the inner-zone piece nearest the far end, not just any piece
        ii, jj = np.nonzero(izw); k = np.argmin((ii - (zy / G - i0)) ** 2 + (jj - (zx / G - j0)) ** 2)
        zl = label(izw, structure=np.ones((3, 3)))[0]
        izw = zl == zl[ii[k], jj[k]]
        zx, zy = (jj[k] + j0) * G, (ii[k] + i0) * G
    Tset = set(T)
    ti, tj = int(round(zy / G)) - i0, int(round(zx / G)) - j0
    WGT = 1.0 if math.hypot(ax - zx, ay - zy) < 15 else 1.4 if pad < 30 else 2.0
    def h(i, j):
        di, dj = abs(i - ti), abs(j - tj)
        return WGT * (max(di, dj) + 0.4142 * min(di, dj))
    passable = [okt[li].copy() for li in range(2)]
    for li, i, j in S + T: passable[li][i, j] = True
    INF = 1e18
    best = {}
    heap = []
    for s in S:
        st = (s[0], s[1], s[2], 8)
        best[st] = 0.0
        heapq.heappush(heap, (h(s[1], s[2]), 0.0, st, None))
    prev = {}
    found = None; endvia = False
    Sset = set(S)
    n_pop = 0
    while heap:
        f, g, st, par = heapq.heappop(heap)
        if best.get(st, INF) < g: continue
        if st in prev: continue
        prev[st] = par
        li, i, j, d = st
        n_pop += 1
        if (li, i, j) in Tset: found = st; break
        if izw[i, j] and (li, i, j) not in Sset: found = st; endvia = True; break
        if n_pop > 8_000_000: break
        for k, (di, dj, c) in enumerate(DIRS):
            ni, nj = i + di, j + dj
            if not (0 <= ni < H and 0 <= nj < W) or not passable[li][ni, nj]: continue
            if di and dj and not (passable[li][i + di, j] or passable[li][i, j + dj]): continue
            ng = g + c + (TURN_COST if d != 8 and d != k else 0.0)
            ns = (li, ni, nj, k)
            if ng < best.get(ns, INF):
                best[ns] = ng; heapq.heappush(heap, (ng + h(ni, nj), ng, ns, st))
        joined = viam[i + i0, j + j0] and mine[0][i, j] and mine[1][i, j]
        if via_ok[i, j] or joined:
            ns = (1 - li, i, j, 8)
            ng = g + (0 if joined else VIA_COST)
            if passable[1 - li][i, j] and ng < best.get(ns, INF):
                best[ns] = ng; heapq.heappush(heap, (ng + h(i, j), ng, ns, st))
    if not found: return None, f'no path ({n_pop} expanded)'
    path = []
    st = found
    while st is not None:
        path.append((st[0], st[1] + i0, st[2] + j0)); st = prev[st]
    path.reverse()
    return (path, w, endvia, ax, ay, zx, zy), 'ok'

def commit(net, code, path, w, ax, ay, zx, zy, endvia=False):
    nobj = b.FindNet(net)
    power = net in POWER
    # split into layer runs, then into straight pieces
    pts = [(li, j * G, i * G) for li, i, j in path]
    # path ends are cells of the net's own copper, so no stub to the pad centre is needed
    def add_track(li, xa, ya, xb, yb):
        if abs(xa - xb) < 1e-6 and abs(ya - yb) < 1e-6: return
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(MM(xa), MM(ya))); t.SetEnd(pcbnew.VECTOR2I(MM(xb), MM(yb)))
        t.SetWidth(MM(w)); t.SetLayer(LAYERS[li]); t.SetNet(nobj); b.Add(t)
        paint_seg(li, xa, ya, xb, yb, w, code, power)
    run = [pts[0]]
    nseg = nvia = 0
    for p in pts[1:]:
        if p[0] != run[-1][0]:
            # layer change at run[-1]'s position
            x, y = run[-1][1], run[-1][2]
            i, j = int(round(y / G)), int(round(x / G))
            if not (own[0][i, j] == code and own[1][i, j] == code and viam[i, j]):
                v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL)); v.SetNet(nobj)
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); b.Add(v)
                for li in range(2): paint_seg(li, x, y, x, y, VIA_D, code, power)
                viam[i - 2:i + 3, j - 2:j + 3] = True
                nvia += 1
            nseg += flush(run, add_track)
            run = [(p[0], x, y)]
        run.append(p)
    nseg += flush(run, add_track)
    if endvia:
        x, y = run[-1][1], run[-1][2]
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL)); v.SetNet(nobj)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); b.Add(v)
        for li in range(2): paint_seg(li, x, y, x, y, VIA_D, code, power)
        nvia += 1
    return nseg, nvia

def flush(run, add_track):
    if len(run) < 2: return 0
    li = run[0][0]
    corners = [run[0]]
    for a, m, z in zip(run, run[1:], run[2:]):
        d1 = (round((m[1] - a[1]) / G), round((m[2] - a[2]) / G))
        d2 = (round((z[1] - m[1]) / G), round((z[2] - m[2]) / G))
        n1 = (np.sign(d1[0]), np.sign(d1[1])); n2 = (np.sign(d2[0]), np.sign(d2[1]))
        if n1 != n2: corners.append(m)
    corners.append(run[-1])
    for a, z in zip(corners, corners[1:]):
        add_track(li, a[1], a[2], z[1], z[2])
    return len(corners) - 1

def run(first):
    init()
    edges = ratsnest()
    print('ratsnest edges:', len(edges), flush=True)
    key = lambda e: (e[0], round(e[2], 1), round(e[3], 1), round(e[4], 1), round(e[5], 1))
    edges.sort(key=lambda e: (key(e) not in first, math.hypot(e[2] - e[4], e[3] - e[5])))
    fails = []
    for net, code, ax, ay, zx, zy in edges:
        kind = 'wide' if net in WIDE else 'pow' if net in POWER else 'sig'
        res = None
        for w in WIDTHS[kind]:
            for pad in (8.0, 25.0, 60.0):
                res, why = route(net, code, ax, ay, zx, zy, w, pad)
                if res: break
            if res: break
        if res:
            path, w, endvia, ax, ay, zx, zy = res
            ns, nv = commit(net, code, path, w, ax, ay, zx, zy, endvia)
            print(f'{net:12s} ({ax:6.1f},{ay:6.1f})->({zx:6.1f},{zy:6.1f}) w={w} segs={ns} vias={nv}', flush=True)
        else:
            fails.append(key((net, code, ax, ay, zx, zy)))
            print(f'{net:12s} ({ax:6.1f},{ay:6.1f})->({zx:6.1f},{zy:6.1f}) FAILED {why}', flush=True)
    return fails

def usbc_stubs():
    """J1's two VBUS pads are bridged on B.Cu (the CC pads sit between them) and
    CC2 drops to B.Cu just left of the bridge so it can cross under CC1."""
    bb = pcbnew.LoadBoard(PCB)
    J1 = [f for f in bb.GetFootprints() if f.GetReference() == 'J1'][0]
    pads = {}
    for p in J1.Pads(): pads.setdefault(p.GetNetname(), []).append((TOMM(p.GetPosition().x), TOMM(p.GetPosition().y)))
    xv = 190.1
    if any(t.GetNetname() == 'VBUS_PD' and t.GetLayer() == pcbnew.B_Cu for t in bb.GetTracks()): return
    def T(net, L, w, x1, y1, x2, y2):
        t = pcbnew.PCB_TRACK(bb); t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
        t.SetWidth(MM(w)); t.SetLayer(L); t.SetNet(bb.FindNet(net)); t.SetLocked(True); bb.Add(t)
    def V(net, x, y):
        v = pcbnew.PCB_VIA(bb); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL))
        v.SetNet(bb.FindNet(net)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetLocked(True); bb.Add(v)
    ys = sorted({round(y, 3) for x, y in pads['VBUS_PD']})
    xp = pads['VBUS_PD'][0][0]
    for y in ys:
        T('VBUS_PD', pcbnew.F_Cu, 0.6, xp, y, xv, y); V('VBUS_PD', xv, y)
    T('VBUS_PD', pcbnew.B_Cu, 0.8, xv, ys[0], xv, ys[-1])
    x2, y2 = pads['PD_CC2'][0]
    T('PD_CC2', pcbnew.F_Cu, 0.2, x2, y2, 188.9, y2); V('PD_CC2', 188.9, y2)
    pcbnew.SaveBoard(PCB, bb)
    print('USB-C stubs added', flush=True)

# Work entirely in scratch copies. OUT (by default the input file) is written
# only once every connection is routed, so a failed run leaves the input as it was.
import tempfile, shutil
OUT = sys.argv[2] if len(sys.argv) > 2 else PCB
TMP = tempfile.mkdtemp()
WORK = os.path.join(TMP, 'gridroute_work.kicad_pcb')
CHK = os.path.join(TMP, 'gridroute_check.kicad_pcb')
shutil.copyfile(PCB, WORK)
pro = os.path.splitext(PCB)[0] + '.kicad_pro'       # DRC (the unrouted check) reads the rules from it
if os.path.exists(pro):
    for dst in (WORK, CHK): shutil.copyfile(pro, os.path.splitext(dst)[0] + '.kicad_pro')
PCB = WORK
usbc_stubs()
first = set()
left = None
for rnd in range(6):
    fails = run(first)
    print('round', rnd, 'failed:', fails, flush=True)
    if fails:
        first |= set(fails); continue
    pcbnew.SaveBoard(CHK, b)
    PCB = CHK                         # anything still open? carry on from here
    left = ratsnest()
    print('left after round', rnd, ':', len(left), flush=True)
    if not left: break
    first = set()
if fails or left is None or left:
    bad = OUT.replace('.kicad_pcb', '') + '-incomplete.kicad_pcb'
    pcbnew.SaveBoard(bad, b)
    n_left = len(left) if left else 0
    print(f'INCOMPLETE: {len(fails)} failed, {n_left} still unrouted; partial board saved as {bad}, {OUT} not written')
    sys.exit(1)
pcbnew.SaveBoard(OUT, b)
print('routed completely; saved', OUT)
