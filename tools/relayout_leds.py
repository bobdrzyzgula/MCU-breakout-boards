#!/usr/bin/env python3
# One-off board update for the switch from 74LVC244 to 74LVC541: re-nets the
# six buffer footprints from the schematic netlist and lays each LED channel
# out as a straight flow-through: socket side -> buffer inputs (pins 2-9) ->
# outputs (18-11) -> resistor pack -> LED. Leaves all other placement alone.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
import os, sys, importlib.util
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
spec = importlib.util.spec_from_file_location('m', os.path.join(HERE, 'make_schematic.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
comps = {c[0]: c for c in m.sch.comps}

b = pcbnew.LoadBoard(PCB)
_IO = pcbnew.IO_MGR.PluginFind(pcbnew.IO_MGR.KICAD_SEXP)
_TMPL = _IO.FootprintLoad('/usr/share/kicad/footprints/Resistor_SMD.pretty', 'R_Array_Convex_4x0603')
F = {f.GetReference(): f for f in b.GetFootprints()}
for r, c in comps.items():
    if c[1] == 'Device:R_Pack04' and F[r].GetFPID().GetLibItemName() != 'R_Array_Convex_4x0603':
        old = F[r]
        new = pcbnew.FOOTPRINT(_TMPL)
        new.SetReference(r); new.SetValue(old.GetValue()); new.SetFPID(pcbnew.LIB_ID('Resistor_SMD', 'R_Array_Convex_4x0603'))
        new.SetPosition(old.GetPosition())
        b.Remove(old); b.Add(new); F[r] = new

def pad(fp, n):
    for p in fp.Pads():
        if p.GetNumber() == n: return p
def pxy(fp, n):
    v = pad(fp, n).GetPosition(); return TOMM(v.x), TOMM(v.y)

# LED x positions by GP number, and which side of the board
led_x, side = {}, {}
for r, c in comps.items():
    if c[1] == 'Device:LED' and c[2].startswith('GP'):
        n = int(c[2][2:]); led_x[n] = TOMM(F[r].GetPosition().x); side[n] = 'bot' if n < 24 else 'top'
ROW = {'bot': dict(U=119.2, RN=129.5, dirn=-1), 'top': dict(U=34.8, RN=24.78, dirn=+1)}
# dirn: direction (in y) from the buffer toward the WeAct socket

def orient(fp, x, y, first, second, want_first_y_sign):
    """Rotate fp so pad `first` lies on the side want_first_y_sign (relative
    to centre) with its pin row horizontal. Returns +1 if `second` lies to the
    right of `first`, -1 if to the left (the footprint's chirality decides)."""
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot); fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        (x1, y1), (x2, y2) = pxy(fp, first), pxy(fp, second)
        if (y1 - y) * want_first_y_sign > 0.2 and abs(y2 - y1) < 0.01:
            return 1 if x2 > x1 else -1
    raise RuntimeError(fp.GetReference())

REPORT = {}

for r, c in comps.items():
    if c[1] == '74xx:74LS541':
        fp = F[r]
        for p in fp.Pads():
            net = c[3].get(p.GetNumber())
            if net: p.SetNet(b.FindNet(net))
        gps = sorted(int(v[2:]) for k, v in c[3].items() if v and v.startswith('GP'))
        a0 = [k for k, v in c[3].items() if v == f'GP{gps[0]}'][0]
        a1 = [k for k, v in c[3].items() if v == f'GP{gps[1]}'][0]
        sd = side[gps[0]]; R = ROW[sd]
        xc = sum(led_x[n] for n in gps) / 8
        ascending = led_x[gps[1]] > led_x[gps[0]]
        d = orient(fp, xc, R['U'], a0, a1, R['dirn'])
        REPORT[('U', gps[0] // 8)] = (d == 1) != ascending   # True: bank needs reversing
        fp.SetValue('74LVC541')
        # decoupling cap beside VCC (pin 20)
        cap = [k for k, v in comps.items() if v[1] == 'Device:C' and v[2] == '100nF'
               and v[3].get('1') == c[3]['20']]
        # decoupling cap beside the chip, level with its centre, at the VCC end
        x20, y20 = pxy(fp, '20')
        sx = 1 if x20 > xc else -1
        capref = [k for k in cap if k in F and abs(TOMM(F[k].GetPosition().x) - xc) < 12 and
                  (TOMM(F[k].GetPosition().y) < 50) == (sd == 'top')]
        if capref:
            cf = F[capref[0]]
            cf.SetOrientationDegrees(90)
            cf.SetPosition(pcbnew.VECTOR2I(MM(xc + 4.6 * sx), MM(R['U'])))
    if c[1] == 'Device:R_Pack04':
        fp = F[r]
        gps = sorted(int(v[4:]) for k, v in c[3].items() if v and v.startswith('LEDA'))
        sd = side[gps[0]]; R = ROW[sd]
        xc = sum(led_x[n] for n in gps) / 4
        first = [k for k, v in c[3].items() if v == f'LEDY{gps[0]}'][0]
        second = [k for k, v in c[3].items() if v == f'LEDY{gps[1]}'][0]
        ascending = led_x[gps[1]] > led_x[gps[0]]
        for p in fp.Pads():
            net = c[3].get(p.GetNumber())
            if net: p.SetNet(b.FindNet(net))
        d = orient(fp, xc, R['RN'], first, second, R['dirn'])
        REPORT[('RN', gps[0])] = (d == 1) != ascending

bad = {k: v for k, v in REPORT.items() if v}
if bad:
    print('pin order must be reversed in the schematic for:', sorted(bad)); sys.exit(1)
for r, c in comps.items():
    if c[1] == 'Device:R_Pack04':
        F[r].Reference().SetVisible(False)
pcbnew.SaveBoard(PCB, b)
print('updated', PCB)
