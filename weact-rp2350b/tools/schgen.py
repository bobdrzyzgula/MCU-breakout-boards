# Minimal KiCad 7 schematic writer: places library symbols and connects
# pins with global net labels or drawn wires, over one or more sheets (a root
# index page plus one sub-sheet per section). Written by Claude at Bob's direction.
#
# Every label is a global label, so a net crosses sheets by name and keeps
# that name (no /sheet/ prefix) in the netlist and on the board.
# Callers work in one coordinate space; sheet(name, file, dx, dy) picks the
# sheet that new items go to and the offset that moves them onto it.
import copy, re, uuid, os
from sexp import parse, dump, find, find1, Sym

KICAD_SYMDIR = '/usr/share/kicad/symbols/'
HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL_LIBS = {'MCU_breakout': os.path.join(HERE, '..', 'MCU_breakout.kicad_sym')}

_libs = {}
def _lib(name):
    if name not in _libs:
        path = LOCAL_LIBS.get(name, KICAD_SYMDIR + name + '.kicad_sym')
        _libs[name] = parse(open(path).read())
    return _libs[name]

def get_symbol(libid):
    lib, name = libid.split(':')
    syms = {e[1]: e for e in find(_lib(lib), 'symbol')}
    s = copy.deepcopy(syms[name])
    ext = find1(s, 'extends')
    if ext:
        pname = ext[1]
        parent = get_symbol(lib + ':' + pname)
        props = {p[1]: p for p in find(s, 'property')}
        new = [Sym('symbol'), name]
        for e in parent[2:]:
            if isinstance(e, list) and e[0] == 'property' and e[1] in props:
                new.append(props.pop(e[1]))
            elif isinstance(e, list) and e[0] == 'symbol':
                e[1] = e[1].replace(pname, name, 1); new.append(e)
            else:
                new.append(e)
        s = new
    return s

def sym_pins(sym):
    out = []
    for u in find(sym, 'symbol'):
        m = re.match(r'.*_(\d+)_(\d+)$', u[1]); unit = int(m.group(1))
        for p in find(u, 'pin'):
            at = find1(p, 'at')
            out.append(dict(number=find1(p, 'number')[1], name=find1(p, 'name')[1],
                            x=float(at[1]), y=float(at[2]),
                            ang=float(at[3]) if len(at) > 3 else 0.0, unit=unit))
    return out

def rotate_pins(pins, rot):
    import math
    if not rot: return pins
    out = []
    c, s_ = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
    for p in pins:
        q = dict(p)
        q['x'] = p['x'] * c - p['y'] * s_
        q['y'] = p['x'] * s_ + p['y'] * c
        q['ang'] = (p['ang'] + rot) % 360
        out.append(q)
    return out

def U():
    return str(uuid.uuid4())

def snap(v, g=1.27):
    return round(round(v / g) * g, 4)

class Schematic:
    def __init__(self, title, project, paper='A3', credit=''):
        self.title, self.project, self.paper, self.credit = title, project, paper, credit
        self.root = U()
        self.sheets = []  # dicts: name, file, uuid, items, libsyms, dx, dy
        self.root_items = []
        self.comps = []   # (ref, libid, value, pins->net)
        self.texts = []
        self.pinpos = {}  # ref -> pin number -> (x, y), in the callers' coordinates
        self.cur = None
        self.short = title      # page titles: f'{short}: {sheet name}'

    def sheet(self, name, file, dx=0, dy=0):
        """Send new items to sheet `name` (created on first use), moved by (dx, dy)."""
        sh = next((x for x in self.sheets if x['name'] == name), None)
        if sh is None:
            sh = dict(name=name, file=file, uuid=U(), items=[], libsyms={})
            self.sheets.append(sh)
        sh['dx'], sh['dy'] = snap(dx), snap(dy)
        self.cur = sh

    @property
    def items(self): return self.cur['items']
    @property
    def libsyms(self): return self.cur['libsyms']
    def _t(self, x, y):
        return snap(x + self.cur['dx']), snap(y + self.cur['dy'])

    def _effects(self, size=1.27, hide=False, justify=None):
        e = [Sym('effects'), [Sym('font'), [Sym('size'), size, size]]]
        if justify: e.append([Sym('justify')] + [Sym(j) for j in justify.split()])
        if hide: e.append(Sym('hide'))
        return e

    def add(self, ref, libid, value, at, nets, footprint='', props=None, nc_unused=True, rot=0, wired=(), fields=None):
        """nets: dict pin-number -> net name (None = no-connect).
        wired: pin numbers that get a drawn wire instead of a net label."""
        if libid not in self.libsyms:
            s = get_symbol(libid); s[1] = libid
            self.libsyms[libid] = s
        sym = self.libsyms[libid]
        pins = rotate_pins(sym_pins(sym), rot)
        xu, yu = snap(at[0]), snap(at[1])          # callers' coordinates
        x0, y0 = self._t(xu, yu)                    # on the sheet
        bad = set(nets) - {p['number'] for p in pins}
        if bad: raise ValueError(f'{ref}: unknown pins {bad}')
        node = [Sym('symbol'), [Sym('lib_id'), libid], [Sym('at'), x0, y0, rot], [Sym('unit'), 1],
                [Sym('in_bom'), Sym('no' if ref.startswith('#') else 'yes')],
                [Sym('on_board'), Sym('no' if ref.startswith('#') else 'yes')],
                [Sym('dnp'), Sym('no')], [Sym('uuid'), U()]]
        ys = [p['y'] for p in pins] or [0]
        top = y0 - max(ys) - 2.54; bot = y0 - min(ys) + 2.54
        if any(p['ang'] % 360 == 270 for p in pins): top -= 6.35
        if any(p['ang'] % 360 == 90 for p in pins): bot += 6.35
        allp = [('Reference', ref, (x0, top - 1.27), False),
                ('Value', value, (x0, bot + 1.27), False),
                ('Footprint', footprint, (x0, y0), True),
                ('Datasheet', '~', (x0, y0), True)]
        for k, v in (props or {}).items():
            allp.append((k, v, (x0, y0), True))
        fields = fields or {}
        for k, v, (px, py), hide in allp:
            just = None
            if k in fields:
                dx, dy, just = fields[k]
                px, py = snap(x0 + dx, 0.635), snap(y0 + dy, 0.635)
            hide = hide or (ref.startswith('#') and (k == 'Reference' or ref.startswith('#FLG')))
            node.append([Sym('property'), k, v, [Sym('at'), px, py, rot % 180 if k in fields else rot], self._effects(hide=hide, justify=just)])
        for p in pins:
            node.append([Sym('pin'), p['number'], [Sym('uuid'), U()]])
        node.append([Sym('instances'), [Sym('project'), self.project,
                     [Sym('path'), '/' + self.root + '/' + self.cur['uuid'], [Sym('reference'), ref], [Sym('unit'), 1]]]])
        self.items.append(node)
        used = {}
        self.pinpos[ref] = {p['number']: (snap(xu + p['x']), snap(yu - p['y'])) for p in pins}
        for p in pins:
            px, py = snap(x0 + p['x']), snap(y0 - p['y'])
            if p['number'] in wired: continue
            net = nets.get(p['number'], '__NC__' if nc_unused else None)
            if p['number'] in nets and nets[p['number']] is None:
                net = '__NC__'
            if net == '__NC__':
                # stacked pins (same position) already labelled are fine
                if (px, py) in used: continue
                self.items.append([Sym('no_connect'), [Sym('at'), px, py], [Sym('uuid'), U()]])
                used[(px, py)] = None
                continue
            if (px, py) in used:
                if used[(px, py)] != net: raise ValueError(f'{ref}: stacked pins on different nets')
                continue
            used[(px, py)] = net
            if not ref.startswith('#FLG') or True:
                la = {0: 180, 180: 0, 90: 270, 270: 90}[int(p['ang']) % 360]
                self.items.append(self._glabel(net, px, py, la))
        self.comps.append((ref, libid, value, {p['number']: nets.get(p['number']) for p in pins}, footprint, dict(props or {})))
        return (min(p['x'] for p in pins) if pins else 0, max(p['x'] for p in pins) if pins else 0,
                min(ys), max(ys))

    def _glabel(self, net, x, y, ang):
        just = 'right' if ang in (180, 270) else 'left'
        return [Sym('global_label'), net, [Sym('shape'), Sym('passive')], [Sym('at'), x, y, ang],
                [Sym('fields_autoplaced')], self._effects(justify=just), [Sym('uuid'), U()],
                [Sym('property'), 'Intersheetrefs', '${INTERSHEET_REFS}', [Sym('at'), x, y, 0],
                 self._effects(justify=just, hide=True)]]

    def wire(self, *pts):
        """Polyline through the given points (each segment must be horizontal or vertical)."""
        pts = [self._t(*p) for p in pts]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            self.items.append([Sym('wire'), [Sym('pts'), [Sym('xy'), x1, y1], [Sym('xy'), x2, y2]],
                               [Sym('stroke'), [Sym('width'), 0], [Sym('type'), Sym('default')]], [Sym('uuid'), U()]])

    def junction(self, pt):
        self.items.append([Sym('junction'), [Sym('at'), *self._t(*pt)], [Sym('diameter'), 0],
                           [Sym('color'), 0, 0, 0, 0], [Sym('uuid'), U()]])

    def label(self, net, pt, ang=0):
        self.items.append(self._glabel(net, *self._t(*pt), ang))

    def text(self, s, at, size=2.54, root=False):
        x, y = (snap(at[0]), snap(at[1])) if root else self._t(*at)
        (self.root_items if root else self.items).append([Sym('text'), s, [Sym('at'), x, y, 0],
                           self._effects(size=size, justify='left bottom'), [Sym('uuid'), U()]])

    def _doc(self, uuid_, title, libsyms, items, page):
        doc = [Sym('kicad_sch'), [Sym('version'), 20230121], [Sym('generator'), Sym('eeschema')],
               [Sym('uuid'), uuid_], [Sym('paper'), self.paper],
               [Sym('title_block'), [Sym('title'), title], [Sym('rev'), ''], [Sym('comment'), 1, self.credit]],
               [Sym('lib_symbols')] + list(libsyms.values())]
        return doc + items

    def write(self, path):
        """Root index page at `path`; each sheet in its own file beside it."""
        d = os.path.dirname(os.path.abspath(path))
        items = list(self.root_items)
        for k, sh in enumerate(self.sheets):
            x, y, w, h = 30.48 + (k % 2) * 101.6, 120.65 + (k // 2) * 40.64, 76.2, 25.4
            items.append([Sym('sheet'), [Sym('at'), x, y], [Sym('size'), w, h], [Sym('fields_autoplaced')],
                          [Sym('stroke'), [Sym('width'), 0.1524], [Sym('type'), Sym('solid')]],
                          [Sym('fill'), [Sym('color'), 0, 0, 0, 0.0]], [Sym('uuid'), sh['uuid']],
                          [Sym('property'), 'Sheetname', sh['name'], [Sym('at'), x, y - 0.7112, 0],
                           self._effects(size=2.54, justify='left bottom')],
                          [Sym('property'), 'Sheetfile', sh['file'], [Sym('at'), x, y + h + 0.5926, 0],
                           self._effects(justify='left top')],
                          [Sym('instances'), [Sym('project'), self.project,
                           [Sym('path'), '/' + self.root, [Sym('page'), str(k + 2)]]]]])
            doc = self._doc(sh['uuid'], f"{self.short}: {sh['name']}", sh['libsyms'], sh['items'], k + 2)
            open(os.path.join(d, sh['file']), 'w').write(dump(doc) + '\n')
        doc = self._doc(self.root, self.title, {}, items, 1)
        doc.append([Sym('sheet_instances'), [Sym('path'), '/', [Sym('page'), '1']]])
        open(path, 'w').write(dump(doc) + '\n')
