"""Import OSM-derived offline graphs once without replacing user destinations."""
import json
from pathlib import Path
from functools import lru_cache

ROOT=Path(__file__).resolve().parent/'maps'
SITES=(221,222,223)


@lru_cache(maxsize=3)
def read_site(ident):
    if ident not in SITES:raise ValueError('未知路网')
    return json.loads((ROOT/f'{ident}.json').read_text(encoding='utf8'))


def install(db):
    with db:
        for ident in SITES:
            if db.execute('SELECT 1 FROM destinations WHERE id=?',(ident,)).fetchone():
                continue
            site=read_site(ident)
            tags=['校园','人文','摄影'] if site['kind']=='校园' else ['自然','人文','摄影']
            desc='OpenStreetMap 公开路网。地点映射到附近的可通行道路节点，里程按道路折线累计。车行范围与通行系数为课程设定。'
            db.execute('INSERT INTO destinations VALUES(?,?,?,?,?,?,?,?)',
                (ident,site['name'],site['kind'],'北京',json.dumps(tags,ensure_ascii=False),0,0,desc))
            for i,row in enumerate(site['nodes']):
                osm,x,y,*poi=row
                if poi:
                    name,category,ref,offset,_=poi
                    description=f'地图要素 {ref}，定位至相距约 {offset:g} 米的道路节点。'
                else:
                    name,category,description=f'道路点 {i}','路口',f'OSM 节点 {osm}'
                db.execute('INSERT INTO nodes VALUES(?,?,?,?,?,?,?)',(ident,i,name,category,x,y,description))
            for u,v,length,way,vehicle,_ in site['edges']:
                factor=round(.55+(way%46)/100,2)
                modes=['walk']+([vehicle] if vehicle else [])
                db.execute('INSERT INTO edges VALUES(?,?,?,?,?,?)',(ident,u,v,length,factor,json.dumps(modes)))
            db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(f'osm:{ident}',site['source_sha256']))


def metadata(db,ident):
    if ident not in SITES:return None
    row=db.execute('SELECT value FROM meta WHERE key=?',(f'osm:{ident}',)).fetchone()
    site=read_site(ident)
    if not row or row[0]!=site['source_sha256']:return None
    return {key:site[key] for key in ('boundary','shapes','scale','way')} | {
        'poi_count':sum(len(n)>3 for n in site['nodes']),
        'buildings':sum(len(n)>3 and n[4]=='建筑' for n in site['nodes']),
        'max_offset':max(n[6] for n in site['nodes'] if len(n)>3),
        'preview':[n[3] for n in site['nodes'][:12] if len(n)>3],
        'node_count':len(site['nodes'])}
