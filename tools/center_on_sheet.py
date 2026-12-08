#!/usr/bin/env python3
# Puts the board on an A3 sheet, centred in the drawing frame, and sets the
# drill/place (aux) and grid origins to the board's top-left corner, so
# coordinates in KiCad and in the CPL/Gerber exports still read 0-200 mm.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
#
#   python3 tools/center_on_sheet.py [--home] [board.kicad_pcb]
#
# The other board scripts work in board coordinates with the corner at
# (0, 0), so this runs last.  To rerun one of them on a centred board, run
# this with --home first (board back to (0, 0)), then again without.
import os, sys, re
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
args = [a for a in sys.argv[1:] if not a.startswith('--')]
HOME = '--home' in sys.argv
PCB = args[0] if args else os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
SHEET = (420.0, 297.0)                      # A3 landscape

b = pcbnew.LoadBoard(PCB)
# board outline from the Edge.Cuts line centres (the edges bounding box includes the line width)
pts = [(TOMM(p.x), TOMM(p.y)) for g in b.GetDrawings() if g.GetLayer() == pcbnew.Edge_Cuts
       for p in (g.GetStart(), g.GetEnd())]
x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
w, h = max(p[0] for p in pts) - x0, max(p[1] for p in pts) - y0
# centre on the sheet; snap to 0.05 mm so the corner lands on a tidy number
tx, ty = (0.0, 0.0) if HOME else (round((SHEET[0] - w) / 2 / 0.05) * 0.05, round((SHEET[1] - h) / 2 / 0.05) * 0.05)
d = pcbnew.VECTOR2I(MM(tx - x0), MM(ty - y0))
if d.x or d.y:
    for fp in b.GetFootprints(): fp.Move(d)
    for t in b.GetTracks(): t.Move(d)
    for z in b.Zones(): z.Move(d)
    for g in b.GetDrawings(): g.Move(d)
corner = pcbnew.VECTOR2I(MM(tx), MM(ty))
ds = b.GetDesignSettings()
ds.SetAuxOrigin(corner); ds.SetGridOrigin(corner)
pcbnew.SaveBoard(PCB, b)

paper = 'A4' if HOME else 'A3'
s = open(PCB).read()
s, n = re.subn(r'\(paper "[^"]*"\)', f'(paper "{paper}")', s, count=1)
assert n == 1
open(PCB, 'w').write(s)
print(f'board corner at ({tx:.2f}, {ty:.2f}) mm on {paper}')
