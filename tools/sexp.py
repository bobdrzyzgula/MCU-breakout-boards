# Tiny S-expression reader/writer for KiCad files. Written by Claude at Bob's direction.
import re
tok_re = re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+)')
class Sym(str): pass
def parse(text):
    stack=[[]]; pos=0
    for m in tok_re.finditer(text):
        t=m.group(1)
        if t=='(': stack.append([])
        elif t==')':
            l=stack.pop(); stack[-1].append(l)
        elif t.startswith('"'): stack[-1].append(t[1:-1].replace('\\n','\n').replace('\\"','"').replace('\\\\','\\'))
        else: stack[-1].append(Sym(t))
    return stack[0][0]
def dump(x, ind=0):
    if isinstance(x, list):
        if not x: return '()'
        simple = all(not isinstance(e,list) for e in x)
        if simple: return '('+' '.join(dump(e) for e in x)+')'
        s='('+dump(x[0])
        for e in x[1:]:
            s+='\n'+'  '*(ind+1)+dump(e,ind+1) if isinstance(e,list) else ' '+dump(e)
        return s+')'
    if isinstance(x, Sym): return str(x)
    if isinstance(x,(int,float)):
        if isinstance(x,float): return ('%.4f'%x).rstrip('0').rstrip('.')
        return str(x)
    return '"'+str(x).replace('\\','\\\\').replace('"','\\"').replace('\n','\\n')+'"'
def find(l, key): return [e for e in l if isinstance(e,list) and e and e[0]==key]
def find1(l,key):
    r=find(l,key); return r[0] if r else None
