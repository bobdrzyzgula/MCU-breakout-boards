#!/usr/bin/env python3
# Replace the vias KiCad's DRC reports as dangling (joined to copper on only
# one layer; the grid router sometimes starts a track at the edge of a via
# instead of at its centre) with a short track on that layer, then refill.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
#
#   python3 tools/fix_vias.py [board.kicad_pcb]
import os, sys, math
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
MM, TOMM = (lambda v: pcbnew.FromMM(float(v))), pcbnew.ToMM
import re, tempfile
b = pcbnew.LoadBoard(PCB)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
rpt = tempfile.mktemp(suffix='.rpt')
pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, False)
flagged = {(round(float(x), 3), round(float(y), 3)) for blk in open(rpt).read().split('\n[')
           if blk.startswith('via_dangling') for x, y in re.findall(r'@\(([\d.]+) mm, ([\d.]+) mm\): Via', blk)}
os.remove(rpt)
b = pcbnew.LoadBoard(PCB)
tracks = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
pads = [p for f in b.GetFootprints() for p in f.Pads()]
fixed = 0
for v in [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']:
    vx, vy, r = TOMM(v.GetPosition().x), TOMM(v.GetPosition().y), TOMM(v.GetWidth()) / 2
    if (round(vx, 3), round(vy, 3)) not in flagged: continue
    ends = {}                                                # layer -> track ends touching the via
    for t in tracks:
        if t.GetNetCode() != v.GetNetCode(): continue
        for p in (t.GetStart(), t.GetEnd()):
            d = math.hypot(TOMM(p.x) - vx, TOMM(p.y) - vy)
            if d <= r + 1e-3:
                ends.setdefault(t.GetLayer(), []).append((d, TOMM(p.x), TOMM(p.y), t))
    on_pad = any(p.GetNetCode() == v.GetNetCode() and p.HitTest(v.GetPosition()) for p in pads)
    if len(ends) == 1 and not on_pad:
        layer, es = next(iter(ends.items()))
        w = min(TOMM(e[3].GetWidth()) for e in es)
        b.Remove(v)
        for d, x, y, t in es:
            if d > 1e-3:
                s = pcbnew.PCB_TRACK(b); s.SetStart(pcbnew.VECTOR2I(MM(vx), MM(vy))); s.SetEnd(pcbnew.VECTOR2I(MM(x), MM(y)))
                s.SetWidth(MM(w)); s.SetLayer(layer); s.SetNet(t.GetNet()); b.Add(s)
        fixed += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b)
print('one-layer vias replaced:', fixed)
