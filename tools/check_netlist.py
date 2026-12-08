#!/usr/bin/env python3
# Compares KiCad's exported netlist with the nets the generator intended,
# and flags single-pin nets. Written by Claude at Bob's direction.
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
from sexp import parse, find, find1
spec = importlib.util.spec_from_file_location('m', os.path.join(os.path.dirname(__file__), 'make_schematic.py'))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
want = collections.defaultdict(set)
for ref, lib, val, pins, *_ in m.sch.comps:
    if ref.startswith('#'): continue
    for num, net in pins.items():
        if net: want[net].add((ref, num))
net = parse(open(sys.argv[1]).read())
got = {}
for n in find(find1(net, 'nets'), 'net'):
    name = find1(n, 'name')[1].lstrip('/')
    nodes = {(find1(x, 'ref')[1], find1(x, 'pin')[1]) for x in find(n, 'node')}
    got[name] = nodes
ok = True
for name, nodes in want.items():
    g = got.get(name)
    if g != nodes:
        ok = False; print('MISMATCH', name, 'want-not-got', nodes - (g or set()), 'got-not-want', (g or set()) - nodes)
for name, nodes in got.items():
    if not name.startswith('unconnected') and name not in want and not name.startswith('Net-'):
        ok = False; print('EXTRA', name, nodes)
    if name.startswith('Net-') or name.startswith('unconnected'):
        pass
single = [n for n, v in want.items() if len(v) < 2]
print('single-pin nets:', single)
print('nets:', len(want), 'OK' if ok else 'PROBLEMS')
sys.exit(0 if ok else 1)
