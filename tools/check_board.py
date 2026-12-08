#!/usr/bin/env python3
# Checks that every pad on the board carries the net the schematic generator
# gives it. Written by Claude at Bob Drzyzgula's direction. MIT license.
import os, sys, importlib.util
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('m', os.path.join(HERE, 'make_schematic.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
b = pcbnew.LoadBoard(os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb'))
F = {f.GetReference(): f for f in b.GetFootprints()}
bad = 0
for ref, lib, val, pins, fp, props in m.sch.comps:
    if ref.startswith('#'): continue
    if ref not in F: print('missing footprint', ref); bad += 1; continue
    for p in F[ref].Pads():
        want = pins.get(p.GetNumber()) or ''
        if p.GetNetname() != want and not (want == '' and p.GetNetname().startswith('unconnected')):
            print(ref, p.GetNumber(), 'board', p.GetNetname(), 'schematic', want); bad += 1
print('board matches schematic' if not bad else f'{bad} mismatches')
