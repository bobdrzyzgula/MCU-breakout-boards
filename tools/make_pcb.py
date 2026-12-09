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
W = H = 200.0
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

for ref, (x, y) in zip(['H1', 'H2', 'H3', 'H4'], [(4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4)]):
    place(ref, x, y)

# ------------------------------------------------------------------ WeAct sockets
MX, MY = 1.0, 56.4          # top-left corner of the WeAct board on this board
cx = lambda k: MX + 1.778 + 2.54 * k
place_by_pads('J3', {'1': (cx(0), MY + 37.084), '2': (cx(0), MY + 39.624), '3': (cx(1), MY + 37.084)})
place_by_pads('J4', {'1': (cx(0), MY + 1.524), '2': (cx(0), MY + 4.064), '3': (cx(1), MY + 1.524)})
place_by_pads('J5', {'1': (MX + 31.09, MY + 32.465), '4': (MX + 31.09, MY + 24.845)})

# ------------------------------------------------------------------ GPIO blocks
X0, P = 8.5, 2.54
col_x = lambda c: X0 + P * c
def gp_col(n):          # GP0-23 bottom block ascending; GP24-47 top block descending
    return n if n < 24 else 47 - n
# rows (y, mm). Each stack, socket outward: fan-in, buffer, fan-out, resistor
# packs, fan-out, LEDs, numbers, S / V / G header rows.
ROWS = {'top': dict(G=8.0, V=10.54, S=13.08, LED=18.28, RN=24.78, U=34.8),
        'bot': dict(S=141.2, V=143.74, G=146.28, LED=136.0, RN=129.5, U=119.2)}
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
    if c[1] == '74xx:74LS541':
        gps = sorted(int(v[2:]) for k, v in c[3].items() if v and v.startswith('GP'))
        side = 'bot' if gps[0] < 24 else 'top'
        xs = [col_x(gp_col(n)) for n in gps]
        place(c[0], sum(xs) / 8, ROWS[side]['U'], 90)
# buffer decoupling caps: the 100nF cap whose net is that buffer's VCC, beside it
ucaps = [c for c in comps if c[1] == 'Device:C' and c[2] == '100nF' and c[3].get('1', '').startswith('VCC_LED')]
ubufs = [c for c in comps if c[1] == '74xx:74LS541']
for cap, u in zip(ucaps, ubufs):
    ux, uy = pcbnew.ToMM(fps[u[0]].GetPosition().x), pcbnew.ToMM(fps[u[0]].GetPosition().y)
    place(cap[0], ux + 5.6, uy, 90)

# ------------------------------------------------------------------ power corner (top right)
# Bob's hand arrangement from the 100 x 100 board (with the regulator clusters
# tightened), moved 100 mm right into the top-right corner.
POWER_PLACE = {'J1': (96.0, 16.0, 90.0), 'F1': (86.0, 28.6, 180.0), 'D1': (81.28, 20.71, 90.0),
    'C1': (91.6, 36.5, 90.0), 'Q1': (86.0, 36.5, 0.0), 'Q2': (78.3, 36.5, 180.0), 'R34': (72.5, 34.6, 0.0), 'R35': (72.5, 36.2, 0.0), 'C18': (72.5, 37.8, 0.0), 'C19': (72.5, 39.4, 0.0), 'C2': (82.87, 11.75, 90.0), 'U1': (73.5, 20.86, 0.0), 'JP1': (71.12, 8.0, 0.0),
    'R1': (78.74, 11.76, 0.0), 'R2': (78.74, 10.16, 0.0), 'R3': (78.74, 8.56, 0.0),   # R1/R3 as rewired for JP1
     'R4': (78.74, 13.36, 0.0),
    'R5': (87.185, 7.62, 0.0), 'D2': (89.5, 3.5, 0.0), 'U2': (62.0, 30.5, 0.0), 'U3': (82.5, 30.5, 0.0),
    'L1': (68.65, 30.48, 0.0), 'L2': (89.15, 30.48, 0.0), 'C3': (62.0, 33.9, 0.0), 'C4': (63.0, 27.3, 0.0),
    'C5': (69.0, 35.4, 0.0), 'C6': (69.0, 38.0, 0.0), 'D51': (70.0, 42.5, 0.0), 'C7': (82.5, 33.9, 0.0), 'C8': (83.5, 27.3, 0.0),
    'C9': (90.5, 35.4, 0.0), 'C10': (90.5, 38.0, 0.0), 'R6': (58.0, 30.4, 0.0), 'R7': (58.0, 32.0, 0.0),
    'R8': (78.5, 30.4, 0.0), 'R9': (78.5, 32.0, 0.0), 'R32': (78.5, 28.8, 0.0), 'R33': (78.5, 27.2, 0.0), 'C17': (78.5, 25.6, 0.0), 'J2': (94.5, 44.0, -90.0), 'SW1': (91.44, 86.36, 90.0),
    'SW2': (93.98, 60.42, 90.0), 'SW3': (93.98, 73.12, 90.0), 'J26': (69.79, 49.59, 0.0),
    'J27': (74.87, 49.59, 0.0), 'J28': (79.95, 49.59, 0.0), 'J29': (85.03, 49.59, 0.0)}
# On the 200 mm board the regulator clusters, VIN out, bus strips and
# switches get more room (moved down); the PD input corner stays as Bob had it.
MOVED_DOWN = {'U2', 'U3', 'L1', 'L2', 'C3', 'C4', 'C5', 'C6', 'D51', 'C7', 'C8', 'C9', 'C10', 'R6', 'R7', 'R8', 'R9', 'R32', 'R33', 'C17'}
EXTRA = {'J2': (194.5, 64.0, -90.0), 'J26': (166.0, 74.0, 0.0), 'J27': (171.08, 74.0, 0.0),
         'J28': (176.16, 74.0, 0.0), 'J29': (181.24, 74.0, 0.0), 'SW2': (193.98, 80.0, 90.0),
         'SW3': (193.98, 93.0, 90.0), 'SW1': (191.44, 106.0, 90.0)}
for r, (x, y, rot) in POWER_PLACE.items():
    if r in EXTRA: place(r, *EXTRA[r])
    else: place(r, x + 100.0, y + (16.0 if r in MOVED_DOWN else 0.0), rot)
place('J6', 50.0, 77.0, 0)                       # debug, beside the WeAct board
place('J7', 55.0, 75.0, 0)                       # RUN / VREF

# ------------------------------------------------------------------ pushbuttons
# A column of ten in the free strip between the GPIO blocks and the middle
# proto grid, with each button's 10k pull-up and 1k series resistor beside it.
# Their header runs across below the debug headers.
BX, BY0, BP = 72.0, 47.0, 7.5
for i in range(10):
    y = BY0 + BP * i
    place(f'SW{4 + i}', BX, y, 90)
    place(f'R{11 + 2 * i}', 76.0, y - 1.6, 90)          # 10k pull-up
    place(f'R{10 + 2 * i}', 76.0, y + 1.6, 90)          # 1k series
    fps[f'SW{4 + i}'].Reference().SetVisible(False)
    for r in (f'R{11 + 2 * i}', f'R{10 + 2 * i}'): fps[r].Reference().SetVisible(False)
place_by_pads('J30', {'1': (44.45, 89.5), '2': (46.99, 89.5)})

# ------------------------------------------------------------------ OLED docks
# Two docks for the two common 4-pin I2C OLED pinouts (mirror images of each
# other), below the bus strips. Both can be fitted at once. Module outlines,
# hole and header positions from the sellers' drawings: VERIFY ON A REAL MODULE.
OLED13 = dict(x0=153.5, y0=111.0, w=35.4, h=33.5, pin_dy=1.6)   # SH1106 128x64
OLED15 = dict(x0=153.5, y0=148.5, w=34.0, h=47.0, pin_dy=2.4)   # SH1107 128x128
for (jref, hrefs, d) in (('J32', ('H5', 'H7', 'H9', 'H11'), OLED13), ('J33', ('H6', 'H8', 'H10', 'H12'), OLED15)):
    xc, yp = d['x0'] + d['w'] / 2, d['y0'] + d['pin_dy']
    place_by_pads(jref, {'1': (xc - 3.81, yp), '2': (xc - 1.27, yp)})   # pin 1 at the left
    x1, y1 = d['x0'] + d['w'], d['y0'] + d['h']
    for h, (hx, hy) in zip(hrefs, ((d['x0'] + 2.5, d['y0'] + 2.5), (x1 - 2.5, d['y0'] + 2.5),
                                  (d['x0'] + 2.5, y1 - 2.5), (x1 - 2.5, y1 - 2.5))):
        place(h, hx, hy); fps[h].Reference().SetVisible(False)
# CH224A exposed pad and its thermal vias: solid pour connection (thermal
# spokes can't reach vias that sit inside the pad; KiCad 9 flags them)
for pd in fps['U1'].Pads():
    if pd.GetNumber() == '0': pd.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
place('R30', 192.5, 120.0, 0)                    # SDA / SCL pull-ups
place('R31', 192.5, 122.5, 0)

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
    silk(lab, 166.0 + 5.08 * i, 72.0, 0, 0.9)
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
silk('WeAct RP2350B breakout', 56.0, 65.0, 0, 1.2)
silk('Claude, for R. Drzyzgula   MIT', 56.0, 68.0, 0, 0.9)
# buttons: numbers beside each switch, and on the header
for i in range(10):
    silk(str(i + 1), 68.55, BY0 + BP * i, 90, 0.8)
    silk(str(i + 1), 44.45 + 2.54 * i, 87.4, 0, 0.8)
silk('BUTTONS (low when pressed)', 55.9, 92.0, 0, 0.9)
# OLED docks: module outlines and pinouts
def srect(x0, y0, x1, y1):
    sline(x0, y0, x1, y0); sline(x1, y0, x1, y1); sline(x1, y1, x0, y1); sline(x0, y1, x0, y0)
for d, lab in ((OLED13, '1.3in OLED  VDD GND SCK SDA  (3.3 V)'), (OLED15, '1.5in OLED  SDA SCL GND VCC  (3.3 V)')):
    srect(d['x0'], d['y0'], d['x0'] + d['w'], d['y0'] + d['h'])
    silk(lab, d['x0'] + d['w'] / 2, d['y0'] + d['pin_dy'] + 3.0, 0, 0.9)
silk('I2C: B1 = SDA, B2 = SCL', 171.2, 146.6, 0, 0.9)

# ------------------------------------------------------------------ prototyping area
# Board-only footprints (not in the schematic): plated 0.1" grids of isolated
# pads, each with rails: +3V3 and GND along the top, GND and +5V along the
# bottom. GND and +3V3 rail pads join the inner planes; +5V rail pads are
# chained with a B.Cu track and fed from the 5 V bus.
def proto(name, x0, y0, cols, rows, buses=None):
    fp = pcbnew.FOOTPRINT(board); fp.SetReference(name); fp.SetValue('proto grid')
    fp.SetAttributes(pcbnew.FP_THROUGH_HOLE | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x0), MM(y0))); board.Add(fp)
    fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    rail = {0: '+3V3', 1: 'GND', rows - 2: 'GND', rows - 1: '+5V'}
    for r in range(rows):
        for c in range(cols):
            pd = pcbnew.PAD(fp); pd.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            pd.SetAttribute(pcbnew.PAD_ATTRIB_PTH); pd.SetLayerSet(pd.PTHMask())
            pd.SetSize(pcbnew.VECTOR2I(MM(1.7), MM(1.7))); pd.SetDrillSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
            pd.SetNumber(f'{r + 1}.{c + 1}')
            fp.Add(pd)
            pd.SetPos0(pcbnew.VECTOR2I(MM(2.54 * c), MM(2.54 * r)))
            pd.SetPosition(pcbnew.VECTOR2I(MM(x0 + 2.54 * c), MM(y0 + 2.54 * r)))
            if r in rail: pd.SetNet(net(rail[r]))
            if buses and r in buses: pd.SetNet(net(buses[r]))
    ys = y0 + 2.54 * (rows - 1)
    t = pcbnew.PCB_TRACK(board); t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(ys)))
    t.SetEnd(pcbnew.VECTOR2I(MM(x0 + 2.54 * (cols - 1)), MM(ys))); t.SetWidth(MM(0.6))
    t.SetLayer(pcbnew.B_Cu); t.SetNet(net('+5V')); t.SetLocked(True); board.Add(t)
    # bus rows: chained on B.Cu from the bus header (one pitch left of the grid)
    for r, bn in (buses or {}).items():
        yb = y0 + 2.54 * r
        t = pcbnew.PCB_TRACK(board); t.SetStart(pcbnew.VECTOR2I(MM(x0 - 2.54), MM(yb)))
        t.SetEnd(pcbnew.VECTOR2I(MM(x0 + 2.54 * (cols - 1)), MM(yb))); t.SetWidth(MM(0.4))
        t.SetLayer(pcbnew.B_Cu); t.SetNet(net(bn)); t.SetLocked(True); board.Add(t)
        silk('B' + bn[3:], x0 - 5.0, yb, 0, 0.8)
    for c in range(0, cols, 5):
        silk(str(c + 1), x0 + 2.54 * c, y0 - 2.2, 0, 0.9)
    if not buses:
        for r in range(2, rows - 2, 5):
            silk(str(r - 1), x0 - 2.4, y0 + 2.54 * r, 0, 0.9)
    silk('3V3', x0 + 2.54 * cols + 0.6, y0, 0, 0.8); silk('GND', x0 + 2.54 * cols + 0.8, y0 + 2.54, 0, 0.8)
    silk('GND', x0 + 2.54 * cols + 0.8, ys - 2.54, 0, 0.8); silk('5V', x0 + 2.54 * cols + 0.4, ys, 0, 0.8)
proto('PROTO1', 80.01, 22.86, 28, 49)

# ------------------------------------------------------------------ potentiometers
# Six hand-fitted pot locations across the top edge (PTV09A-1 or 3296W). The
# pot bodies face the board edge and each 3-pin header sits on the grid side,
# so jumpers don't have to cross the pots.
for i in range(6):
    x, y = 75.85 + 14.0 * i, 14.0
    place(f'RV{i + 1}', x, y, 180)
    place_by_pads(f'J{34 + i}', {'1': (x + 2.54, y + 4.6), '2': (x, y + 4.6)})
    fps[f'J{34 + i}'].Reference().SetVisible(False)
# Bus grid along the bottom edge, 49 columns, starting six columns in from
# the left to make room for the SPI box header (J40) beside the bus jumper
# column (J31): J40's pins 7, 5 and 3 line up with buses B3, B4 and B5, so
# MISO, MOSI and SCK reach the jumper column on short straight traces.
P2X, P2Y, P2C = 25.4, 162.56, 49
proto('PROTO2', P2X, P2Y, P2C, 14, buses={r: f'BUS{r - 1}' for r in range(2, 12)})
place_by_pads('J31', {'1': (P2X - 2.54, P2Y + 2 * 2.54), '2': (P2X - 2.54, P2Y + 3 * 2.54)})
silk('SDA', P2X + 2.54 * P2C + 1.0, P2Y + 2 * 2.54, 0, 0.8)
silk('SCL', P2X + 2.54 * P2C + 1.0, P2Y + 3 * 2.54, 0, 0.8)
for k, lab in enumerate(('MISO', 'MOSI', 'SCK')):             # B3-B5 go to the SPI header
    silk(lab, P2X + 2.54 * P2C + 1.3, P2Y + (4 + k) * 2.54, 0, 0.8)
# SPI box header standing vertically left of the bus jumper column, pin 1 at
# the bottom, odd pins facing J31; its CS and A1-A3 patch pins (J41) in the
# strip between the GPIO headers and the bus grid, close to both.
place_by_pads('J40', {'1': (P2X - 11.43, P2Y + 7 * 2.54), '3': (P2X - 11.43, P2Y + 6 * 2.54)})
place_by_pads('J41', {'1': (10.16, 158.0), '2': (12.7, 158.0)})
# J40 pin 10 (GND) is boxed in by the SPI feeds on F.Cu, leaving room for only
# one thermal spoke there; connect it solidly instead (DRC: starved thermal).
for pd in fps['J40'].Pads():
    if pd.GetNumber() == '10': pd.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

pcbnew.SaveBoard(OUT, board)
print('wrote', OUT, len(fps), 'footprints,', len(nets), 'nets')
