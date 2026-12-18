"""Build offline ODbL maps from a Geofabrik Beijing .osm.pbf. Requires osmium and shapely."""
import argparse
from collections import defaultdict, Counter
import hashlib
import json
import math
from pathlib import Path
import osmium
from shapely.geometry import Point, Polygon
from shapely import prepare

SITES = [
 (221,279303636,'北京邮电大学（西土城校区）','校园',['南门','教三楼','北邮体育馆','校史馆','明光楼','教一楼','科学会堂','教二楼','学生活动中心','行政办公楼','北门','西门','东门']),
 (222,1330709889,'北京大学（燕园）','校园',['西门','百周年纪念讲堂','北京大学图书馆','未名湖石','博雅塔','第一教学楼','第二教学楼','邱德拔体育馆','化学北楼','遥感楼']),
 (223,29228773,'颐和园','景区',['东宫门','佛香阁','文昌阁','铜牛','德和园','排云殿','西宫门','谐趣园','苏州街','香岩宗印之阁','景明楼','廓如亭','画中游'])]
TYPES = {'bench':'长椅','toilets':'卫生间','shelter':'休息亭','parking':'停车场','restaurant':'餐厅','cafe':'咖啡馆','fast_food':'快餐店','ferry_terminal':'游船码头','vending_machine':'自动售货机','boat_rental':'租船点','police':'警务站','food_court':'餐饮区','bicycle_parking':'自行车停车点','bank':'银行','atm':'取款机','hospital':'医院','post_office':'邮局','library':'图书馆','charging_station':'充电站','parcel_locker':'快递柜','post_box':'邮筒','pharmacy':'药店','supermarket':'超市','convenience':'便利店','books':'书店','laundry':'洗衣店','kiosk':'售货亭','gift':'纪念品店','ticket':'售票点','bakery':'面包店','hairdresser':'理发店','ice_cream':'冰淇淋店'}
WAYS={'footway','pedestrian','path','steps','living_street','service','residential','cycleway','unclassified','track'}
BOXES=[(116.337,39.951,116.367,39.970),(116.252,39.974,116.296,40.014),(116.290,39.980,116.342,40.018)]


class Reader(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.features=[]

    def take(self,obj,kind,first):
        if not obj.tags or not any(w<first.lon<e and s<first.lat<n for w,s,e,n in BOXES):
            return
        fields='name name:zh highway foot bicycle oneway oneway:foot oneway:bicycle access amenity tourism shop building landuse leisure natural historic barrier entrance water waterway service man_made'.split()
        tags={k:obj.tags[k] for k in fields if k in obj.tags}
        if not tags:return
        pts=[[obj.id,obj.location.lon,obj.location.lat]] if kind=='n' else [[n.ref,n.lon,n.lat] for n in obj.nodes if n.location.valid()]
        self.features.append([kind,obj.id,tags,pts])

    def node(self,obj):
        if obj.tags:self.take(obj,'n',obj.location)

    def way(self,obj):
        if obj.nodes and obj.nodes[0].location.valid():self.take(obj,'w',obj.nodes[0])

    def area(self,obj):
        # Lakes with islands are OSM relations, not single closed ways.
        if obj.from_way() or obj.orig_id() not in (2308772,21716245):return
        for ring in obj.outer_rings():
            rings=[ring,*obj.inner_rings(ring)]
            paths=[[[n.ref,n.lon,n.lat] for n in r] for r in rings]
            self.features.append(['lake',obj.orig_id(),{},paths])


def build(features,site):
    ident,wid,name,kind,priority=site
    boundary=next(p for k,i,t,p in features if k=='w' and i==wid)
    poly=Polygon([n[1:] for n in boundary])
    area=poly.buffer(.000035)
    prepare(area)
    west,south,east,north=poly.bounds
    dx=111195*math.cos(math.radians((north+south)/2))
    width,height=(east-west)*dx,(north-south)*111195
    unit=max(width,height)/940
    def project(x,y):
        return (round(500+((x-west)*dx-width/2)/unit,3),round(500+((north-y)*111195-height/2)/unit,3))
    def inside(x,y):
        return west-.0001<x<east+.0001 and south-.0001<y<north+.0001 and area.covers(Point(x,y))
    coords={}; roads={}; adj=defaultdict(set); pois=[]; shapes=[]
    for k,oid,t,pts in features:
        if k=='lake':
            if (ident,oid) in [(222,21716245),(223,2308772)]:
                shapes.insert(0,['lake',[[project(x,y) for _,x,y in ring] for ring in pts]])
            continue
        if not pts or oid==wid:continue
        if not any(west-.001<x<east+.001 and south-.001<y<north+.001 for _,x,y in pts):continue
        hw=t.get('highway')
        if k=='w' and hw in WAYS and t.get('foot') not in ('no','private') and t.get('access') not in ('no','private'):
            for a,b in zip(pts,pts[1:]):
                u,x,y=a;v,xx,yy=b
                if u==v or not inside(x,y) or not inside(xx,yy):continue
                length=round(math.hypot((x-xx)*dx,(y-yy)*111195),2)
                if length<=0:continue
                coords[u]=project(x,y);coords[v]=project(xx,yy)
                bike=(hw in ('service','residential','living_street','cycleway','unclassified') or t.get('bicycle') in ('yes','designated')) and t.get('bicycle') not in ('no','dismount','private')
                vehicle=t.get('oneway:bicycle',t.get('oneway'))
                if t.get('oneway:foot') in ('yes','1','-1'):continue
                for f,g,rev in [(u,v,False),(v,u,True)]:
                    ok=bike and not ((rev and vehicle in ('yes','1')) or (not rev and vehicle=='-1'))
                    roads[f,g]=(length,oid,ok,hw)
                    adj[f].add(g)
            continue
        title=t.get('name:zh') or t.get('name','')
        if len(pts)>3 and pts[0][0]==pts[-1][0]:
            geom=Polygon([n[1:] for n in pts])
            pt=geom.representative_point()
            x,y=pt.x,pt.y
            if not inside(x,y):continue
            shape=('water' if t.get('natural')=='water' else 'building' if 'building' in t else 'green' if t.get('leisure') in ('garden','pitch','park') or t.get('natural')=='wood' or t.get('landuse') in ('grass','forest') else None)
            if shape:shapes.append([shape,[project(x,y) for _,x,y in pts]])
        elif k=='n':
            _,x,y=pts[0]
            if not inside(x,y):continue
        else:continue
        cat=TYPES.get(t.get('amenity')) or TYPES.get(t.get('shop'))
        if cat and '食堂' in title:cat='食堂'
        if not cat and title and ('building' in t or title in priority or 'historic' in t or t.get('tourism') in ('attraction','museum','viewpoint') or t.get('barrier')=='gate'):
            cat='建筑'
        if not cat:continue
        if not title and cat=='建筑':continue
        key=priority.index(title) if title in priority else (40 if title else 50)
        pois.append((key,oid,k,title,cat,project(x,y)))
    # Only actual consecutive OSM nodes form roads. Keep the largest walkable component.
    rest=set(coords);main=set()
    while rest:
        queue=[rest.pop()];seen=set(queue)
        for u in queue:
            for v in adj[u]:
                if v in rest:rest.remove(v);seen.add(v);queue.append(v)
        if len(seen)>len(main):main=seen
    used={};counts=Counter();unique=Counter();snap=[]
    for rank,oid,k,title,cat,point in sorted(pois):
        if cat=='建筑' and (counts[cat]>=70 or unique[title] or title in ('Summer','北京交通大学附属中学分校')):continue
        key=min(main-used.keys(),key=lambda i:(math.dist(coords[i],point),i))
        offset=round(math.dist(coords[key],point)*unit,1)
        if offset>45:continue
        counts[cat]+=1
        title=title or cat+' '+str(counts[cat])
        unique[title]+=1
        if unique[title]>1:title+='（'+str(unique[title])+'）'
        used[key]=[title,cat,k+str(oid),offset,point]
        snap.append(offset)
    order=list(used)+sorted(main-used.keys())
    ids={v:i for i,v in enumerate(order)}
    edges=[]
    for (u,v),(length,way,bike,hw) in sorted(roads.items()):
        if u not in main or v not in main:continue
        mode='bike' if kind=='校园' and bike else ''
        edges.append([ids[u],ids[v],length,way,mode,hw])
    if kind=='景区':
        # Fixed teaching shuttle corridor on linked walkable ways, excluding steps.
        conn=defaultdict(list)
        for u,v,_,_,_,hw in edges:
            if hw!='steps':conn[u].append(v)
        def bfs(u):
            prev={u:None};q=[u]
            for v in q:
                for z in conn[v]:
                    if z not in prev:prev[z]=v;q.append(z)
            return prev
        paths=[]
        for u in range(min(len(used),14)):
            prev=bfs(u)
            for v in range(u+1,min(len(used),14)):
                if v not in prev:continue
                path=[v]
                while path[-1]!=u:path.append(prev[path[-1]])
                paths.append(path)
        route=max(paths,key=len)
        pairs={frozenset((u,v)) for u,v in zip(route,route[1:])}
        for e in edges:
            if frozenset(e[:2]) in pairs:e[4]='cart'
    result=dict(id=ident,name=name,kind=kind,way=wid,scale=round(unit,6),boundary=[project(x,y) for _,x,y in boundary],shapes=shapes,
        nodes=[[v,*coords[v],*used.get(v,[])] for v in order],edges=edges)
    print(name,len(order),len(edges),len(used),counts,'max snap',max(snap),'vehicles',sum(bool(e[4]) for e in edges))
    print([v[0] for v in list(used.values())[:15]])
    assert counts['建筑']>=20 and len(used)-counts['建筑']>=50 and len(counts)>10 and len(edges)>=400
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('pbf',type=Path)
    args=parser.parse_args()
    reader=Reader()
    reader.apply_file(str(args.pbf),locations=True,idx='flex_mem')
    root=Path(__file__).resolve().parents[1]/'maps'
    root.mkdir(exist_ok=True)
    for site in SITES:
        result=build(reader.features,site)
        result['source_sha256']=hashlib.sha256(args.pbf.read_bytes()).hexdigest()
        (root/f'{site[0]}.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf8')


if __name__=='__main__':main()
