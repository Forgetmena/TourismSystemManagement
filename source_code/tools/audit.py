"""Read-only data audit and independent reference checks for the course fixtures."""
import json
import sqlite3
import sys
from pathlib import Path
from collections import Counter
from math import isfinite
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'source_code'))
from algorithms import Graph, huffman_decompress, huffman_compress, tour
from data import FACILITIES, OSM_FACILITIES
FACILITIES = FACILITIES + OSM_FACILITIES
from branch_bound import exact_cycle


def audit(database):
    db=sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    rows=list(db.execute('SELECT * FROM destinations'))
    checks=[]
    for d in rows:
        ident=d['id']
        nodes=[dict(r) for r in db.execute('SELECT * FROM nodes WHERE dest_id=?',(ident,))]
        edges=[dict(r) for r in db.execute('SELECT * FROM edges WHERE dest_id=?',(ident,))]
        for e in edges:e['modes']=json.loads(e['modes'])
        cnt=Counter(n['category'] for n in nodes)
        physical={frozenset((e['u'],e['v'])) for e in edges}
        g=Graph(nodes,edges,d['kind'])
        assert all(isfinite(e['length']) and e['length']>0 and 0<e['congestion']<=1 for e in edges)
        assert all(set(e['modes'])<=({'walk','bike'} if g.kind=='校园' else {'walk','cart'}) for e in edges)
        walk={(e['u'],e['v']) for e in edges if 'walk' in e['modes']}
        def reach(reverse):
            adj={u:[] for u in g.nodes}
            for u,v in walk:adj[v if reverse else u].append(u if reverse else v)
            stack=[nodes[0]['id']];seen=set(stack)
            while stack:
                for v in adj[stack.pop()]:
                    if v not in seen:seen.add(v);stack.append(v)
            return len(seen)
        assert reach(False)==reach(True)==len(nodes)
        record=dict(id=ident,kind=g.kind,nodes=len(nodes),buildings=cnt['建筑'],facilities=sum(cnt[c] for c in FACILITIES),categories=sum(cnt[c]>0 for c in FACILITIES),junctions=cnt['路口'],arcs=len(edges),roads=len(physical),strongly_connected=True)
        assert record['buildings']>=20 and record['facilities']>=50 and record['categories']>=10 and len(physical)>=200
        checks.append(record)
    counts={t:db.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ('destinations','nodes','edges','users','diaries')}
    assert counts['destinations']>=200 and counts['users']>=10
    for row in db.execute('SELECT raw_size,body FROM diaries'):
        raw=huffman_decompress(row['body'])
        assert len(raw)==row['raw_size'] and raw.decode('utf8') and huffman_compress(raw)==row['body']
    db.close()
    return dict(counts=counts,kinds=dict(Counter(d['kind'] for d in rows)),graphs=checks,compression_roundtrips=counts['diaries'])


if __name__=='__main__':
    result=audit(sys.argv[1] if len(sys.argv)>1 else ROOT/'data/travel.db')
    (ROOT/'document/data_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(result['counts'],result['kinds'])
