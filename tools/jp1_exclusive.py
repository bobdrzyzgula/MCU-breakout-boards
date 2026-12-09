#!/usr/bin/env python3
# Rewires JP1 (the PD voltage jumper) so that only one voltage can be chosen.
# CFG1 moves to a single pin, pin 4, and each voltage pin sits right next to
# it; a shunt must sit on pin 4 to select anything, and only one fits there.
#
#      .   9        pin 1  no connection    pin 2  PD_R9  (to R2, 7.15k)
#     12  CFG       pin 3  PD_R12 (to R3)   pin 4  PD_CFG1
#      .  15        pin 5  no connection    pin 6  PD_R15 (to R4, 105k)
#
# No shunt = 20 V (R1, 120k, alone on CFG1).  R1 and R3 swap places so the
# existing tracks can be reused: pin 4's old track now runs to R1, and pin 3
# reaches R3 (in R1's old place) by a short B.Cu link onto R1's old route.
# CFG1 gets a new B.Cu path from pin 4 to the via that feeds U1 pin 9.
# Coordinates are board-relative (from the drill/place origin).  This was a
# one-shot edit to the accepted board; the generator now produces the new
# wiring directly, so on a fresh rebuild the script finds nothing to do.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
import os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
W = 0.2

b = pcbnew.LoadBoard(PCB)
ao = b.GetDesignSettings().GetAuxOrigin()
def P(x, y): return pcbnew.VECTOR2I(MM(x) + ao.x, MM(y) + ao.y)
def rel(v): return (round(TOMM(v.x - ao.x), 2), round(TOMM(v.y - ao.y), 2))
F = {f.GetReference(): f for f in b.GetFootprints()}
pads = {p.GetNumber(): p for p in F['JP1'].Pads()}
if pads['4'].GetNetname() == 'PD_CFG1' and pads['1'].GetNetname() == '':
    print('JP1 already has the one-voltage wiring (make_pcb.py builds it so now); nothing to do')
    sys.exit(0)
assert [pads[n].GetNetname() for n in '135'] == ['PD_CFG1'] * 3, 'unexpected JP1 wiring'
PADXY = {n: rel(p.GetPosition()) for n, p in pads.items()}   # before any edits

# 1. R1 <-> R3
p1, p3 = F['R1'].GetPosition(), F['R3'].GetPosition()
F['R1'].SetPosition(p3); F['R3'].SetPosition(p1)

# 2. JP1 pad nets
nn = b.FindNet('')
for n, net in (('1', None), ('5', None), ('3', 'PD_R12'), ('4', 'PD_CFG1')):
    pads[n].SetNet(b.FindNet(net) if net else nn)

# 3. tracks: drop the old CFG1 links between pins 1/3/5, pin 1's stub and the
#    old B.Cu run from pin 5; rename the reused routes
drop = {((171.9, 7.5), (172.6, 6.8)), ((171.1, 8.8), (171.1, 9.7)),
        ((171.1, 11.3), (171.1, 12.3)), ((171.5, 13.8), (177.4, 19.7))}
to_r12 = {((176.2, 6.8), (172.6, 6.8)), ((177.6, 8.2), (176.2, 6.8))}
n_drop = n_r12 = n_cfg = 0
for t in list(b.GetTracks()):
    if t.Type() == pcbnew.PCB_VIA_T: continue
    se = (rel(t.GetStart()), rel(t.GetEnd()))
    if se not in drop | to_r12: se = se[::-1]
    if t.GetNetname() == 'PD_CFG1' and se in drop: b.Remove(t); n_drop += 1
    elif t.GetNetname() == 'PD_CFG1' and se in to_r12: t.SetNet(b.FindNet('PD_R12')); n_r12 += 1
    elif t.GetNetname() == 'PD_R12': t.SetNet(b.FindNet('PD_CFG1')); n_cfg += 1
assert (n_drop, n_r12, n_cfg) == (4, 2, 2), (n_drop, n_r12, n_cfg)

def path(pts, layer, net):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(MM(W))
        t.SetLayer(layer); t.SetNet(b.FindNet(net)); b.Add(t)
def via(x, y, net):
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(x, y)); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(b.FindNet(net)); b.Add(v)

# 4. new links
def padxy(n): return PADXY[n]
x1, y1 = padxy('1'); x2, y3 = padxy('4')
xm = round((x1 + x2) / 2, 2)
# pin 3 -> between the columns -> up past pins 1/2 -> via onto the old top route
path([padxy('3'), (xm, y3 - 1.27), (xm, 7.01), (172.6, 6.8)], pcbnew.B_Cu, 'PD_R12')
via(172.6, 6.8, 'PD_R12')
# pin 4 -> down past pin 6 -> onto the old CFG1 diagonal (y = x - 157.7),
# which reaches the via that feeds U1 pin 9 clear of PD_PG
xr = round(x2 + 1.27, 2)
path([padxy('4'), (xr, y3 + 1.27), (xr, round(xr - 157.7, 2)), (177.4, 19.7)],
     pcbnew.B_Cu, 'PD_CFG1')

pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print('JP1 rewired: pin 4 = CFG1; 2/3/6 = 9/12/15 V; 1 and 5 unconnected')
