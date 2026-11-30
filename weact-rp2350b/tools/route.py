#!/usr/bin/env python3
# Autoroutes weact_rp2350b_breakout.kicad_pcb with Freerouting, then adds the
# ground pours. Written by Claude at Bob Drzyzgula's direction. MIT license.
#
#   python3 tools/route.py /path/to/freerouting.jar [passes]
#
# Needs Java 21 and xvfb-run (Freerouting wants a display even in batch mode).
import os, re, sys, subprocess, tempfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb')
POWER = ['VBUS_PD', 'VIN_PD', '+5V', '+3V3', 'GND', 'SW_5V', 'SW_3V3', 'VCC_LED', 'VCC_LED_ADC']
MM = pcbnew.FromMM

def fix_classes(dsn):
    """KiCad 7's exporter ignores pattern net classes; rewrite the class block."""
    s = open(dsn).read()
    m = re.search(r'\(class kicad_default ""(.*?)\(circuit', s, re.S)
    names = m.group(1).split()
    default = [n for n in names if n not in POWER]
    power = [n for n in names if n in POWER]
    s = s[:m.start(1)] + ' ' + ' '.join(default) + '\n      ' + s[m.end(1):]
    s = re.sub(r'(\(class kicad_default.*?\(width )\d+', r'\g<1>250', s, count=1, flags=re.S)
    s = s.replace('(class Power\n', '(class Power ' + ' '.join(power) + '\n', 1)
    open(dsn, 'w').write(s)

def main():
    jar = sys.argv[1]; passes = sys.argv[2] if len(sys.argv) > 2 else '40'
    work = tempfile.mkdtemp()
    dsn, ses = os.path.join(work, 'b.dsn'), os.path.join(work, 'b.ses')
    b = pcbnew.LoadBoard(PCB)
    for t in list(b.GetTracks()): b.Remove(t)
    for z in list(b.Zones()): b.Remove(z)
    pcbnew.ExportSpecctraDSN(b, dsn); fix_classes(dsn)
    subprocess.run(['xvfb-run', '-a', 'java', '-jar', jar, '-de', dsn, '-do', ses, '-mp', passes,
                    '--router.max_passes=' + passes, '--router.optimizer.enabled=false',
                    '--gui.enabled=false'], cwd=work, check=False)
    if not os.path.exists(ses): sys.exit('freerouting produced no session file; see ' + work)
    pcbnew.ImportSpecctraSES(b, ses)
    # ground pours, both layers, whole board
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(b.FindNet('GND'))
        z.SetLocalClearance(MM(0.3)); z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.4))
        ol = z.Outline(); ol.NewOutline()
        for x, y in ((0.4, 0.4), (99.6, 0.4), (99.6, 99.6), (0.4, 99.6)):
            ol.Append(MM(x), MM(y))
        b.Add(z)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    print('routed board saved:', PCB)

if __name__ == '__main__':
    main()
