#!/usr/bin/env python3
# JLCPCB assembly BOM (Comment, Designator, Footprint, JLCPCB Part #) from the
# schematic netlist: SMD parts only. The through-hole parts are listed in
# bom_jlcpcb_hand_solder.csv, in the same format, for ordering elsewhere.
# Parts with no LCSC field in the schematic get a blank part number.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
#
#   kicad-cli sch export netlist --format kicadxml -o /tmp/net.xml weact_rp2350b_breakout.kicad_sch
#   python3 tools/make_bom.py /tmp/net.xml bom_jlcpcb.csv
#
# Written as UTF-8 with a byte-order mark so Excel shows the header's
# full-width parentheses (copied from JLCPCB's sample) correctly.
import sys, re, csv, collections
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()

def nat(r):
    m = re.match(r'([A-Z]+)(\d+)', r)
    return m.group(1), int(m.group(2))

# Rows whose per-part values are only labels (GPIO LEDs, button numbers,
# S/V/G headers, pot headers) are merged under one comment.
MERGE = [
    (lambda ref, val, fp: ref.startswith('D') and val.startswith('GP'), 'LED 0603 red (GPIO indicators)'),
    (lambda ref, val, fp: ref.startswith('SW') and val.startswith('BTN'), 'Tact switch 5.1x5.1 SMD (XKB TS-1187A)'),
    (lambda ref, val, fp: 'PinHeader_1x08' in fp, 'Pin header 1x08 2.54 mm male'),
    (lambda ref, val, fp: 'PinHeader_1x03' in fp, 'Pin header 1x03 2.54 mm male'),
    (lambda ref, val, fp: 'PinHeader_1x10' in fp, 'Pin header 1x10 2.54 mm male'),
    (lambda ref, val, fp: 'PinSocket_1x04' in fp, 'Pin socket 1x04 2.54 mm female'),
    (lambda ref, val, fp: 'PinSocket_2x15' in fp, 'Pin socket 2x15 2.54 mm female'),
    (lambda ref, val, fp: 'SW_Slide_SPDT' in fp, 'Slide switch SPDT (C&K OS102011MS2Q)'),
]
DESCR = {   # clearer comments for the remaining parts
    'SW_CK_JS202011CQN': 'Slide switch DPDT (C&K JS202011CQN)',
    'PinHeader_2x03': 'Pin header 2x03 2.54 mm male',
    'IDC-Header_2x05': 'Shrouded box header 2x5 2.54 mm (IDC)',
    'SOIC-8_3.9x4.9mm': 'P-MOSFET AO4407A (30 V, 20 V gate, SO-8)',
    'PinHeader_1x04': 'Pin header 1x04 2.54 mm male',
    'Fuse_1812': 'PTC resettable fuse 1812, 3A hold, rated 30V or more',
    'D_SMB': 'TVS diode SMBJ22CA (bidirectional, 22V standoff)',
    'JST_XH_B2B-XH-A': 'JST XH 2-pin vertical (B2B-XH-A)',
    'Pot_Bourns_PTV09_3296W': 'Pot: Bourns PTV09A-1 or 3296W (choose value/taper)',
    'R_Array_Convex_4x0603': '1k x4 resistor array 0603 convex',

}
THT = ('IDC-Header', 'PinHeader', 'PinSocket', 'SW_Slide', 'SW_CK_JS', 'JST_XH', 'Pot_Bourns')

# LCSC numbers chosen on JLCPCB's site (Bob, Dec 2026), keyed by the row's first
# designator; they fill in rows the schematic has no LCSC field for. Many are
# JLCPCB's own matches from the BOM upload.
CHOSEN = {'F1': 'C20349218', 'J1': 'C165948', 'RN1': 'C20197', 'SW4': 'C318884', 'U1': 'C42459160', 'U2': 'C2071056', 'J2': 'C158012', 'J3': 'C25503127', 'J5': 'C41431927', 'J6': 'C49257', 'J8': 'C706880', 'J26': 'C54950809', 'SW1': 'C221663', 'SW2': 'C221829', 'C5': 'C12891', 'C1': 'C13585', 'C4': 'C14663', 'C2': 'C28323', 'R5': 'C21190', 'R6': 'C25803', 'R11': 'C25804', 'R30': 'C23162', 'R7': 'C31850', 'R1': 'C25808', 'R4': 'C2933128', 'R3': 'C22984', 'R2': 'C2933254', 'D1': 'C3019969', 'D3': 'C2286', 'D2': 'C2297', 'U4': 'C53552927', 'Q1': 'C16072', 'L1': 'C135302', 'L2': 'C135303',
          'C17': 'C14858', 'C18': 'C57112', 'C19': 'C669503', 'R32': 'C100840', 'R33': 'C23091', 'D51': 'C16103'}

rows = collections.OrderedDict()
for c in root.find('components'):
    ref, val = c.get('ref'), c.findtext('value') or ''
    fp = (c.findtext('footprint') or '').split(':')[-1]
    if ref.startswith(('H', 'PROTO')):
        continue                                    # mounting holes, proto grids: no parts
    lcsc = {f.get('name'): f.text for f in c.iter('field')}.get('LCSC') or ''
    comment = val
    for test, name in MERGE:
        if test(ref, val, fp):
            comment = name; break
    else:
        for k, d in DESCR.items():
            if k in fp: comment = d
    if ref == 'D2': comment = 'LED 0805 green (PD OK)'
    if ref == 'L1': comment = '4.7uH inductor 6x6 mm, Isat 4.97 A, 3.3 A, 33 mOhm (SMNR6045-4R7MT)'
    if ref == 'L2': comment = '6.8uH inductor 6x6 mm, Isat 3.9 A, 3 A, 40 mOhm (SMNR6045-6R8MT)'
    key = (comment, fp, lcsc)
    rows.setdefault(key, []).append(ref)

out = []
for (comment, fp, lcsc), refs in rows.items():
    refs.sort(key=nat)
    lcsc = lcsc or CHOSEN.get(refs[0], '')
    out.append((any(t in fp for t in THT), nat(refs[0]), comment, ','.join(refs), fp, lcsc))
out.sort()
# Through-hole parts are hand-soldered (all extended parts at JLCPCB, and
# priced per joint), so they go to a separate list, not the assembly BOM.
def write(path, rows_):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, lineterminator='\r\n')
        w.writerow(['Comment', 'Designator', 'Footprint', 'JLCPCB Part #（optional）'])
        for tht, _, comment, refs, fp, lcsc in rows_:
            w.writerow([comment, refs, fp, lcsc])
    print(f'{len(rows_)} rows written to {path}')
write(sys.argv[2], [r for r in out if not r[0]])
write(sys.argv[2].replace('.csv', '_hand_solder.csv'), [r for r in out if r[0]])
