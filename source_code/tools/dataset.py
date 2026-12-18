"""Batch JSON import/export. Stop the app before importing; one transaction."""
import argparse
import json
import math
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from data import create_database,FACILITIES,OSM_FACILITIES


def validate(entry):
    d,nodes,edges=entry['destination'],entry['nodes'],entry['edges']
    if d['kind'] not in ('景区','校园'):raise ValueError('类型须为景区或校园')
    if not isinstance(d['id'],int) or d['id']<1:raise ValueError('目的地ID须为正整数')
    for key in ('name','city','description'):
        if not isinstance(d[key],str) or not d[key].strip():raise ValueError('目的地文本字段不能为空')
    if not isinstance(d['tags'],list) or any(not isinstance(t,str) for t in d['tags']):raise ValueError('tags须为字符串列表')
    if not math.isfinite(float(d['rating'])) or not 0<=float(d['rating'])<=5:raise ValueError('评价须在0至5之间')
    if not isinstance(d['heat'],int) or d['heat']<0:raise ValueError('热度须为非负整数')
    ids={n['id'] for n in nodes}
    if len(ids)!=len(nodes) or any(not isinstance(i,int) or i<0 for i in ids):raise ValueError('节点ID须为不重复的非负整数')
    if sum(n['category']=='建筑' for n in nodes)<20:raise ValueError('每处至少20栋建筑')
    facilities=[n for n in nodes if n['category'] in FACILITIES+OSM_FACILITIES]
    if len(facilities)<50 or len({n['category'] for n in facilities})<10:raise ValueError('每处至少50个设施与10种受支持设施类别')
    physical={tuple(sorted((e['u'],e['v']))) for e in edges}
    if len(physical)<200:raise ValueError('每处至少200对不同道路端点')
    pairs=set()
    for n in nodes:
        if not all(math.isfinite(float(n[k])) for k in ('x','y')):raise ValueError('节点坐标非法')
    for e in edges:
        if e['u'] not in ids or e['v'] not in ids or e['u']==e['v']:raise ValueError('道路端点不存在或自环')
        if (e['u'],e['v']) in pairs:raise ValueError('重复有向道路')
        pairs.add((e['u'],e['v']))
        if not math.isfinite(float(e['length'])) or e['length']<=0 or not 0<e['congestion']<=1:raise ValueError('道路长度或拥挤系数不合法')
        if not e['modes'] or any(m not in ('walk','bike','cart') for m in e['modes']):raise ValueError('交通权限无效')
        if (d['kind']=='校园' and 'cart' in e['modes']) or (d['kind']=='景区' and 'bike' in e['modes']):raise ValueError('交通工具与目的地类型不匹配')


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['export','import']);p.add_argument('file');p.add_argument('--data-dir',default=str(Path(__file__).resolve().parents[2]/'data'));p.add_argument('--dest',type=int,nargs='*');a=p.parse_args()
    database=Path(a.data_dir)/'travel.db';create_database(database)
    db=sqlite3.connect(database);db.row_factory=sqlite3.Row
    try:
        if a.action=='export':
            entries=[]
            for row in db.execute('SELECT * FROM destinations'):
                d=dict(row)
                if a.dest and d['id'] not in a.dest:continue
                d['tags']=json.loads(d['tags'])
                nodes=[dict(n) for n in db.execute('SELECT * FROM nodes WHERE dest_id=?',(d['id'],))]
                edges=[dict(e) for e in db.execute('SELECT * FROM edges WHERE dest_id=?',(d['id'],))]
                for e in edges:e['modes']=json.loads(e['modes'])
                entries.append(dict(destination=d,nodes=nodes,edges=edges))
            Path(a.file).write_text(json.dumps({'schema':1,'destinations':entries},ensure_ascii=False,indent=2),encoding='utf-8')
        else:
            data=json.loads(Path(a.file).read_text(encoding='utf-8-sig'))
            if data.get('schema')!=1:raise ValueError('不支持的数据版本')
            entries=data['destinations']
            if len({e['destination']['id'] for e in entries})!=len(entries):raise ValueError('重复目的地ID')
            for entry in entries:validate(entry)
            with db:
                for entry in entries:
                    d=entry['destination'];i=d['id']
                    db.execute('DELETE FROM meta WHERE key=?',(f'osm:{i}',))
                    db.execute('INSERT OR REPLACE INTO destinations VALUES(?,?,?,?,?,?,?,?)',(i,d['name'],d['kind'],d['city'],json.dumps(d['tags'],ensure_ascii=False),d['heat'],d['rating'],d['description']))
                    db.execute('DELETE FROM nodes WHERE dest_id=?',(i,));db.execute('DELETE FROM edges WHERE dest_id=?',(i,))
                    db.executemany('INSERT INTO nodes VALUES(?,?,?,?,?,?,?)',[(i,n['id'],n['name'],n['category'],n['x'],n['y'],n.get('description','导入节点')) for n in entry['nodes']])
                    db.executemany('INSERT INTO edges VALUES(?,?,?,?,?,?)',[(i,e['u'],e['v'],e['length'],e['congestion'],json.dumps(e['modes'])) for e in entry['edges']])
            print('导入成功。请重启应用重建内存索引；导入前请自行备份data目录。')
    finally:db.close()


if __name__=='__main__':main()
