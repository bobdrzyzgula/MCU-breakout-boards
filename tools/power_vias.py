#!/usr/bin/env python3
# Stitches extra vias in parallel at the four layer changes on the board's
# main power path, where the full load current (up to the 3 A fuse rating)
# would otherwise pass through a single 0.3 mm via:
#   F1 -> Q2      (VBUS_FUSED: down at F1's side, up at Q2's drains)
#   Q1 -> J2      (VIN_PD: down at Q1's drains, up again toward VIN OUT)
# Each extra via sits about 1 mm from the original and is tied to it by short
# stubs on both outer layers, so the vias share the current.  Candidates are
# kept only if the via and its stubs clear every other net's copper by
# CLR and the hole clears every other hole by HOLE_CLR; the zones are then
# refilled.  Run on the centred board (coordinates below are board-relative,
# measured from the drill/place origin).  Safe to rerun: sites that already
# have stitching vias are skipped.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
import os, sys, math
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
VIA_D, VIA_DRILL, STUB_W = 0.6, 0.3, 0.6
CLR, HOLE_CLR = 0.25, 0.3            # board minimums are 0.15 and 0.25
EXTRA = 3                            # extra vias per site (4 in parallel)
SITES = [('VBUS_FUSED', (180.4, 31.8)), ('VBUS_FUSED', (177.2, 35.0)),
         ('VIN_PD', (187.8, 42.5)), ('VIN_PD', (182.2, 48.1))]

b = pcbnew.LoadBoard(PCB)
ao = b.GetDesignSettings().GetAuxOrigin()
def P(x, y): return pcbnew.VECTOR2I(MM(x) + ao.x, MM(y) + ao.y)
LAYERS = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]

def other_copper(net):
    items = [t for t in b.GetTracks() if t.GetNetname() != net]
    items += [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() != net]
    return items

def holes():
    hs = [(t.GetPosition(), t.GetDrill() / 2) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.HasHole(): hs.append((p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y) / 2))
    return hs

def mk_via(pos, net):
    v = pcbnew.PCB_VIA(b); v.SetPosition(pos); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(b.FindNet(net)); return v

def mk_track(a, c, layer, net):
    t = pcbnew.PCB_TRACK(b); t.SetStart(a); t.SetEnd(c); t.SetWidth(MM(STUB_W))
    t.SetLayer(layer); t.SetNet(b.FindNet(net)); return t

def clear(objs, net):
    others = other_copper(net)
    for o in objs:
        for L in LAYERS:
            if not o.IsOnLayer(L): continue
            s = o.GetEffectiveShape(L)
            for q in others:
                if q.IsOnLayer(L) and s.Collide(q.GetEffectiveShape(L), MM(CLR)): return False
    return True

def found(net, x, y):
    return any(t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == net and t.GetPosition() == P(x, y)
               for t in b.GetTracks())
if not all(found(n, x, y) for n, (x, y) in SITES):
    # A fresh rebuild routes differently: take every via on the power-path nets
    # that a wide (>= 1 mm) B.Cu track ends at, i.e. each layer change.
    wide = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetLayer() == pcbnew.B_Cu
            and t.GetNetname() in ('VBUS_FUSED', 'VIN_PD') and t.GetWidth() >= MM(1.0)]
    SITES = []
    for v in b.GetTracks():
        if v.Type() == pcbnew.PCB_VIA_T and any(v.GetPosition() in (t.GetStart(), t.GetEnd()) and
                                               t.GetNetname() == v.GetNetname() for t in wide):
            q = v.GetPosition()
            SITES.append((v.GetNetname(), (round(TOMM(q.x - ao.x), 2), round(TOMM(q.y - ao.y), 2))))
    print('site list not on this board (fresh rebuild?); found', len(SITES), 'layer changes:', SITES)

added = 0
for net, (x, y) in SITES:
    c = P(x, y)
    assert found(net, x, y), (net, x, y)
    near = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == net
            and t.GetPosition() != c and (t.GetPosition() - c).EuclideanNorm() < MM(2.5)]
    if near:
        print(f'{net} at ({x}, {y}): already stitched'); continue
    n = 0
    for r in (1.0, 1.2, 1.5, 1.8, 2.1):
        for k in range(16):
            if n >= EXTRA: break
            a = 2 * math.pi * k / 16
            pos = P(x + r * math.cos(a), y + r * math.sin(a))
            v = mk_via(pos, net)
            stubs = [mk_track(c, pos, pcbnew.F_Cu, net), mk_track(c, pos, pcbnew.B_Cu, net)]
            if not clear([v] + stubs, net): continue
            hc = MM(VIA_DRILL) / 2 + MM(HOLE_CLR)
            if any((pos - hp).EuclideanNorm() < hc + hr for hp, hr in holes()): continue
            b.Add(v); [b.Add(s) for s in stubs]; n += 1
    print(f'{net} at ({x}, {y}): {n} extra vias')
    added += n

if added:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
