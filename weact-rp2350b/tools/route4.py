#!/usr/bin/env python3
# 4-layer routing for the WeAct RP2350B breakout.
#   F.Cu signals | In1.Cu GND plane | In2.Cu +3V3 plane | B.Cu signals + GND pour
# Steps: make the board 4-layer, add the two inner planes, drop a via beside
# every SMD pad on GND or +3V3 (through-hole pads reach the planes directly),
# autoroute everything else with Freerouting, then pour GND on both outer
# layers.  Written by Claude at Bob Drzyzgula's direction. MIT license.
#
#   python3 tools/route4.py prep            -> planes + fanout vias, writes board
#   python3 tools/route4.py dsn OUT.dsn     -> Specctra export for Freerouting
#   python3 tools/route4.py ses IN.ses      -> import routes, pour, fill, save
#   python3 tools/route4.py pour            -> GND pours + fill (after tools/gridroute.py)
import os, re, sys, math
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
BOARD = 200.0
HOLES = ((4, 4), (BOARD - 4, 4), (4, BOARD - 4), (BOARD - 4, BOARD - 4))
PLANES = {'GND': pcbnew.In1_Cu, '+3V3': pcbnew.In2_Cu}
POWER = ['VBUS_PD', 'VBUS_FUSED', 'PD_SRC', 'VIN_PD', '5V_BUCK', '+5V', 'SW_5V', 'SW_3V3', 'VCC_LED', 'VCC_LED_ADC']
VIA_D, VIA_DRILL, CLR = 0.6, 0.3, 0.2
SPREAD_GAP = 7.5

def zone(b, layer, netname, inset=0.4, clearance=0.25):
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(b.FindNet(netname))
    z.SetLocalClearance(MM(clearance)); z.SetMinThickness(MM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.2)); z.SetThermalReliefSpokeWidth(MM(0.35))
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((inset, inset), (BOARD - inset, inset), (BOARD - inset, BOARD - inset), (inset, BOARD - inset)):
        ol.Append(MM(x), MM(y))
    b.Add(z); return z

def obstacles(b):
    """Pads as boxes (x0, y0, x1, y1, net); tracks as segments in SEGS."""
    obs = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            obs.append((TOMM(bb.GetLeft()), TOMM(bb.GetTop()), TOMM(bb.GetRight()), TOMM(bb.GetBottom()), p.GetNetname()))
    SEGS.clear()
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            x, y, r = TOMM(t.GetPosition().x), TOMM(t.GetPosition().y), TOMM(t.GetWidth()) / 2
            obs.append((x - r, y - r, x + r, y + r, t.GetNetname()))
        else:
            SEGS.append((TOMM(t.GetStart().x), TOMM(t.GetStart().y), TOMM(t.GetEnd().x), TOMM(t.GetEnd().y),
                         TOMM(t.GetWidth()) / 2, t.GetNetname()))
    return obs

SEGS = []
def segdist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)

def seg_clear(x, y, r, net):
    for x1, y1, x2, y2, w, n in SEGS:
        if n != net and segdist(x, y, x1, y1, x2, y2) < r + w + CLR: return False
    return True

def free(obs, x, y, r, net):
    if not (1.0 < x < BOARD - 1 and 1.0 < y < BOARD - 1): return False
    for x0, y0, x1, y1, n in obs:
        dx = max(x0 - x, 0, x - x1); dy = max(y0 - y, 0, y - y1)
        if math.hypot(dx, dy) < r + CLR and n != net: return False
        if math.hypot(dx, dy) < r + 0.1 and n == net: return False   # no via-in-pad
    if not seg_clear(x, y, r, net): return False
    # keep clear of mounting holes
    for hx, hy in HOLES:
        if math.hypot(x - hx, y - hy) < 3.3: return False
    return True

def fanout(b):
    obs = obstacles(b)
    n_ok = n_fail = 0
    fails = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            net = p.GetNetname()
            if net not in PLANES or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD: continue
            if fp.GetReference().startswith('U1') and p.GetNumber() == '0': continue  # EP has its own vias
            if fp.GetValue() == '74LVC541': continue     # tools/channels.py puts these under the chip
            px, py = TOMM(p.GetPosition().x), TOMM(p.GetPosition().y)
            cx, cy = TOMM(fp.GetPosition().x), TOMM(fp.GetPosition().y)
            # try directions: away from the part centre first, then the others
            ang0 = math.atan2(py - cy, px - cx) if (px, py) != (cx, cy) else 0.0
            cands = []
            for k in range(32):
                a = ang0 + (k // 2) * (math.pi / 16) * (1 if k % 2 == 0 else -1)
                for d in (0.9, 1.1, 1.4, 1.8, 2.3, 2.8, 3.4, 4.0):
                    cands.append((px + d * math.cos(a), py + d * math.sin(a)))
            for x, y in cands:
                if free(obs, x, y, VIA_D / 2, net) and seg_free(obs, px, py, x, y, net, p):
                    v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                    v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL)); v.SetNet(p.GetNet())
                    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); b.Add(v)
                    t = pcbnew.PCB_TRACK(b); t.SetStart(p.GetPosition()); t.SetEnd(v.GetPosition())
                    t.SetWidth(MM(0.3)); t.SetLayer(pcbnew.F_Cu); t.SetNet(p.GetNet()); b.Add(t)
                    obs.append((x - VIA_D / 2, y - VIA_D / 2, x + VIA_D / 2, y + VIA_D / 2, net))
                    SEGS.append((px, py, x, y, 0.2, net))
                    n_ok += 1; break
            else:
                n_fail += 1; fails.append(f'{fp.GetReference()}.{p.GetNumber()}')
    print('fanout vias:', n_ok, 'failed:', n_fail, fails)

def seg_free(obs, x1, y1, x2, y2, net, pad):
    """0.4 mm track from pad centre to via must not touch other nets."""
    bb = pad.GetBoundingBox()
    px0, py0, px1, py1 = TOMM(bb.GetLeft()), TOMM(bb.GetTop()), TOMM(bb.GetRight()), TOMM(bb.GetBottom())
    w = 0.2
    for i in range(1, 21):
        x = x1 + (x2 - x1) * i / 20; y = y1 + (y2 - y1) * i / 20
        if px0 <= x <= px1 and py0 <= y <= py1:
            continue                     # still on our own pad (track narrows to fit)
        for x0, y0, xa, ya, n in obs:
            if n == net: continue
            dx = max(x0 - x, 0, x - xa); dy = max(y0 - y, 0, y - ya)
            if math.hypot(dx, dy) < w + CLR: return False
    return True

def lanes(b):
    """Fixed B.Cu fan from each WeAct socket GPIO pin to its S header pin.
    Socket column order and S-row order agree, so straight segments between
    them never cross; far-row pins slip between the near-row pads first."""
    F = {f.GetReference(): f for f in b.GetFootprints()}
    def padpos(fp):
        return {p.GetNetname(): (TOMM(p.GetPosition().x), TOMM(p.GetPosition().y), p) for p in fp.Pads()}
    S = {}
    for fp in b.GetFootprints():
        if fp.GetValue().startswith('S GP'):
            for n, v in padpos(fp).items(): S[n] = v
    n_tracks = 0
    for ref in ('J3', 'J4'):
        pp = padpos(F[ref])
        bycol = {}
        for net, (x, y, p) in pp.items():
            bycol.setdefault(round(x, 2), {})
        rows = sorted({round(v[1], 2) for v in pp.values()})
        anyS = [v[1] for n, v in S.items() if n in pp and n != 'GP24']
        sy = sum(anyS) / len(anyS)
        down = sy > rows[0]                       # S rows below the socket?
        y_near, y_far = (rows[1], rows[0]) if down else (rows[0], rows[1])
        for net, (x, y, p) in pp.items():
            bycol[round(x, 2)]['near' if abs(y - y_near) < 0.1 else 'far'] = net
        y_a = y_near + (1.5 if down else -1.5)
        # the lanes finish spreading SPREAD_GAP before the buffers' input rows,
        # then run straight to their S pins (vertical past buffer, packs, LEDs)
        bufs = [f for f in b.GetFootprints() if f.GetValue() == '74LVC541']
        rowy = [TOMM(p.GetPosition().y) for f in bufs for p in f.Pads()]
        rowy = [y for y in rowy if (y > y_near) == down]
        y_in = min(rowy) if down else max(rowy)
        y_b = y_in - SPREAD_GAP if down else y_in + SPREAD_GAP
        for net, (xs, ys, p) in pp.items():
            if not net.startswith('GP') or net == 'GP24' or net not in S: continue
            xt, yS = S[net][0], S[net][1]
            col = bycol[round(xs, 2)]
            if abs(ys - y_near) < 0.1:
                pts = [(xs, ys), (xs, y_a), (xt, y_b), (xt, yS)]
            else:
                other = col.get('near')
                ref_t = S[other][0] if other in S else xs
                xg = xs + 1.27 if xt > ref_t else xs - 1.27
                ymid = (y_far + y_near) / 2
                pts = [(xs, ys), (xg, ymid), (xg, y_a), (xt, y_b), (xt, yS)]
            nobj = b.FindNet(net)
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
                t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2))); t.SetWidth(MM(0.2))
                t.SetLayer(pcbnew.B_Cu); t.SetNet(nobj); t.SetLocked(True); b.Add(t); n_tracks += 1
    print('lane segments:', n_tracks)

def prep():
    b = pcbnew.LoadBoard(PCB)
    # expects a freshly generated board (tools/make_pcb.py + relayout_leds.py):
    # its only tracks are the proto-area +5V rails, which are kept
    b.SetCopperLayerCount(4)
    lanes(b)
    fanout(b)
    for net, layer in PLANES.items():
        zone(b, layer, net)
    pcbnew.SaveBoard(PCB, b)

def dsn(out):
    b = pcbnew.LoadBoard(PCB)
    # The proto grids (thousands of pads) make Freerouting crawl. Export
    # without them, fencing their area off with keepouts; the +5V rail tracks
    # stay in so the router still connects them.
    for fp in list(b.GetFootprints()):
        if fp.GetReference().startswith('PROTO'):
            bb = fp.GetBoundingBox(False, False)
            x0, y0, x1, y1 = TOMM(bb.GetLeft()), TOMM(bb.GetTop()), TOMM(bb.GetRight()), TOMM(bb.GetBottom())
            b.Remove(fp)
            k = pcbnew.ZONE(b); k.SetIsRuleArea(True)
            k.SetDoNotAllowTracks(True); k.SetDoNotAllowVias(True); k.SetDoNotAllowPads(False)
            k.SetDoNotAllowCopperPour(False); k.SetDoNotAllowFootprints(False)
            ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); k.SetLayerSet(ls)
            ol = k.Outline(); ol.NewOutline()
            yk = y1 - 2.54 - 1.5            # leave the +5V rail row open
            for x, y in ((x0 - 0.5, y0 - 0.5), (x1 + 0.5, y0 - 0.5), (x1 + 0.5, yk), (x0 - 0.5, yk)):
                ol.Append(MM(x), MM(y))
            b.Add(k)
    pcbnew.ExportSpecctraDSN(b, out)
    s = open(out).read()
    # net classes: KiCad 7's exporter ignores pattern assignments; rewrite them
    m = re.search(r'\(class kicad_default ""(.*?)\(circuit', s, re.S)
    names = m.group(1).split()
    default = [n for n in names if n not in POWER]
    s = s[:m.start(1)] + ' ' + ' '.join(default) + '\n      ' + s[m.end(1):]
    s = re.sub(r'(\(class kicad_default.*?\(width )\d+', r'\g<1>200', s, count=1, flags=re.S)
    s = re.sub(r'(\(class kicad_default.*?\(clearance )[\d.]+', r'\g<1>150', s, count=1, flags=re.S)
    if '(class Power' in s:
        s = s.replace('(class Power\n', '(class Power ' + ' '.join(n for n in names if n in POWER) + '\n', 1)
    # inner layers are planes only: keep the router off them
    for L in ('In1.Cu', 'In2.Cu'):
        s = re.sub(r'(\(layer ' + re.escape(L) + r'\s*\n\s*\(type )signal', r'\1power', s)
    open(out, 'w').write(s)
    print('planes in dsn:', len(re.findall(r'\(plane ', s)), ' layers:', re.findall(r'\(layer (\S+)\s*\n\s*\(type (\w+)', s))

def pour(b=None):
    """GND pours on both outer layers, then fill and save."""
    b = b or pcbnew.LoadBoard(PCB)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone(b, layer, 'GND')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    print('saved', PCB)

def ses(inp):
    b = pcbnew.LoadBoard(PCB)
    pcbnew.ImportSpecctraSES(b, inp)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone(b, layer, 'GND')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    print('saved', PCB)

if __name__ == '__main__':
    {'prep': lambda: prep(), 'dsn': lambda: dsn(sys.argv[2]), 'ses': lambda: ses(sys.argv[2]), 'pour': lambda: pour()}[sys.argv[1]]()
