#!/usr/bin/env python3
# Deterministic F.Cu routing of the 48 GPIO LED channels, run after
# `route4.py prep` (which adds the planes, the fixed B.Cu socket-to-header
# lanes and the fanout vias):
#   1. WeAct socket pin -> buffer input (pins 2-9), as a non-crossing fan
#   2. buffer output (18-11) -> resistor-pack input
#   3. resistor-pack output -> LED anode
#   4. buffer GND / OE pins (1, 10, 19) and VCC (20) -> vias under the chip;
#      decoupling-cap VCC pads -> vias; VCC_LED / VCC_LED_ADC zones on In2.Cu
# Everything placed here is locked so the autorouter leaves it alone.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
import os, sys, math, importlib.util
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import route4
PCB = route4.PCB
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
W_SIG = 0.15

b = pcbnew.LoadBoard(PCB)
F = {f.GetReference(): f for f in b.GetFootprints()}
NET = lambda n: b.FindNet(n)

def pads_of(fp):
    return {p.GetNumber(): p for p in fp.Pads()}
def xy(p):
    v = p.GetPosition(); return TOMM(v.x), TOMM(v.y)

n_seg = 0
def path(pts, net, layer=pcbnew.F_Cu, w=W_SIG):
    global n_seg
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6: continue
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2))); t.SetWidth(MM(w)); t.SetLayer(layer)
        t.SetNet(NET(net)); t.SetLocked(True); b.Add(t); n_seg += 1

def via(x, y, net):
    v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(NET(net))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetLocked(True); b.Add(v)

# ---------------------------------------------------------------- lookup tables
socket = {}                      # GP net -> (x, y, ref)
for ref in ('J3', 'J4'):
    for p in F[ref].Pads():
        if p.GetNetname().startswith('GP'): socket[p.GetNetname()] = (*xy(p), ref)
sock_rows = {}
for ref in ('J3', 'J4'):
    ys = sorted({round(xy(p)[1], 3) for p in F[ref].Pads()})
    sock_rows[ref] = ys
sock_pads = {ref: {round(xy(p)[0], 2): {} for p in F[ref].Pads()} for ref in ('J3', 'J4')}
for ref in ('J3', 'J4'):
    for p in F[ref].Pads():
        x, y = xy(p); sock_pads[ref][round(x, 2)][round(y, 3)] = p.GetNetname()

buffers = [f for f in b.GetFootprints() if f.GetValue() == '74LVC541']
S_X = {}
for f in b.GetFootprints():
    if f.GetValue().startswith('S GP'):
        for p in f.Pads(): S_X[p.GetNetname()] = xy(p)[0]
packs = [f for f in b.GetFootprints() if f.GetValue() == '1k x4']
leds = {f.GetValue(): f for f in b.GetFootprints() if f.GetValue().startswith('GP') and f.GetReference().startswith('D')}

def pad_by_net(fps, net):
    for f in fps:
        for p in f.Pads():
            if p.GetNetname() == net: return p

# ---------------------------------------------------------------- 1. socket -> buffer inputs
A_PINS = [str(i) for i in range(2, 10)]
for u in buffers:
    up = pads_of(u)
    uy = TOMM(u.GetPosition().y)
    for pn in A_PINS:
        p = up[pn]; net = p.GetNetname()
        if net == 'GP24': continue                      # far side of the board: autorouter
        px, py = xy(p)
        xs, ys, sref = socket[net]
        rows = sock_rows[sref]
        down = py > ys                                   # buffer below the socket?
        near, far = (rows[1], rows[0]) if down else (rows[0], rows[1])
        sgn = 1 if down else -1
        y_a = near + 1.5 * sgn
        pad_half = 0.74
        y_app = py - sgn * (pad_half + 1.0)
        # tap the B.Cu lane where it has finished spreading and runs straight
        xt = S_X[net]
        y_v = py - sgn * (route4.SPREAD_GAP - 0.6)
        via(xt, y_v, net)
        pts = [(xt, y_v), (xt, y_v + sgn * 0.5), (px, y_app), (px, py)]
        path(pts, net)

# ---------------------------------------------------------------- 2. buffer outputs -> packs
for u in buffers:
    up = pads_of(u)
    for pn in [str(i) for i in range(11, 19)]:
        p = up[pn]; net = p.GetNetname()
        q = pad_by_net(packs, net)
        (x1, y1), (x2, y2) = xy(p), xy(q)
        sgn = 1 if y2 > y1 else -1
        path([(x1, y1), (x1, y1 + sgn * 1.6), (x2, y2 - sgn * 0.9), (x2, y2)], net)

# ---------------------------------------------------------------- 3. packs -> LED anodes
for f in packs:
    for p in f.Pads():
        net = p.GetNetname()
        if not net.startswith('LEDA'): continue
        n = int(net[4:])
        led = leds[f'GP{n}']
        a = [q for q in led.Pads() if q.GetNetname() == net][0]
        (x1, y1), (x2, y2) = xy(p), xy(a)
        sgn = 1 if y2 > y1 else -1
        path([(x1, y1), (x1, y1 + sgn * 0.7), (x2, y2 - sgn * 1.2), (x2, y2)], net)

# ---------------------------------------------------------------- 4. buffer power pins
obs = route4.obstacles(b)
for u in buffers:
    up = pads_of(u)
    cx, cy = TOMM(u.GetPosition().x), TOMM(u.GetPosition().y)
    DY = {'1': (1.6, 1.9, 2.2), '10': (1.9, 1.6, 2.3), '19': (2.6, 2.9, 3.2), '20': (1.6, 1.9, 1.3)}
    for pn in ('1', '10', '20', '19'):
        p = up[pn]; net = p.GetNetname(); px, py = xy(p)
        toward = 1 if cy > py else -1
        placed = False
        for dy in DY[pn]:
            for dx in (0, 0.65, -0.65, 1.3, -1.3):
                x, y = px + dx, py + toward * dy
                if abs(x - cx) > 3.3: continue
                pts = [(px, py), (px, py + toward * 0.9), (x, y)]
                if not route4.free(obs, x, y, 0.3, net): continue
                ok = all(route4.seg_clear(px + (x - px) * t, py + toward * 0.9 + (y - py - toward * 0.9) * t, 0.1, net)
                         for t in (0.25, 0.5, 0.75))
                if not ok: continue
                path(pts, net, w=0.2); via(x, y, net)
                obs.append((x - 0.3, y - 0.3, x + 0.3, y + 0.3, net))
                route4.SEGS.append((px, py + toward * 0.9, x, y, 0.1, net))
                placed = True; break
            if placed: break
        if not placed: print('no via spot for', u.GetReference(), pn)

# decoupling-cap VCC pads -> vias (GND pads were fanned out by route4 prep)
for f in b.GetFootprints():
    if f.GetValue() != '100nF': continue
    for p in f.Pads():
        net = p.GetNetname()
        if not net.startswith('VCC_LED'): continue
        px, py = xy(p)
        cx, cy = TOMM(f.GetPosition().x), TOMM(f.GetPosition().y)
        dx, dy = px - cx, py - cy; L = math.hypot(dx, dy) or 1
        ok = False
        for d in (1.0, 1.3, 1.7):
            for ang in (0, 0.5, -0.5, 1.0, -1.0):
                a = math.atan2(dy, dx) + ang
                x, y = px + d * math.cos(a), py + d * math.sin(a)
                if route4.free(obs, x, y, 0.3, net):
                    path([(px, py), (x, y)], net, w=0.3); via(x, y, net)
                    obs.append((x - 0.3, y - 0.3, x + 0.3, y + 0.3, net)); ok = True; break
            if ok: break
        if not ok: print('no via spot for', f.GetReference(), net)

# ---------------------------------------------------------------- VCC_LED zones on In2.Cu
def rect_zone(net, x0, y0, x1, y1):
    z = pcbnew.ZONE(b); z.SetLayer(pcbnew.In2_Cu); z.SetNet(NET(net)); z.SetAssignedPriority(1)
    z.SetLocalClearance(MM(0.25)); z.SetMinThickness(MM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.2)); z.SetThermalReliefSpokeWidth(MM(0.35))
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): ol.Append(MM(x), MM(y))
    b.Add(z)
# +5V into the bottom proto grid's +5V row, down the free column at its right
# end. Left to the router, this link failed after the Q2/SPI-header rework.
path([(148.59, 144.78), (149.6, 145.79), (149.6, 194.56), (148.58, 195.58), (147.32, 195.58)],
     '+5V', layer=pcbnew.B_Cu, w=0.6)

# SPI box header (J40) to the bus jumper column (J31): straight across on F.Cu.
for jp, jb in (('7', '3'), ('5', '4'), ('3', '5')):            # MISO B3, MOSI B4, SCK B5
    pa, pb = pads_of(F['J40'])[jp], pads_of(F['J31'])[jb]
    path([xy(pa), xy(pb)], pa.GetNetname())

groups = {}
for u in buffers:
    vnet = pads_of(u)['20'].GetNetname()
    cx, cy = TOMM(u.GetPosition().x), TOMM(u.GetPosition().y)
    side = 'top' if cy < 70 else 'bot'
    groups.setdefault((vnet, side), []).append((cx, cy))
for (vnet, side), cs in groups.items():
    xs = [c[0] for c in cs]; ys = [c[1] for c in cs]
    rect_zone(vnet, min(xs) - 6.0, min(ys) - 4.5, max(xs) + 6.0, max(ys) + 4.5)

pcbnew.SaveBoard(PCB, b)
print('channel segments:', n_seg)
