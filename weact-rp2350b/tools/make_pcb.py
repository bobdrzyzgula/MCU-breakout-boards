#!/usr/bin/env python3
# Builds weact_rp2350b_breakout.kicad_pcb from the schematic generator's netlist:
# loads each footprint, assigns nets to pads and places it. Routing is done
# separately (Freerouting).  Written by Claude at Bob Drzyzgula's direction. MIT.
#
#   python3 tools/make_pcb.py            -> unrouted board
import os, sys, math, importlib.util
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
OUT = os.path.join(PROJ, 'weact_rp2350b_breakout.kicad_pcb')
SYSFP = '/usr/share/kicad/footprints/'

spec = importlib.util.spec_from_file_location('m', os.path.join(HERE, 'make_schematic.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
comps = [c for c in m.sch.comps if not c[0].startswith('#')]
byref = {c[0]: c for c in comps}

MM = pcbnew.FromMM
board = pcbnew.BOARD()
board.SetCopperLayerCount(2)

# ------------------------------------------------------------------ design rules
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.15)
ds.m_MinClearance = MM(0.15)
ds.m_ViasMinSize = MM(0.6)
ds.m_MinThroughDrill = MM(0.3)
# Net classes (Default 0.25 mm, Power 0.6 mm) live in the .kicad_pro file.

# ------------------------------------------------------------------ nets
nets = {}
def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name); board.Add(n); nets[name] = n
    return nets[name]

# ------------------------------------------------------------------ footprints
def load(fpid):
    lib, name = fpid.split(':')
    path = os.path.join(PROJ, 'MCU_breakout.pretty') if lib == 'MCU_breakout' else SYSFP + lib + '.pretty'
    return pcbnew.FootprintLoad(path, name)

fps = {}
for ref, libid, value, pinnets, fpid, props in comps:
    fp = load(fpid)
    fp.SetReference(ref); fp.SetValue(value)
    fp.SetFPID(pcbnew.LIB_ID(*fpid.split(':')))
    for k, v in props.items():
        fp.SetField(k, v) if hasattr(fp, 'SetField') else None
    board.Add(fp)
    for pad in fp.Pads():
        n = pinnets.get(pad.GetNumber())
        if n: pad.SetNet(net(n))
    fps[ref] = fp

def place(ref, x, y, rot=0, back=False):
    fp = fps[ref]
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    if back: fp.Flip(fp.GetPosition(), False)

def pad_xy(fp, num):
    for p in fp.Pads():
        if p.GetNumber() == num:
            v = p.GetPosition(); return pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)

def place_by_pads(ref, targets):
    """targets: {pad: (x, y)} for two or more pads. Picks the rotation that
    matches, then translates so the first pad lands on its target."""
    fp = fps[ref]
    keys = list(targets)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot); fp.SetPosition(pcbnew.VECTOR2I(0, 0))
        p0 = pad_xy(fp, keys[0]); ok = True
        for k in keys[1:]:
            pk = pad_xy(fp, k)
            want = (targets[k][0] - targets[keys[0]][0], targets[k][1] - targets[keys[0]][1])
            if abs(pk[0] - p0[0] - want[0]) > 0.01 or abs(pk[1] - p0[1] - want[1]) > 0.01:
                ok = False; break
        if ok:
            fp.SetPosition(pcbnew.VECTOR2I(MM(targets[keys[0]][0] - p0[0]), MM(targets[keys[0]][1] - p0[1])))
            return
    raise RuntimeError(f'{ref}: no rotation matches {targets}')

def refs_where(pred):
    return [c[0] for c in comps if pred(c)]

# ------------------------------------------------------------------ outline
W = H = 100.0
def edge(x1, y1, x2, y2):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); s.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); board.Add(s)
def arc(cx, cy, sx, sy, ang):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetCenter(pcbnew.VECTOR2I(MM(cx), MM(cy))); s.SetStart(pcbnew.VECTOR2I(MM(sx), MM(sy)))
    s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); board.Add(s)
R = 2.0
edge(R, 0, W - R, 0); edge(W, R, W, H - R); edge(W - R, H, R, H); edge(0, H - R, 0, R)
arc(W - R, R, W - R, 0, 90); arc(W - R, H - R, W, H - R, 90); arc(R, H - R, R, H, 90); arc(R, R, 0, R, 90)

for ref, (x, y) in zip(['H1', 'H2', 'H3', 'H4'], [(3.5, 3.5), (96.5, 3.5), (3.5, 96.5), (96.5, 96.5)]):
    place(ref, x, y)

# ------------------------------------------------------------------ WeAct sockets
MX, MY = 1.0, 29.5          # top-left corner of the WeAct board on this board
cx = lambda k: MX + 1.778 + 2.54 * k
place_by_pads('J3', {'1': (cx(0), MY + 37.084), '2': (cx(0), MY + 39.624), '3': (cx(1), MY + 37.084)})
place_by_pads('J4', {'1': (cx(0), MY + 1.524), '2': (cx(0), MY + 4.064), '3': (cx(1), MY + 1.524)})
place_by_pads('J5', {'1': (MX + 31.09, MY + 32.465), '4': (MX + 31.09, MY + 24.845)})

# ------------------------------------------------------------------ GPIO blocks
X0, P = 6.5, 2.54
col_x = lambda c: X0 + P * c
def gp_col(n):          # GP0-23 bottom block ascending; GP24-47 top block descending
    return n if n < 24 else 47 - n
ROWS = {'bot': dict(S=86.92, V=89.46, G=92.0, LED=82.4, RN=79.6, U=75.0),
        'top': dict(S=13.08, V=10.54, G=8.0, LED=17.6, RN=20.4, U=25.0)}
banks = [(b, 'bot' if b < 3 else 'top') for b in range(6)]
s_refs = refs_where(lambda c: c[2].startswith('S GP'))
for (b, side), sref in zip(banks, s_refs):
    r = ROWS[side]
    vref, gref = f'J{int(sref[1:]) + 1}', f'J{int(sref[1:]) + 2}'
    c1, c2 = gp_col(8 * b), gp_col(8 * b + 1)
    for ref, y in ((sref, r['S']), (vref, r['V']), (gref, r['G'])):
        place_by_pads(ref, {'1': (col_x(c1), y), '2': (col_x(c2), y)})
# LEDs: D for GPn has value 'GPn'
for c in comps:
    if c[1] == 'Device:LED' and c[2].startswith('GP'):
        n = int(c[2][2:]); side = 'bot' if n < 24 else 'top'
        y = ROWS[side]['LED']
        # anode (2) toward the buffer side
        place(c[0], col_x(gp_col(n)), y, 90 if side == 'bot' else 270)
        a, k = pad_xy(fps[c[0]], '2'), pad_xy(fps[c[0]], '1')
        assert (a[1] < k[1]) == (side == 'bot'), c[0]
# resistor packs and buffers: centred over the columns they serve
for c in comps:
    if c[1] == 'Device:R_Pack04':
        gps = sorted(int(v[4:]) for k, v in c[3].items() if v and v.startswith('LEDA'))
        side = 'bot' if gps[0] < 24 else 'top'
        xs = [col_x(gp_col(n)) for n in gps]
        place(c[0], sum(xs) / 4, ROWS[side]['RN'], 0)
    if c[1] == '74xx:74HC244':
        gps = sorted(int(v[2:]) for k, v in c[3].items() if v and v.startswith('GP'))
        side = 'bot' if gps[0] < 24 else 'top'
        xs = [col_x(gp_col(n)) for n in gps]
        place(c[0], sum(xs) / 8, ROWS[side]['U'], 90)
# buffer decoupling caps: the 100nF cap whose net is that buffer's VCC, beside it
ucaps = [c for c in comps if c[1] == 'Device:C' and c[2] == '100nF' and c[3].get('1', '').startswith('VCC_LED')]
ubufs = [c for c in comps if c[1] == '74xx:74HC244']
for cap, u in zip(ucaps, ubufs):
    ux, uy = pcbnew.ToMM(fps[u[0]].GetPosition().x), pcbnew.ToMM(fps[u[0]].GetPosition().y)
    place(cap[0], ux + 5.6, uy, 90)

# ------------------------------------------------------------------ power corner (top right)
def ref_val(prefix, value, nth=0):
    r = [c[0] for c in comps if c[0].startswith(prefix) and c[2] == value]
    return r[nth]
place('J1', 96.0, 16.0, 90)                     # USB-C PD, opening at the right edge
place('F1', 89.0, 12.0, 90)
place('D1', 89.0, 20.5, 90)
place(ref_val('C', '10uF 50V', 0), 85.0, 12.0, 90)
place('U1', 80.0, 14.0, 0)
place(ref_val('C', '1uF 50V'), 80.0, 9.0, 0)
place('JP1', 71.5, 8.0, 0)
for i, v in enumerate(['120k 1%', '7.15k 1%', '30k 1%', '105k 1%']):
    place(ref_val('R', v), 76.5, 3.0 + 1.6 * i, 0)
place(ref_val('R', '1k', 0), 86.0, 3.5, 0)
place([c[0] for c in comps if c[2] == 'PD OK (green)'][0], 89.5, 3.5, 0)
# bucks
for name, x0, y0 in (('5V', 70.0, 31.0), ('3V3', 84.0, 31.0)):
    u = 'U2' if name == '5V' else 'U3'
    L = 'L1' if name == '5V' else 'L2'
    place(u, x0 + 3.0, y0, 0)
    place(L, x0 + 9.0, y0, 0)
    out = '+5V' if name == '5V' else '+3V3'
    cin = [c[0] for c in comps if c[2] == '10uF 50V'][1 if name == '5V' else 2]
    place(cin, x0 - 0.5, y0, 90)
    boot = [c[0] for c in comps if c[2] == '100nF' and c[3].get('1') == f'BST_{name}'][0]
    place(boot, x0 + 3.0, y0 - 3.0, 0)
    couts = [c[0] for c in comps if c[2] == '22uF 25V' and c[3].get('1') == out]
    place(couts[0], x0 + 9.0, y0 + 4.6, 0)
    place(couts[1], x0 + 9.0, y0 + 7.0, 0)
    rs = [c[0] for c in comps if c[0].startswith('R') and f'EN_{name}' in c[3].values()]
    place(rs[0], x0 + 2.0, y0 + 4.0, 0)
    place(rs[1], x0 + 2.0, y0 + 6.0, 0)
place('J2', 94.5, 44.0, 270)                     # VIN out
# switches and small headers (right side, middle)
place('SW1', 78.0, 47.0, 0)
place('SW2', 78.0, 54.5, 0)
place('SW3', 78.0, 61.0, 0)
place('J6', 50.0, 52.0, 0)                       # debug, beside the module
place('J7', 56.0, 50.0, 0)                       # RUN / VREF
# bus strips (vertical, right side lower)
bus = [c[0] for c in comps if c[2].endswith(' bus')]
for i, r in enumerate(bus):
    place_by_pads(r, {'1': (70.0 + 2.54 * i * 2, 68.0), '2': (70.0 + 2.54 * i * 2, 70.54)})

# reference text off where parts are packed at 2.54 mm pitch (still on F.Fab)
for c in comps:
    if (c[1] == 'Device:LED' and c[2].startswith('GP')) or c[1] == 'Device:R_Pack04':
        fps[c[0]].Reference().SetVisible(False)

# ------------------------------------------------------------------ silkscreen labels
def silk(text, x, y, rot=0, size=1.0, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board); t.SetText(text)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * 0.15))
    t.SetTextAngleDegrees(rot); board.Add(t)
for n in range(48):
    side = 'bot' if n < 24 else 'top'
    y = (ROWS[side]['S'] + ROWS[side]['LED']) / 2
    silk(str(n), col_x(gp_col(n)), y, 90, 0.8)
for side in ('bot', 'top'):
    for k in ('S', 'V', 'G'):
        silk(k, X0 - 2.6, ROWS[side][k], 0, 1.0)
for i, lab in enumerate(['5V', '3V3', 'GND', 'GND']):
    silk(lab, 70.0 + 2.54 * i * 2, 66.0, 0, 0.9)
def sline(x1, y1, x2, y2, w=0.15):
    l = pcbnew.PCB_SHAPE(board); l.SetShape(pcbnew.SHAPE_T_SEGMENT)
    l.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); l.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    l.SetLayer(pcbnew.F_SilkS); l.SetWidth(MM(w)); board.Add(l)
# WeAct board outline (41.38 x 41.12) with its USB-C at the left edge
mx2, my2 = MX + 41.38, MY + 41.12
for a, b2 in (((MX, MY), (mx2, MY)), ((mx2, MY), (mx2, my2)), ((mx2, my2), (MX, my2)), ((MX, my2), (MX, MY))):
    sline(a[0], a[1], b2[0], b2[1])
silk('WeAct RP2350B', MX + 18, MY + 18, 0, 1.2)
silk('USB-C this side', MX + 6.5, MY + 13, 90, 0.9)
silk('WeAct RP2350B breakout', 54.0, 44.0, 0, 1.2)
silk('Claude, for B. Drzyzgula  MIT', 54.0, 46.5, 0, 0.8)

pcbnew.SaveBoard(OUT, board)
print('wrote', OUT, len(fps), 'footprints,', len(nets), 'nets')
