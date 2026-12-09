#!/usr/bin/env python3
# Function labels on the silkscreen for the power-corner controls: the PD
# voltage jumper, the three slide switches and the VIN OUT connector. Run
# before tools/silk_tidy.py, which then keeps references clear of these.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
#
#   python3 tools/silk_labels.py [board.kicad_pcb]
#
# Slide-switch convention (C&K OS / JS series): with the actuator at the
# terminal-1 end, terminals 1-2 (and 4-5) are closed.
import os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
TAG = 'silk_labels'          # kept in the text's group name so a rerun replaces them

b = pcbnew.LoadBoard(PCB)
F = {f.GetReference(): f for f in b.GetFootprints()}
old = [d for d in b.GetDrawings()
       if d.GetClass() in ('PCB_TEXT', 'PCB_SHAPE') and d.GetParentGroup() is not None and d.GetParentGroup().GetName() == TAG]
if old:      # rerun: drop the previous labels (pcbnew objects go stale after removals, so reload)
    grp = old[0].GetParentGroup()
    for d in old: grp.RemoveItem(d); b.Remove(d)
    b.Remove(grp)
    pcbnew.SaveBoard(PCB, b); b = pcbnew.LoadBoard(PCB)
    F = {f.GetReference(): f for f in b.GetFootprints()}
grp = pcbnew.PCB_GROUP(b); grp.SetName(TAG); b.Add(grp)

def pad(ref, num):
    for p in F[ref].Pads():
        if p.GetNumber() == num:
            return TOMM(p.GetPosition().x), TOMM(p.GetPosition().y)

def text(s, x, y, rot=0, size=0.8, just=0):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(0.15 if size < 1 else 0.18))
    t.SetTextAngle(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
    if just < 0: t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
    if just > 0: t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    b.Add(t); grp.AddItem(t)

def ring(x, y, r, w=0.15):
    c = pcbnew.PCB_SHAPE(b); c.SetShape(pcbnew.SHAPE_T_CIRCLE); c.SetLayer(pcbnew.F_SilkS)
    c.SetCenter(pcbnew.VECTOR2I(MM(x), MM(y))); c.SetEnd(pcbnew.VECTOR2I(MM(x + r), MM(y))); c.SetWidth(MM(w))
    b.Add(c); grp.AddItem(c)

def hide_ref(*refs):
    for r in refs: F[r].Reference().SetVisible(False)

# ---- JP1: PD voltage select.  CFG1 is pin 4 alone (ringed); 9 V above it,
# 15 V below, 12 V to its left; a jumper from the ringed pin picks one.
# Pins 1 and 5 are unconnected (NC), for parking a jumper.
xc, yc = pad('JP1', '4'); x9, y9 = pad('JP1', '2'); x12, y12 = pad('JP1', '3'); x15, y15 = pad('JP1', '6')
ring(xc, yc, 1.15)
text('9V', x9 + 1.4, y9, just=1)
text('15V', x15 + 1.4, y15, just=1)
text('12V', x12 - 1.4, y12, just=-1)
for nc in ('1', '5'):       # unconnected: somewhere to park a spare jumper
    xn, yn = pad('JP1', nc); text('NC', xn - 1.4, yn, just=-1)
xm = (x12 + xc) / 2
text('PD VOLTAGE', xm, y9 - 2.3)
text('none = 20V', xm, y15 + 2.3)
hide_ref('JP1')

# ---- PD OK LED and the USB-C input
xd, yd = F['D2'].GetPosition().x, F['D2'].GetPosition().y
text('PD OK', TOMM(xd) - 2.4, TOMM(yd), just=-1)
hide_ref('D2')

# ---- slide switches: function down the left side, positions at the ends
def slide(ref, pin_on, pin_off, on, off, title):
    xo, yo = pad(ref, pin_on); _, yf = pad(ref, pin_off)
    s = 1 if yo > yf else -1                     # direction from OFF end to ON end
    text(on, xo - 3.3, yo + s * 1.4, just=-1)
    text(off, xo - 3.3, yf - s * 1.4, just=-1)
    text(title, 197.9, (yo + yf) / 2, rot=90)          # along the board edge
    hide_ref(ref)
slide('SW2', '1', '3', 'ON', 'OFF', 'GPIO LEDs')
slide('SW3', '1', '3', 'ON', 'OFF', 'ADC LEDs')
# SW1 (DPDT): actuator at the 1/4 end -> EN_3V3 released, WeAct LDO disabled
xs1, ys1 = pad('SW1', '1'); _, ys3 = pad('SW1', '3')
s = 1 if ys1 > ys3 else -1
text('BOARD', xs1 - 1.6, ys1 + s * 1.5, just=-1)
text('WEACT USB', xs1 - 1.6, ys3 - s * 1.5, just=-1)
text('POWER', 197.9, (ys1 + ys3) / 2, rot=90)
hide_ref('SW1')

# ---- J2: VIN OUT (raw PD voltage)
xj, yj1 = pad('J2', '1'); _, yj2 = pad('J2', '2')
text('+', xj - 6.4, yj1, size=1.0)
text('-', xj - 6.4, yj2, size=1.0)
text('VIN OUT 9-20V', xj - 8.4, (yj1 + yj2) / 2, rot=90)
hide_ref('J2')

# ---- J6 (SWD debug) and J7 (RUN / ADC VREF), beside the WeAct board
for num, lab in (('1', 'SWCLK'), ('2', 'GND'), ('3', 'SWDIO')):
    x, y = pad('J6', num); text(lab, x - 1.5, y, just=-1)
x, y = pad('J6', '1'); text('SWD', x, y - 2.0)
for num, lab in (('1', 'RUN (reset)'), ('2', 'ADC VREF'), ('3', '3V3'), ('4', 'GND')):
    x, y = pad('J7', num); text(lab, x + 1.5, y, just=1)
hide_ref('J6', 'J7')

# ---- J40 (SPI box header) and J41 (its CS and A1-A3 patch pins), bottom edge
# J40 stands vertically, pin 1 at the bottom right.  Its signal names sit
# between it and the board edge in two columns laid out like the pins
# (left column = even pins, right column = odd), so nobody has to count.
J40 = {'1': '3V3', '3': 'SCK', '5': 'MOSI', '7': 'MISO', '9': 'CS',
       '2': 'GND', '4': 'A1', '6': 'A2', '8': 'A3', '10': 'GND'}
for num, lab in J40.items():
    x, y = pad('J40', num)
    text(lab, 7.4 if int(num) % 2 else 3.9, y, just=-1)
_, ytop = pad('J40', '9')
text('SPI', 4.0, ytop - 2.3, size=1.0)
for num, lab in (('1', 'CS'), ('2', 'A1'), ('3', 'A2'), ('4', 'A3')):
    x, y = pad('J41', num); text(lab, x, y - 2.1)
hide_ref('J40', 'J41')

# ---- RN1-RN12 (LED-buffer resistor packs): their references won't fit beside
# the fan-out, so each gets a label just outside its end
for fp in F.values():
    r = fp.GetReference()
    if r.startswith('RN'):
        x, y = TOMM(fp.GetPosition().x), TOMM(fp.GetPosition().y)
        text(r, x - 2.2, y, just=-1)

pcbnew.SaveBoard(PCB, b)
print('silk labels added')
