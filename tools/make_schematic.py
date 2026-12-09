#!/usr/bin/env python3
# Generates weact_rp2350b_breakout.kicad_sch for the WeAct RP2350B development
# breakout board. Written by Claude at Bob Drzyzgula's direction. MIT license.
#
# Five A3 pages: an index (this file) and one sheet per section, each in its
# own .kicad_sch beside it.  The power section (USB-C PD input, sink switch,
# both bucks, JP1, SW1) is drawn with wires so it can be followed; everything
# else is connected by global net labels placed on its pins, so nets cross
# sheets by name.  Rerun after editing:
#     python3 tools/make_schematic.py
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schgen import Schematic, get_symbol, sym_pins, rotate_pins

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'weact_rp2350b_breakout.kicad_sch')
sch = Schematic('WeAct RP2350B development breakout', 'weact_rp2350b_breakout', paper='A3',
                credit='Claude, for R. Drzyzgula.  MIT license.')
# A3 sheets.  Sections are laid out in one coordinate space; each sheet() call
# gives the offset that moves the section onto its page.
PWR = ('Power', 'power.kicad_sch')
WEA = ('WeAct and GPIO headers', 'weact_gpio.kicad_sch')
LED = ('GPIO LEDs', 'leds.kicad_sch')
MISC = ('Buttons, buses and pots', 'buttons_buses_pots.kicad_sch')
WEA_DX, WEA_DY = -309.88, 12.7
sch.short = 'WeAct RP2350B breakout'
for sh in (PWR, WEA, LED, MISC): sch.sheet(*sh)          # page order

# ---------------------------------------------------------------- footprints
FP = dict(
    R0603='Resistor_SMD:R_0603_1608Metric', R0805='Resistor_SMD:R_0805_2012Metric',
    C0603='Capacitor_SMD:C_0603_1608Metric', C0805='Capacitor_SMD:C_0805_2012Metric',
    C1206='Capacitor_SMD:C_1206_3216Metric', LED='LED_SMD:LED_0603_1608Metric', LED0805='LED_SMD:LED_0805_2012Metric',
    RPACK='Resistor_SMD:R_Array_Convex_4x0603', TSOT6='Package_TO_SOT_SMD:TSOT-23-6',
    TSSOP20='Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm',
    USBC='Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12',
    PTC='MCU_breakout:Fuse_3425_8.6x6.4mm', SMB='Diode_SMD:D_SMB',
    IND='MCU_breakout:L_SXN_SMNR6045',
    SOCK2x15='Connector_PinSocket_2.54mm:PinSocket_2x15_P2.54mm_Vertical',
    SOCK1x04='Connector_PinSocket_2.54mm:PinSocket_1x04_P2.54mm_Vertical',
    SOCK1x08='Connector_PinSocket_2.54mm:PinSocket_1x08_P2.54mm_Vertical',
    HDR1x08='Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical',
    HDR1x10='Connector_PinHeader_2.54mm:PinHeader_1x10_P2.54mm_Vertical',
    HDR1x03='Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',
    HDR2x03='Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical',
    XH2='Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical',
    DPDT='Button_Switch_THT:SW_CK_JS202011CQN_DPDT_Straight',
    SPDT='Button_Switch_THT:SW_Slide_SPDT_Straight_CK_OS102011MS2Q',
    HOLE='MountingHole:MountingHole_3.2mm_M3',
    TACT='Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A',
    POT='MCU_breakout:Pot_Bourns_PTV09_3296W_Combo',
    HOLE_M2='MountingHole:MountingHole_2.2mm_M2', HOLE_M25='MountingHole:MountingHole_2.7mm_M2.5',
)

refc = {}
def ref(prefix):
    refc[prefix] = refc.get(prefix, 0) + 1
    return f'{prefix}{refc[prefix]}'

class Col:
    """Stacks symbols downward from (x, y)."""
    def __init__(self, x, y, gap=10.16):
        self.x, self.y, self.gap = x, y, gap
    def put(self, prefix, libid, value, nets, fp='', props=None, dx=0, r=None, rot=None):
        if rot is None:
            rot = 90 if libid in ('Device:R', 'Device:C', 'Device:L', 'Device:Polyfuse', 'Device:R_Pack04') else 0
        pins = rotate_pins(sym_pins(get_symbol(libid)), rot)
        ys = [p['y'] for p in pins] or [0]
        top = max(ys)
        at = (self.x + dx, self.y + top + 2.54)
        rr = r or ref(prefix)
        sch.add(rr, libid, value, at, nets, fp, props, rot=rot)
        self.y = at[1] - min(ys) + self.gap + (5.08 if len(pins) <= 2 else 0)
        return rr

def R(col, value, a, b, fp=FP['R0603'], **kw):
    return col.put('R', 'Device:R', value, {'1': a, '2': b}, fp, **kw)
def C(col, value, a, b='GND', fp=FP['C0603'], **kw):
    return col.put('C', 'Device:C', value, {'1': a, '2': b}, fp, **kw)
def FLAG(col, net):
    return col.put('#FLG', 'power:PWR_FLAG', 'PWR_FLAG', {'1': net}, r=ref('#FLG'))

def LCSC(n): return {'LCSC': n}

# ================================================================ POWER INPUT
sch.sheet(*PWR)
sch.text('POWER INPUT: USB-C PD trigger (CH224A, single-resistor mode).  120k on CFG1 requests 20 V;\n'
         'a JP1 jumper adds a resistor in parallel: 7.15k -> 6.8k = 9 V, 30k -> 24k = 12 V, 105k -> 56k = 15 V.\n'
         'CFG1 is on JP1 pin 4 alone, with 9/12/15 on its neighbours, so only one jumper can select.  No jumper = 20 V.  28 V (210k) is deliberately impossible.  Read at plug-in.\n'
         'Before the PD contract only C2 (1 uF) is on VBUS (USB-C allows 10 uF): Q2/Q1 connect VIN_PD, with the\n'
         'regulators, their capacitors and VIN OUT, only when the CH224A pulls PG low.', (20, 40))
# The power path (USB-C -> fuse -> sink switch -> VIN_PD) is drawn with wires
# so the PD logic can be followed.
# Parts are created in the same order as before so reference numbers hold;
# the wires are added in the PD SINK SWITCH section, once Q1 exists.
def A(prefix, libid, value, at, nets, fp='', props=None, rot=0, wired=(), fields=None):
    rr = ref(prefix)
    sch.add(rr, libid, value, at, nets, fp, props, rot=rot, wired=set(wired), fields=fields)
    return rr
def P(r, n): return sch.pinpos[r][n]
def GNDSYM(pt):
    sch.add(ref('#PWR'), 'power:GND', 'GND', pt, {'1': 'GND'}, wired={'1'},
            fields={'Value': (0, 5.08, None)})
def RIGHT(r, v, dx=2.54):     # fields beside a vertical part (centred text; no justify, which rotates)
    return {'Reference': (dx + 0.55 * len(r), -1.27, None), 'Value': (dx + 0.55 * len(v), 1.27, None)}
ABOVE = {'Reference': (0, -7.62, None), 'Value': (0, -5.08, None)}            # over a horizontal part
RAIL = 81.28                    # VBUS_FUSED / VIN_PD wire
GY = RAIL + 13.97               # PD_GATE wire
PGY = GY + 10.16                # PD_PG at R35
LEDY = PGY + 7.62               # PD OK LED
A('J', 'Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C PD in', (45.72, RAIL + 15.24),
  {'A4': 'VBUS_PD', 'A9': 'VBUS_PD', 'B4': 'VBUS_PD', 'B9': 'VBUS_PD',
   'A1': 'GND', 'A12': 'GND', 'B1': 'GND', 'B12': 'GND', 'S1': 'GND',
   'A5': 'PD_CC1', 'B5': 'PD_CC2', 'A6': None, 'A7': None, 'B6': None, 'B7': None,
   'A8': None, 'B8': None}, FP['USBC'], LCSC('C165948'), wired={'A4', 'A9', 'B4', 'B9'},
  fields={'Reference': (0, -24.13, None), 'Value': (0, -21.59, None)})
A('F', 'Device:Polyfuse', '3A hold 36V (3425L300/36)', (73.66, RAIL), {'1': 'VBUS_PD', '2': 'VBUS_FUSED'},
  FP['PTC'], LCSC('C20349218'), rot=90, wired={'1', '2'}, fields=ABOVE)
A('D', 'Device:D_TVS', 'SMBJ22CA', (83.82, RAIL + 10.16), {'1': 'GND', '2': 'VBUS_FUSED'}, FP['SMB'], rot=90,
  wired={'1', '2'}, fields=RIGHT('D1', 'SMBJ22CA', 3.81))
A('C', 'Device:C', '10uF 50V', (210.82, RAIL + 10.16), {'1': 'VIN_PD', '2': 'GND'}, FP['C1206'], wired={'1', '2'},
  fields=RIGHT('C1', '10uF 50V'))
c = Col(325, 45)
FLAG(c, 'VBUS_PD'); FLAG(c, 'VBUS_FUSED'); FLAG(c, 'VIN_PD'); FLAG(c, 'GND')
A('C', 'Device:C', '1uF 50V', (101.6, RAIL + 10.16), {'1': 'VBUS_FUSED', '2': 'GND'}, FP['C0805'], wired={'1', '2'},
  fields=RIGHT('C2', '1uF 50V'))
A('U', 'MCU_breakout:CH224A', 'CH224A', (127.0, RAIL - 22.86),
  {'1': 'VBUS_FUSED', '8': 'VBUS_FUSED', '9': 'PD_CFG1', '2': None, '3': None,
   '7': 'PD_CC1', '6': 'PD_CC2', '4': None, '5': None, '10': 'PD_PG', '0': 'GND'},
  'MCU_breakout:ESSOP-10_3.9x4.9mm_P1.0mm_EP', LCSC('C42459160'), wired={'1', '8', '10', '0'},
  fields={'Reference': (-3.81, -13.97, None), 'Value': (3.81, -13.97, None)})
JPX, JPY = 264.16, 101.6       # JP1 and its CFG resistors (wired)
A('JP', 'Connector_Generic:Conn_02x03_Odd_Even', 'PD voltage 9/12/15', (JPX, JPY),
  {'1': None, '3': 'PD_R12', '5': None, '2': 'PD_R9', '4': 'PD_CFG1', '6': 'PD_R15'},
  FP['HDR2x03'], wired={'2', '3', '4', '6'},
  fields={'Reference': (1.27, -8.89, None), 'Value': (1.27, -6.35, None)})
# R1 (CFG1) and the 9 V / 15 V resistors on the right, nested so no wires cross;
# the 12 V resistor on the left, from pin 3
CFGX = {'PD_CFG1': JPX + 25.4, 'PD_R9': JPX + 38.1, 'PD_R12': JPX - 15.24, 'PD_R15': JPX + 12.7}
for v, n in zip(('120k 1%', '7.15k 1%', '30k 1%', '105k 1%'), ('PD_CFG1', 'PD_R9', 'PD_R12', 'PD_R15')):
    rr = f"R{refc.get('R', 0) + 1}"
    A('R', 'Device:R', v, (CFGX[n], JPY + (6.35 if n == 'PD_R12' else 11.43)), {'1': n, '2': 'GND'}, FP['R0603'],
      wired={'1', '2'}, fields=RIGHT(rr, v))
A('R', 'Device:R', '1k', (160.02, LEDY), {'1': '+5V', '2': 'PD_LED_A'}, FP['R0603'], rot=270, wired={'1', '2'},
  fields={'Reference': (0, -2.54, None), 'Value': (0, 2.54, None)})
A('D', 'Device:LED', 'PD OK (green)', (143.51, LEDY), {'2': 'PD_LED_A', '1': 'PD_PG'}, FP['LED0805'],
  LCSC('C2297'), wired={'1', '2'}, fields={'Reference': (0, -3.81, None), 'Value': (0, 3.81, None)})
A('J', 'Connector_Generic:Conn_01x02', 'VIN OUT (PD voltage)', (236.22, RAIL), {'1': 'VIN_PD', '2': 'GND'},
  FP['XH2'], wired={'1', '2'}, fields={'Reference': (0, -3.81, None), 'Value': (13.97, 1.27, None)})

# ================================================================ BUCKS
sch.text('REGULATORS: both run from VIN_PD.  EN dividers keep them off below ~6.5 V,\n'
         'so a 5 V-only adapter leaves the rails off.', (20, 150))
# 3.3 V: the adjustable AP63201 (same family, but 500 kHz, forced PWM) with a
# feedback divider and a 6.8 uH inductor, as Diodes recommends for 3.3 V at
# 500 kHz, because the fixed AP63203 was out of stock everywhere (Dec 2026).
# Both bucks are drawn with wires.  (UX, UY) is the regulator; its rail runs
# along UY - 12.7 from the inductor to the output capacitors.
UY = 185.42
BUCK = {'5V': 60.96, '3V3': 195.58}
def nxt(prefix): return f"{prefix}{refc.get(prefix, 0) + 1}"
def VPART(prefix, libid, v, at, nets, fp, props=None):
    return A(prefix, libid, v, at, nets, fp, props, wired=set(nets), fields=RIGHT(nxt(prefix), v))
CAPX = {'5V': (58.42, 73.66), '3V3': (66.04, 81.28)}       # output caps, from UX
for name, part, out, lc in (('5V', 'AP63205WU', '+5V', 'C2071056'), ('3V3', 'AP63201WU', '+3V3', 'C2071044')):
    UX = BUCK[name]
    VPART('C', 'Device:C', '10uF 50V', (UX - 33.02, UY + 1.27), {'1': 'VIN_PD', '2': 'GND'}, FP['C1206'])
    VPART('R', 'Device:R', '100k', (UX - 20.32, UY + 1.27), {'1': 'VIN_PD', '2': f'EN_{name}'}, FP['R0603'])
    VPART('R', 'Device:R', '22k', (UX - 20.32, UY + 11.43), {'1': f'EN_{name}', '2': 'GND'}, FP['R0603'])
    A('U', f'Regulator_Switching:{part}', part, (UX, UY),
      {'3': 'VIN_PD', '2': f'EN_{name}', '4': 'GND', '5': f'SW_{name}', '6': f'BST_{name}',
       '1': 'FB_3V3' if name == '3V3' else out},
      FP['TSOT6'], LCSC(lc), wired={'1', '2', '3', '4', '5', '6'},
      fields={'Reference': (0, -10.16, None), 'Value': (0, -7.62, None)})
    A('C', 'Device:C', '100nF', (UX + 17.78, UY - 5.08), {'1': f'BST_{name}', '2': f'SW_{name}'}, FP['C0603'],
      rot=180, wired={'1', '2'}, fields=RIGHT(nxt('C'), '100nF'))
    lv = '4.7uH 3.3A (Isat 5A)' if name == '5V' else '6.8uH 3A (Isat 3.9A)'
    A('L', 'Device:L', lv, (UX + 27.94, UY - 12.7), {'1': f'SW_{name}', '2': '5V_BUCK' if name == '5V' else out},
      FP['IND'], rot=90, wired={'1', '2'}, fields=ABOVE)
    for cx in CAPX[name]:
        VPART('C', 'Device:C', '22uF 25V', (UX + cx, UY - 8.89), {'1': out, '2': 'GND'}, FP['C1206'])
    sch.add(ref('#FLG'), 'power:PWR_FLAG', 'PWR_FLAG', (UX + CAPX[name][1] + 7.62, UY - 12.7), {'1': out},
            wired={'1'})

# ================================================================ POWER MODE
sch.text('POWER switch SW1.  BOARD: AP63201 on, WeAct LDO off (EN low).\n'
         'WEACT USB: AP63201 off, WeAct LDO on, MCU + 3V3 rail run from the WeAct USB-C.\n'
         'The 5 V rail is fed by the WeAct USB through its reverse-blocking switch (U2 on the WeAct).', (20, 264))
SWX, SWY = BUCK['3V3'] - 7.62, UY + 25.4    # under the AP63201, wired to its EN node
A('SW', 'Switch:SW_Slide_DPDT', 'POWER: BOARD / WEACT USB', (SWX, SWY),
  {'1': None, '2': 'EN_3V3', '3': 'GND', '4': 'GND', '5': 'WEACT_EN', '6': None}, FP['DPDT'],
  wired={'2', '3', '4', '5'}, fields={'Reference': (0, -8.89, None), 'Value': (0, 12.7, None)})

# ================================================================ WEACT SOCKETS
sch.sheet(*WEA, WEA_DX, WEA_DY)
sch.text('WeAct RP2350B sockets.  Rows from the WeAct STEP model and the square GND pads;\n'
         'Odd pins on the row nearer the board centre line of each footprint: J3 odd = inner row,\n'
         'J4 odd = outer row (keeps both footprints unmirrored).  Column c counted from the VBUS/GND end.', (330, 22))
top_outer = ['WEACT_VBUS', 'GND', 'ADC_VREF'] + [f'GP{n}' for n in range(1, 24, 2)]
top_inner = ['+5V', 'GND', 'GP0'] + [f'GP{n}' for n in range(2, 25, 2)]
bot_outer = ['GND', 'GND', '+3V3', 'RUN'] + [f'GP{n}' for n in range(46, 25, -2)]
bot_inner = ['GND', 'WEACT_EN', '+3V3', 'GP47'] + [f'GP{n}' for n in range(45, 24, -2)]
def two_row(inner, outer):
    d = {}
    for i in range(15):
        d[str(2 * i + 1)] = inner[i]; d[str(2 * i + 2)] = outer[i]
    d = {k: (None if v == 'WEACT_VBUS' else v) for k, v in d.items()}
    return d
c = Col(360, 40, gap=20)
c.put('J', 'Connector_Generic:Conn_02x15_Odd_Even', 'WeAct GP0-24 side', two_row(top_inner, top_outer), FP['SOCK2x15'])
c.put('J', 'Connector_Generic:Conn_02x15_Odd_Even', 'WeAct GP25-47 side', two_row(bot_outer, bot_inner), FP['SOCK2x15'])
c.put('J', 'Connector_Generic:Conn_01x04', 'WeAct SWD socket',
      {'1': '+3V3', '2': 'SWDIO', '3': 'SWCLK', '4': 'GND'}, FP['SOCK1x04'])
c.put('J', 'Connector_Generic:Conn_01x03', 'Debug (SWCLK GND SWDIO)',
      {'1': 'SWCLK', '2': 'GND', '3': 'SWDIO'}, FP['HDR1x03'])
c.put('J', 'Connector_Generic:Conn_01x04', 'RUN / VREF', {'1': 'RUN', '2': 'ADC_VREF', '3': '+3V3', '4': 'GND'}, FP['HDR1x03'].replace('1x03', '1x04'))

# ================================================================ GPIO BREAKOUT
sch.text('GPIO breakout: per bank, a signal row (S), a 3V3 row (V) and a GND row (G)', (480, 36.83))
for bank in range(6):
    c = Col(480 + (bank % 3) * 60, 40 + (bank // 3) * 75, gap=9)
    gp = [f'GP{8 * bank + i}' for i in range(8)]
    c.put('J', 'Connector_Generic:Conn_01x08', f'S GP{8*bank}-{8*bank+7}', {str(i + 1): gp[i] for i in range(8)}, FP['HDR1x08'])
    c = Col(480 + (bank % 3) * 60 + 30, 40 + (bank // 3) * 75, gap=9)
    c.put('J', 'Connector_Generic:Conn_01x08', 'V (3V3)', {str(i + 1): '+3V3' for i in range(8)}, FP['HDR1x08'])
    c.put('J', 'Connector_Generic:Conn_01x08', 'G', {str(i + 1): 'GND' for i in range(8)}, FP['HDR1x08'])
for k, net in enumerate(('+5V', '+3V3', 'GND', 'GND')):
    c = Col(482.6 + k * 30.48, 215)
    c.put('J', 'Connector_Generic:Conn_01x10', f'{net} bus', {str(i + 1): net for i in range(10)}, FP['HDR1x10'])
sch.sheet(*MISC, -360.68, -330.2)           # board mounting holes go with the OLED dock holes
for i in range(4):
    sch.add(ref('H'), 'Mechanical:MountingHole', 'M3 (board)', (670.56 + i * 20.32, 495), {}, FP['HOLE'])
sch.sheet(*WEA, WEA_DX, WEA_DY)

# ================================================================ LED BANKS
sch.sheet(*LED, 0, -309.88)
sch.text('GPIO LEDs: 74LVC541 buffers so the LEDs do not load the pins.  SW2 powers all\n'
         'the LED banks; SW3 powers the GP40-47 (ADC) bank separately.  Unpowered LVC inputs are\n'
         'safe to drive (Ioff).  The LEDs are 1 k from 3.3 V, about 1.3 mA each.', (20, 335))
c = Col(50.8, 557.53)
c.put('SW', 'Switch:SW_SPDT', 'LEDs ON/OFF', {'2': '+3V3', '1': 'VCC_LED', '3': None}, FP['SPDT'])
FLAG(c, 'VCC_LED')
c = Col(111.76, 557.53)
c.put('SW', 'Switch:SW_SPDT', 'ADC LEDs ON/OFF', {'2': 'VCC_LED', '1': 'VCC_LED_ADC', '3': None}, FP['SPDT'])
FLAG(c, 'VCC_LED_ADC')
# 74LVC541: flow-through pinout, inputs A0-A7 on pins 2-9, outputs Y0-Y7 on 18-11
# Bit order is reversed (GP n+0 on A7) so that, with the TSSOP-20's pin
# chirality, each bank's inputs and outputs run in the same direction as its
# LEDs on the board: every channel is then a straight flow-through.
A_PINS = ['9', '8', '7', '6', '5', '4', '3', '2']
Y_PINS = ['11', '12', '13', '14', '15', '16', '17', '18']
for bank in range(6):
    x, y = 43.18 + (bank % 3) * 120.65, 360.68 + (bank // 3) * 95.25     # two rows of three
    vcc = 'VCC_LED_ADC' if bank == 5 else 'VCC_LED'
    c = Col(x, y, gap=18)
    nets = {'20': vcc, '10': 'GND', '1': 'GND', '19': 'GND'}
    for i in range(8):
        n = 8 * bank + i
        nets[A_PINS[i]] = f'GP{n}'
        nets[Y_PINS[i]] = f'LEDY{n}'
    c.put('U', '74xx:74LS541', '74LVC541', nets, FP['TSSOP20'])
    C(c, '100nF', vcc)
    c = Col(x + 45.72, y, gap=10)
    for half in range(2):
        b = 8 * bank + 4 * half
        c.put('RN', 'Device:R_Pack04', '1k x4',      # reversed for the same reason
              {'4': f'LEDY{b}', '3': f'LEDY{b+1}', '2': f'LEDY{b+2}', '1': f'LEDY{b+3}',
               '5': f'LEDA{b}', '6': f'LEDA{b+1}', '7': f'LEDA{b+2}', '8': f'LEDA{b+3}'}, FP['RPACK'])
    c = Col(x + 80.01, y, gap=2.54)
    for i in range(8):
        n = 8 * bank + i
        c.put('D', 'Device:LED', f'GP{n}', {'2': f'LEDA{n}', '1': 'GND'}, FP['LED'])

# ================================================================ PUSHBUTTONS
sch.sheet(*MISC, 0, -434.34)
sch.text('PUSHBUTTONS: ten SMD tact switches to GND.  Each goes through 1 k to its header pin, which has\n'
         'a 10 k pull-up to 3.3 V: reads high, about 0.3 V when pressed.  The 1 k limits the current to\n'
         'about 3 mA if the GPIO is accidentally set as an output driving high.  No internal pull is\n'
         'needed, which also avoids the RP2350-E9 pull-down erratum.', (20, 465))
for i in range(10):
    c = Col(40 + i * 28, 490, gap=6)
    c.put('SW', 'Switch:SW_Push', f'BTN{i + 1}', {'1': 'GND', '2': f'BTN{i + 1}_SW'}, FP['TACT'], LCSC('C318884'))
    R(c, '1k', f'BTN{i + 1}_SW', f'BTN{i + 1}')
    R(c, '10k', '+3V3', f'BTN{i + 1}')
c = Col(330, 490)
c.put('J', 'Connector_Generic:Conn_01x10', 'BUTTONS 1-10', {str(i + 1): f'BTN{i + 1}' for i in range(10)}, FP['HDR1x10'])

# ================================================================ SIGNAL BUSES, OLED DOCKS
sch.sheet(*MISC, -360.68, -330.2)
sch.text('SIGNAL BUSES: ten rows of the lower prototyping grid are bussed (B1-B10), each starting at a pin\n'
         'of the bus header at the MCU end; jumper any GPIO onto any bus.  B1 = SDA and B2 = SCL also run\n'
         'to the two OLED docks, with 4.7 k pull-ups to 3.3 V.  The docks are powered from 3.3 V only\n'
         '(the 1.5 in SH1107 module is rated 2.8-3.3 V, and module pull-ups must not go to 5 V).\n'
         'The two common module pinouts are mirror images, so there is one dock for each.', (380, 465))
c = Col(400, 490)
c.put('J', 'Connector_Generic:Conn_01x10', 'BUS B1-B10', {str(i + 1): f'BUS{i + 1}' for i in range(10)}, FP['HDR1x10'])
c = Col(450, 490, gap=9)
R(c, '4.7k', '+3V3', 'BUS1')
R(c, '4.7k', '+3V3', 'BUS2')
c = Col(500, 490, gap=12)
c.put('J', 'Connector_Generic:Conn_01x04', 'OLED 1.3in: VDD GND SCK SDA',
      {'1': '+3V3', '2': 'GND', '3': 'BUS2', '4': 'BUS1'}, FP['SOCK1x04'])
c.put('J', 'Connector_Generic:Conn_01x04', 'OLED 1.5in: SDA SCL GND VCC',
      {'1': 'BUS1', '2': 'BUS2', '3': 'GND', '4': '+3V3'}, FP['SOCK1x04'])
for i in range(4):
    sch.add(ref('H'), 'Mechanical:MountingHole', 'M2.5 (1.3in OLED)', (579.12 + i * 20.32, 495), {}, FP['HOLE_M25'])
    sch.add(ref('H'), 'Mechanical:MountingHole', 'M2 (1.5in OLED)', (579.12 + i * 20.32, 515), {}, FP['HOLE_M2'])

# ================================================================ POTENTIOMETERS
sch.sheet(*MISC, 0, -335.28)
sch.text('POTENTIOMETERS: six hand-fitted locations, each taking a Bourns PTV09A-1 (9 mm knob pot,\n'
         'linear or audio taper) or a Bourns 3296W (25-turn trimmer).  Nothing else is connected:\n'
         'each pot goes only to its own 3-pin header (end, wiper, end), to be jumpered anywhere.', (20, 545))
for i in range(6):
    c = Col(40 + i * 40, 565, gap=17)
    n = i + 1
    c.put('RV', 'Device:R_Potentiometer', 'PTV09A-1 or 3296W', {'1': f'POT{n}_A', '2': f'POT{n}_W', '3': f'POT{n}_B'}, FP['POT'])
    c.put('J', 'Connector_Generic:Conn_01x03', f'POT{n}', {'1': f'POT{n}_A', '2': f'POT{n}_W', '3': f'POT{n}_B'}, FP['HDR1x03'])

# ================================================================ 3.3 V FEEDBACK (AP63201)
sch.sheet(*PWR)
sch.text('AP63201 feedback: datasheet values\n'
         'for 3.3 V (62k -> 61.9k, E96, stocked):\n'
         '0.8 V x (1 + 196k/61.9k) = 3.33 V.', (BUCK['3V3'] + 50.8, UY + 22.86))
FBX = BUCK['3V3'] + 35.56
VPART('R', 'Device:R', '196k 1%', (FBX, UY - 6.35), {'1': '+3V3', '2': 'FB_3V3'}, FP['R0603'])
VPART('R', 'Device:R', '61.9k 1%', (FBX, UY + 8.89), {'1': 'FB_3V3', '2': 'GND'}, FP['R0603'])
VPART('C', 'Device:C', '100pF', (FBX + 15.24, UY - 6.35), {'1': '+3V3', '2': 'FB_3V3'}, FP['C0603'])

# ================================================================ PD SINK SWITCH
sch.text('PD sink switch: back-to-back P-MOSFETs Q2 + Q1 (common source PD_SRC), on only after the PD contract (CH224A ~PG low,\n'
         '32 V-tolerant).  Their body diodes face opposite ways, so a 5 V rail fed from the WeAct USB can\'t reach USB-C VBUS.\n'
         'Gate at -VIN/2 (100k/100k).  C18 (gate-drain) slows turn-on: ~0.65 A peak into the ~45 uF behind it at 20 V.\n'
         'C19 (gate-source, 22x C18) stops a VBUS step coupling through C18: 5 V step -> 0.2 V, 15 V -> 0.7 V (Vth min 1.7 V).', (70, 141))
A('Q', 'MCU_breakout:PMOS_SO8', 'AO4407A', (190.5, RAIL),
  {'1': 'PD_SRC', '2': 'PD_SRC', '3': 'PD_SRC', '4': 'PD_GATE',
   '5': 'VIN_PD', '6': 'VIN_PD', '7': 'VIN_PD', '8': 'VIN_PD'}, 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
  wired={'1', '2', '3', '4', '5', '6', '7', '8'}, fields={'Reference': (0, -11.43, None), 'Value': (0, -8.89, None)})
A('R', 'Device:R', '100k', (172.72, RAIL + 7.62), {'1': 'PD_SRC', '2': 'PD_GATE'}, FP['R0603'], wired={'1', '2'},
  fields=RIGHT('R34', '100k'))
A('R', 'Device:R', '100k', (172.72, GY + 6.35), {'1': 'PD_GATE', '2': 'PD_PG'}, FP['R0603'], wired={'1', '2'},
  fields=RIGHT('R35', '100k'))
A('C', 'Device:C', '10nF 50V', (190.5, GY), {'1': 'PD_GATE', '2': 'VIN_PD'}, FP['C0603'], rot=90, wired={'1', '2'},
  fields={'Reference': (0, -2.54, None), 'Value': (0, 2.54, None)})
A('Q', 'MCU_breakout:PMOS_SO8', 'AO4407A', (149.86, RAIL),
  {'1': 'PD_SRC', '2': 'PD_SRC', '3': 'PD_SRC', '4': 'PD_GATE',
   '5': 'VBUS_FUSED', '6': 'VBUS_FUSED', '7': 'VBUS_FUSED', '8': 'VBUS_FUSED'}, 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
  rot=180, wired={'1', '2', '3', '4', '5', '6', '7', '8'},
  fields={'Reference': (0, -11.43, None), 'Value': (0, -8.89, None)})
A('C', 'Device:C', '220nF 50V', (167.64, RAIL + 7.62), {'1': 'PD_SRC', '2': 'PD_GATE'}, FP['C0603'], wired={'1', '2'},
  fields={'Reference': (-3.81, -1.27, None), 'Value': (-6.35, 1.27, None)})

# ---- wires for the drawn power path (see POWER INPUT)
W, J = sch.wire, sch.junction
xg, xd, xpg, xt = P('Q1', '4')[0], P('Q1', '7')[0], 139.7, 111.76
xq2d = P('Q2', '7')[0]
W(P('J1', 'A4'), P('F1', '1'))                                     # VBUS -> fuse
taps = [83.82, 101.6, xt]                                          # TVS, C2, CH224A
W(*([P('F1', '2')] + [(x, RAIL) for x in taps] + [(xq2d, RAIL)]))
for x in taps: J((x, RAIL))
W((83.82, RAIL), P('D1', '2')); GNDSYM(P('D1', '1'))
W((101.6, RAIL), P('C2', '1')); GNDSYM(P('C2', '2'))
y8, y1 = P('U1', '8')[1], P('U1', '1')[1]
W((xt, RAIL), (xt, y8), P('U1', '8')); W((xt, y8), (xt, y1), P('U1', '1')); J((xt, y8))
GNDSYM(P('U1', '0'))
# Q2: drains on VBUS_FUSED (left), sources to the common PD_SRC node (right)
W(P('Q2', '8'), P('Q2', '7'), P('Q2', '6'), P('Q2', '5')); J(P('Q2', '7'))
W(P('Q2', '1'), P('Q2', '2'), P('Q2', '3')); J(P('Q2', '3'))
W(P('Q2', '3'), (167.64, RAIL), (172.72, RAIL), P('Q1', '3')); J((167.64, RAIL)); J((172.72, RAIL))
W(P('Q1', '1'), P('Q1', '2'), P('Q1', '3'))
W((167.64, RAIL), P('C19', '1')); W((172.72, RAIL), P('R34', '1'))
W(P('Q1', '5'), P('Q1', '6'), P('Q1', '7'), P('Q1', '8'))           # Q1 drains
J(P('Q1', '7')); J(P('Q1', '8'))
# gate node: Q2 gate (crosses the PD_SRC wire, no connection), C19, R34, R35, Q1 gate, C18
gx2, gy2 = P('Q2', '4'); xgw = 162.56
W((gx2, gy2), (xgw, gy2), (xgw, GY))
W((xgw, GY), (167.64, GY), (172.72, GY), (xg, GY), P('C18', '1'))
J((167.64, GY)); J((172.72, GY)); J((xg, GY))
W(P('C19', '2'), (167.64, GY)); W(P('R34', '2'), (172.72, GY)); W((172.72, GY), P('R35', '1'))
W(P('Q1', '4'), (xg, GY))
W(P('C18', '2'), (xd, GY), P('Q1', '8'))
# drain side -> C1, VIN OUT and on to the regulators
W(P('Q1', '7'), (210.82, RAIL), P('J2', '1')); J((210.82, RAIL))
W((210.82, RAIL), P('C1', '1')); GNDSYM(P('C1', '2'))
j2x, j2y = P('J2', '2')
W((j2x, j2y), (j2x - 2.54, j2y), (j2x - 2.54, j2y + 2.54)); GNDSYM((j2x - 2.54, j2y + 2.54))
# PG: CH224A pin 10 -> R35 (pulls the gate down) and the PD OK LED (crosses VBUS_FUSED, no connection)
px, py = P('U1', '10')
W((px, py), (xpg, py), (xpg, PGY), P('R35', '2'))
W((xpg, PGY), (xpg, LEDY), P('D2', '1')); J((xpg, PGY))
W(P('D2', '2'), P('R5', '2'))
sch.add(ref('#PWR'), 'power:+5V', '+5V', P('R5', '1'), {'1': '+5V'}, wired={'1'}, rot=270,
        fields={'Value': (3.81, 0, 'left')})
# net names on the drawn wires
for net, pt, ang in (('VBUS_PD', (62.23, RAIL), 0), ('VBUS_FUSED', (113.03, RAIL), 0), ('PD_GATE', (173.99, GY), 0),
                     ('PD_SRC', (173.99, RAIL), 0), ('VIN_PD', (199.39, RAIL), 0), ('PD_PG', (xpg, RAIL - 3.81), 90),
                     ('PD_LED_A', (148.59, LEDY), 0)):
    sch.label(net, pt, ang)

# ================================================================ SPI CONNECTOR
sch.sheet(*WEA, WEA_DX, WEA_DY)
sch.text('SPI: buses B3-B5 are MISO (RX), MOSI (RP2350 TX) and SCK, brought with 3.3 V and GND to a\n'
         'shrouded 2x5 box header beside the bus header.  CS and A1-A3 are not bussed: each goes to its own\n'
         'pin of J41, to be jumpered from any GPIO (D/C, reset and the like).\n'
         'A second SPI device can take SCK/MOSI/MISO off the buses with its CS from another GPIO.', (420, 200))
c = Col(440, 215, gap=14)
c.put('J', 'Connector_Generic:Conn_02x05_Odd_Even', 'SPI',
      {'1': '+3V3', '2': 'GND', '3': 'BUS5', '4': 'SPI_A1', '5': 'BUS4', '6': 'SPI_A2',
       '7': 'BUS3', '8': 'SPI_A3', '9': 'SPI_CS', '10': 'GND'}, 'Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical')
c.put('J', 'Connector_Generic:Conn_01x04', 'SPI CS, A1-A3',
      {'1': 'SPI_CS', '2': 'SPI_A1', '3': 'SPI_A2', '4': 'SPI_A3'}, FP['HDR1x03'].replace('1x03', '1x04'))

# ================================================================ 5 V BACK-FEED BLOCK
sch.sheet(*PWR)
sch.text('D51 blocks back-feed: the 5 V rail is also fed from the WeAct USB, and without D51 it would push\n'
         'current back through the AP63205 into VIN_PD (and, with the PD switch on, out to USB-C VBUS,\n'
         'where it could keep the CH224A alive after the adapter is unplugged).  The AP63205 senses\n'
         'its output (FB) after D51, so the rail stays at 5.0 V.', (20, 241))
A('D', 'Device:D_Schottky', 'SS54 (5 A 40 V)', (BUCK['5V'] + 45.72, UY - 12.7), {'1': '+5V', '2': '5V_BUCK'},
  'Diode_SMD:D_SMC', rot=180, wired={'1', '2'}, fields={'Reference': (0, 2.54, None), 'Value': (0, 5.08, None)})

# ---- wires: JP1 + CFG resistors
bx = CFGX['PD_R12']
W(P('JP1', '3'), (bx, JPY), P('R3', '1')); GNDSYM(P('R3', '2'))
sch.label('PD_R12', (bx, JPY), 180)
for pin, rr, net in (('2', 'R2', 'PD_R9'), ('4', 'R1', 'PD_CFG1'), ('6', 'R4', 'PD_R15')):
    px, py = P('JP1', pin); rx, ry = P(rr, '1')
    W((px, py), (rx, py), (rx, ry)); GNDSYM(P(rr, '2'))
    sch.label(net, (rx, py), 0)

# ---- wires: bucks
for name in ('5V', '3V3'):
    UX = BUCK[name]
    U = 'U2' if name == '5V' else 'U3'
    cin, ren, rlo, cb, L = (('C3', 'R6', 'R7', 'C4', 'L1') if name == '5V' else ('C7', 'R8', 'R9', 'C8', 'L2'))
    vy = P(U, '3')[1]
    W((UX - 40.64, vy), (UX - 33.02, vy), (UX - 20.32, vy), P(U, '3')); J((UX - 33.02, vy)); J((UX - 20.32, vy))
    sch.label('VIN_PD', (UX - 40.64, vy), 180)
    W((UX - 33.02, vy), P(cin, '1')); GNDSYM(P(cin, '2'))
    W((UX - 20.32, vy), P(ren, '1'))
    ey = UY + 6.35                                     # EN node between the divider resistors
    W(P(ren, '2'), (UX - 20.32, ey), P(rlo, '1')); J((UX - 20.32, ey))
    W((UX - 20.32, ey), (UX - 12.7, ey), (UX - 12.7, P(U, '2')[1]), P(U, '2'))
    sch.label(f'EN_{name}', (UX - 19.05, ey), 0)
    GNDSYM(P(rlo, '2')); GNDSYM(P(U, '4'))
    # SW node and bootstrap cap
    ry = UY - 12.7
    W(P(U, '5'), (UX + 12.7, P(U, '5')[1]), (UX + 12.7, ry), (UX + 17.78, ry), P(L, '1')); J((UX + 17.78, ry))
    W((UX + 17.78, ry), P(cb, '2'))
    W(P(U, '6'), (UX + 17.78, P(U, '6')[1]), P(cb, '1'))
    sch.label(f'BST_{name}', (UX + 12.7, P(U, '6')[1]), 0)
    sch.label(f'SW_{name}', (UX + 19.05, ry), 0)
    caps = ('C5', 'C6') if name == '5V' else ('C9', 'C10')
    flag = '#FLG5' if name == '5V' else '#FLG6'
    out = '+5V' if name == '5V' else '+3V3'
    if name == '5V':
        # inductor -> D51 -> +5 V rail; FB senses the rail after D51
        W(P('L1', '2'), P('D51', '2')); sch.label('5V_BUCK', (UX + 32.385, ry), 0)
        fbx = UX + 53.34
        W(P('D51', '1'), (fbx, ry))
        W(P(U, '1'), (fbx, P(U, '1')[1]), (fbx, ry)); J((fbx, ry))
        rail = [fbx]
    else:
        # inductor -> +3V3 rail; R32/C17 to the FB node, R33 to GND
        W(P(U, '1'), (FBX, P(U, '1')[1])); J((FBX, P(U, '1')[1]))
        W(P('R32', '2'), (FBX, P(U, '1')[1]), P('R33', '1')); GNDSYM(P('R33', '2'))
        W(P('C17', '2'), P('R32', '2')); J(P('R32', '2'))
        W(P('L2', '2'), (FBX, ry)); J((FBX, ry))
        W((FBX, ry), P('R32', '1')); W((FBX + 15.24, ry), P('C17', '1'))
        sch.label('FB_3V3', (FBX - 6.35, P(U, '1')[1]), 0)
        rail = [FBX, FBX + 15.24]
        J((FBX + 15.24, ry))
    xs = [UX + cx for cx in CAPX[name]]
    W(*[(x, ry) for x in rail + xs], P(flag, '1'))
    for x, cc in zip(xs, caps):
        J((x, ry)); GNDSYM(P(cc, '2'))
    sch.add(ref('#PWR'), f'power:{out}', out, P(flag, '1'), {'1': out}, wired={'1'}, rot=270,
            fields={'Value': (3.81, 0, 'left')})
# SW1: EN_3V3 tap, GND, WEACT_EN
UX = BUCK['3V3']
W((UX - 12.7, UY + 6.35), P('SW1', '2')); J((UX - 12.7, UY + 6.35))
W(P('SW1', '3'), (SWX, P('SW1', '3')[1]), P('SW1', '4')); GNDSYM((SWX, P('SW1', '3')[1]))
J((SWX, P('SW1', '3')[1]))
sx, sy = P('SW1', '5')
W((sx, sy), (sx + 7.62, sy)); sch.label('WEACT_EN', (sx + 7.62, sy), 0)

sch.text('WeAct RP2350B development breakout: schematic index\n\n'
         'Nets cross between sheets by name (global labels); power symbols (GND, +5V, +3V3) are global too.\n'
         'Reference designators are unique across all sheets.', (30.48, 40.64), root=True)
# Only write the files when run as a script: the checkers and make_pcb.py load
# this module just to read the intended nets (sch.comps).
if __name__ == '__main__':
    sch.write(OUT)
    print('wrote', OUT, 'parts:', len(sch.comps))
