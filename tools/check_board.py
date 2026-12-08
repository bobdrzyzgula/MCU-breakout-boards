#!/usr/bin/env python3
# Checks that every pad on the board carries the net the schematic generator
# gives it, that every connected schematic pin has a pad, and that the board
# has no footprints the schematic doesn't (apart from the two prototyping
# grids, which exist only on the board).  Exits 1 on any mismatch.
# Written by Claude at Bob Drzyzgula's direction. MIT license.
import os, sys, importlib.util
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('m', os.path.join(HERE, 'make_schematic.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
b = pcbnew.LoadBoard(os.path.join(os.path.dirname(HERE), 'weact_rp2350b_breakout.kicad_pcb'))
F = {f.GetReference(): f for f in b.GetFootprints()}
BOARD_ONLY = {'PROTO1', 'PROTO2'}
bad = 0
seen = set()
for ref, lib, val, pins, fp, props in m.sch.comps:
    if ref.startswith('#'): continue
    seen.add(ref)
    if ref not in F: print('missing footprint', ref); bad += 1; continue
    nums = {p.GetNumber() for p in F[ref].Pads()}
    for num, net in pins.items():
        if net and num not in nums:
            print(ref, num, 'schematic pin on', net, 'has no pad'); bad += 1
    for p in F[ref].Pads():
        want = pins.get(p.GetNumber()) or ''
        if p.GetNetname() != want and not (want == '' and p.GetNetname().startswith('unconnected')):
            print(ref, p.GetNumber(), 'board', p.GetNetname(), 'schematic', want); bad += 1
for ref in sorted(set(F) - seen - BOARD_ONLY):
    print('footprint not in schematic', ref); bad += 1
print('board matches schematic' if not bad else f'{bad} mismatches')
sys.exit(1 if bad else 0)
