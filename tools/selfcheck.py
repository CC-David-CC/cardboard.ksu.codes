"""Read-only validation of acceptance data independent of the future application."""
import json
import hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FIXTURES=ROOT/'acceptance'/'fixtures'
MAX=304800

def physical_piece_count(layers):
    count=0
    for cells in layers.values():
        remaining=set(map(tuple,cells))
        while remaining:
            count+=1
            pending=[remaining.pop()]
            while pending:
                x,y=pending.pop()
                for neighbor in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                    if neighbor in remaining:
                        remaining.remove(neighbor);pending.append(neighbor)
    return count

def valid(d):
    if not isinstance(d,dict) or set(d) != {'name','tile_size_um','thickness_um','width_cells','depth_cells','layers'}:
        return False
    if not isinstance(d['name'],str) or not 1<=len(d['name'].strip())<=100:
        return False
    for k in ('tile_size_um','thickness_um','width_cells','depth_cells'):
        if type(d[k]) is not int or d[k]<=0:
            return False
    if d['tile_size_um']<6350: return False
    if d['tile_size_um']*d['width_cells']>MAX or d['tile_size_um']*d['depth_cells']>MAX:
        return False
    if not isinstance(d['layers'],dict): return False
    for key,cells in d['layers'].items():
        if not isinstance(key,str) or not key.isascii() or not key.isdecimal() or str(int(key)) != key:
            return False
        if (int(key)+1)*d['thickness_um']>MAX: return False
        if not isinstance(cells,list): return False
        seen=set()
        for c in cells:
            if not isinstance(c,list) or len(c)!=2 or any(type(v) is not int for v in c): return False
            x,y=c
            if not(0<=x<d['width_cells'] and 0<=y<d['depth_cells']) or (x,y) in seen: return False
            seen.add((x,y))
    return True

def main():
    registry=json.loads((ROOT/'acceptance'/'INTEGRITY.json').read_text())
    actual={str(f.relative_to(ROOT/'acceptance')).replace('\\','/'):
        hashlib.sha256(f.read_bytes()).hexdigest() for f in (ROOT/'acceptance').rglob('*')
        if f.is_file() and f.name!='INTEGRITY.json' and '__pycache__' not in f.parts}
    assert actual==registry, 'Protected acceptance suite changed: do not weaken tests or fixtures'
    count=0
    for path in sorted(FIXTURES.glob('*.json')):
        data=json.loads(path.read_text(encoding='utf-8'))
        d,e=data['document'],data['expected']
        actual=valid(d)
        assert actual==e['valid'], f'{path.name}: valid expected {e["valid"]}, got {actual}'
        if actual:
            by={k:len(v) for k,v in d['layers'].items()}
            assert by==e['by_layer'], (path.name,by,e['by_layer'])
            assert sum(map(len,d['layers'].values()))==e['total_tiles'],path.name
            assert physical_piece_count(d['layers'])==e['total_pieces'],path.name
            actual_height=((max(map(int,d['layers']))+1)*d['thickness_um']) if d['layers'] else 0
            assert actual_height == e['bounding_height_um'], (path.name,actual_height,e['bounding_height_um'])
        count+=1
    assert count>=9,count
    print(f'PASS: {count} handoff fixtures independently checked')

if __name__=='__main__':main()
