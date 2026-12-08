#!/usr/bin/env python3
# Silkscreen tidy-up for the routed board.  Written by Claude at Bob
# Drzyzgula's direction. MIT license.
#
#   python3 tools/silk_tidy.py [board.kicad_pcb]
#
# 1. Hides reference designators that the board's own labels already cover
#    (S/V/G header rows, bus strips, mounting holes, the WeAct sockets) or that
#    sit where parts are packed (LED-buffer decoupling caps).  Hidden
#    references stay on the F.Fab layer.
# 2. Drops the per-footprint outlines of the S/V/G headers: the rows sit
#    2.54 mm apart, so their outlines all overlap.  One outline per bank of
#    three rows is drawn instead.
# 3. Moves every other reference that collides with silkscreen or pads to
#    the first clear spot around its part; if none is clear it is hidden.
import os, sys, re
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(PCB)
F = {f.GetReference(): f for f in b.GetFootprints()}

def is_svg(fp): return fp.GetValue().startswith(('S GP', 'V (3V3)', 'G')) and 'PinHeader_1x08' in fp.GetFPIDAsString()
HIDE = set()
for r, fp in F.items():
    v = fp.GetValue()
    if is_svg(fp) or v.endswith(' bus') or r.startswith('H') or r in ('J3', 'J4') \
            or (v == '100nF' and any(p.GetNetname().startswith('VCC_LED') for p in fp.Pads())):
        HIDE.add(r)
for r in HIDE:
    F[r].Reference().SetVisible(False)

# 2. S/V/G header outlines -> one box per bank
banks = {}
svg = [fp for fp in F.values() if is_svg(fp)]
for fp in svg:              # all pad positions first: removing items makes pcbnew's objects go stale
    xs = [TOMM(p.GetPosition().x) for p in fp.Pads()]; ys = [TOMM(p.GetPosition().y) for p in fp.Pads()]
    key = round(min(xs), 1), round(min(ys) // 20)
    bb = banks.setdefault(key, [min(xs), min(ys), max(xs), max(ys)])
    bb[0] = min(bb[0], min(xs)); bb[1] = min(bb[1], min(ys)); bb[2] = max(bb[2], max(xs)); bb[3] = max(bb[3], max(ys))
kill = [(fp, g) for fp in svg for g in fp.GraphicalItems()
        if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() != 'FP_TEXT']
for fp, g in kill:
    fp.Remove(g)
def sline(x1, y1, x2, y2):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.F_SilkS); s.SetWidth(MM(0.12))
    s.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); s.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2))); b.Add(s)
for x0, y0, x1, y1 in (banks.values() if kill else []):      # (already done on a rerun)
    x0, y0, x1, y1 = x0 - 1.33, y0 - 1.33, x1 + 1.33, y1 + 1.33
    sline(x0, y0, x1, y0); sline(x1, y0, x1, y1); sline(x1, y1, x0, y1); sline(x0, y1, x0, y0)
# (pcbnew's SWIG objects go stale after removing items: save and reload)
pcbnew.SaveBoard(PCB, b)
b = pcbnew.LoadBoard(PCB)
F = {f.GetReference(): f for f in b.GetFootprints()}

# 3. move colliding references
def box(item):
    bb = item.GetBoundingBox()
    return TOMM(bb.GetLeft()), TOMM(bb.GetTop()), TOMM(bb.GetRight()), TOMM(bb.GetBottom())
def hit(a, c, gap=0.15):
    return not (a[2] + gap <= c[0] or c[2] + gap <= a[0] or a[3] + gap <= c[1] or c[3] + gap <= a[1])

def obstacles():
    obs = []          # (box, owner); owner 'REF:x' marks x's own reference text
    for fp in b.GetFootprints():
        r = fp.GetReference()
        for p in fp.Pads():
            obs.append((box(p), r))
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() != 'FP_TEXT':
                obs.append((box(g), r))
        if fp.Reference().IsVisible() and fp.Reference().GetLayer() == pcbnew.F_SilkS:
            obs.append((box(fp.Reference()), 'REF:' + r))
    for d in b.GetDrawings():
        if d.GetLayer() != pcbnew.F_SilkS: continue
        if d.GetClass() == 'PCB_TEXT':
            obs.append((box(d), None))
        elif d.GetClass() == 'PCB_SHAPE':
            # outline lines: split into short pieces so their boxes stay thin
            s_, e = d.GetStart(), d.GetEnd()
            x1, y1, x2, y2 = TOMM(s_.x), TOMM(s_.y), TOMM(e.x), TOMM(e.y)
            n = max(1, int(max(abs(x2 - x1), abs(y2 - y1)) / 1.0))
            for k in range(n):
                xa, ya = x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n
                xb, yb = x1 + (x2 - x1) * (k + 1) / n, y1 + (y2 - y1) * (k + 1) / n
                obs.append(((min(xa, xb) - 0.08, min(ya, yb) - 0.08, max(xa, xb) + 0.08, max(ya, yb) + 0.08), None))
    return obs

moved = hidden = 0
obs = obstacles()
W = H = 200.0
for r, fp in sorted(F.items()):
    if r.startswith('PROTO'): continue
    ref = fp.Reference()
    if not ref.IsVisible() or ref.GetLayer() != pcbnew.F_SilkS: continue
    rb = box(ref)
    me = 'REF:' + r
    def clear(bx):
        if bx[0] < 0.5 or bx[1] < 0.5 or bx[2] > W - 0.5 or bx[3] > H - 0.5: return False
        return not any(hit(bx, o) for o, own in obs if own != me)
    if clear(rb): continue
    # candidate spots around the part's courtyard / body
    fb = fp.GetBoundingBox(False, False)
    fx0, fy0, fx1, fy1 = TOMM(fb.GetLeft()), TOMM(fb.GetTop()), TOMM(fb.GetRight()), TOMM(fb.GetBottom())
    w, h = rb[2] - rb[0], rb[3] - rb[1]
    cx, cy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    cands = [(cx, fy0 - h / 2 - 0.25), (cx, fy1 + h / 2 + 0.25), (fx0 - w / 2 - 0.3, cy), (fx1 + w / 2 + 0.3, cy),
             (fx0 - w / 2 - 0.3, fy0 - h / 2), (fx1 + w / 2 + 0.3, fy0 - h / 2),
             (fx0 - w / 2 - 0.3, fy1 + h / 2), (fx1 + w / 2 + 0.3, fy1 + h / 2)]
    for dx, dy in [(0, 0), (0, -1.0), (0, 1.0), (-1.5, 0), (1.5, 0)]:
        done = False
        for x, y in cands:
            x, y = x + dx, y + dy
            nb = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
            if clear(nb):
                ref.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                obs[:] = [(o, own) for o, own in obs if own != me]; obs.append((box(ref), me)); moved += 1; done = True; break
        if done: break
    else:
        ref.SetVisible(False); hidden += 1; obs[:] = [(o, own) for o, own in obs if own != me]
pcbnew.SaveBoard(PCB, b)
print(f'hidden by rule: {len(HIDE)}, moved: {moved}, hidden (no room): {hidden}')
