import io
import itertools
import json
import math
import random
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import http.cookiejar
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from algorithms import HashMap, MinHeap, TextIndex, merge_sort, top_k, kmp, Graph, tour, huffman_compress, huffman_decompress
from service import TravelService
from app import make_server


class AlgorithmTests(unittest.TestCase):
    def test_branch_bound_directed_matches_dp_and_budget(self):
        from branch_bound import exact_cycle
        rng=random.Random(31)
        for n in (4,6,8,10):
            for _ in range(4):
                matrix=[[rng.randrange(1,90) if i!=j else 0 for i in range(n)] for j in range(n)]
                order,cost,_=exact_cycle(matrix)
                self.assertEqual(cost,tour(matrix)[1])
                self.assertEqual(sorted(order[1:-1]),list(range(1,n)))
        with self.assertRaisesRegex(ValueError,'尚未证明'):exact_cycle(matrix,0)

    def test_short_postings_and_noncontiguous_false_positive(self):
        index=TextIndex()
        index.add(1,'北京 北方 风景')
        index.add(2,'北京京北 风景')
        self.assertEqual(index.find('京 风景'),{1,2})
        self.assertEqual(index.find('北京北'),set())
        self.assertEqual(index.find('京京北'),{2})

    def test_hash_collision_resize(self):
        h = HashMap(4)
        for i in range(2000): h.put('标题' + str(i), i)
        for i in range(2000): self.assertEqual(h.get('标题' + str(i)), i)
        h.put('标题1', 999); self.assertEqual(h.get('标题1'), 999)
        self.assertIsNone(h.get('missing'))

    def test_heap_sort_topk_randomized(self):
        rng = random.Random(7)
        for n in [0, 1, 10, 100, 1000]:
            a = [rng.randrange(100) for _ in range(n)]
            h = MinHeap()
            for i in a: h.push(i)
            self.assertEqual([h.pop() for _ in a], sorted(a))
            self.assertEqual(merge_sort(a), sorted(a))
            for k in [0, 1, 10, n + 3]: self.assertEqual(top_k(a, k), sorted(a, reverse=True)[:k])
        a = [{'id': i, 'key': i % 2} for i in range(20)]
        self.assertEqual(top_k(a, 10, key=lambda d:d['key']), sorted(a, key=lambda d:d['key'], reverse=True)[:10])

    def test_text_index_dynamic_and_exact(self):
        idx = TextIndex(); idx.add(1, '北京摄影 咖啡'); idx.add(2, '北京 人文'); idx.add(3, '北海摄影')
        self.assertEqual(idx.find('北京 摄影'), {1})
        self.assertEqual(idx.find('北'), {1,2,3})
        idx.add(1, '上海 自然'); self.assertEqual(idx.find('北京'), {2})
        idx.remove(2); self.assertEqual(idx.find('北京'), set())
        self.assertEqual(idx.find(''), set())
        for text, pattern in [('abababac','ababac'),('旅行日记','日记'),('你好','再见'),('','')]: self.assertEqual(kmp(text, pattern), text.find(pattern))

    def test_huffman_roundtrips_and_corruption(self):
        rng = random.Random(9)
        for raw in [b'',b'x',b'a'*1000,bytes(range(256))*5,('旅行记录🙂\n'*500).encode(),rng.randbytes(10000)]:
            self.assertEqual(huffman_decompress(huffman_compress(raw)), raw)
        with self.assertRaises(ValueError): huffman_decompress(b'bad')
        with self.assertRaises(ValueError): huffman_decompress(huffman_compress(b'abcd'*20)[:-10])

    @staticmethod
    def sample_graph():
        nodes=[{'id':i} for i in range(4)]
        edges=[{'u':u,'v':v,'length':d,'congestion':c,'modes':m} for u,v,d,c,m in [(0,1,10,.1,['walk','bike']),(1,3,10,.1,['walk','bike']),(0,2,20,1,['walk']),(2,3,20,1,['walk']),(3,0,5,1,['walk','bike'])]]
        return Graph(nodes,edges,'校园')

    def test_dijkstra_weights_and_unreachable(self):
        g=self.sample_graph()
        dist,prev=g.dijkstra(0); self.assertEqual(dist[3],20)
        self.assertEqual([e['v'] for e in g.path(0,3,prev)],[1,3])
        dist,prev=g.dijkstra(0,'time'); self.assertEqual([e['v'] for e in g.path(0,3,prev)],[2,3])
        dist,prev=g.dijkstra(0,'time','bike'); self.assertTrue(math.isinf(dist[2]))
        with self.assertRaises(ValueError):g.path(0,2,prev)
        self.assertEqual(g.path(0,0,prev),[])
        dist,prev=g.dijkstra(0,'distance','bike')
        self.assertEqual([e['v'] for e in g.path(0,3,prev)],[1,3])
        self.assertTrue(math.isinf(dist[2]))
        for strategy, mode in [('distance','walk'),('time','walk'),('time','mixed'),('time','bike')]:
            self.assertEqual(g.dijkstra(0,strategy,mode)[0],g.bellman_ford(0,strategy,mode))

    def test_tsp_against_exhaustive_asymmetric(self):
        rng=random.Random(4)
        for n in range(2,8):
            matrix=[[rng.randrange(1,40) if i!=j else 0 for j in range(n)] for i in range(n)]
            exact=min(sum(matrix[a][b] for a,b in zip(p,p[1:])) for mid in itertools.permutations(range(1,n)) for p in [[0]+list(mid)+[0]])
            order,cost,_=tour(matrix)
            self.assertEqual(cost,exact);self.assertEqual(set(order),set(range(n)))
            order,approx,_=tour(matrix,False)
            self.assertGreaterEqual(approx,exact)
            self.assertEqual(approx,sum(matrix[a][b] for a,b in zip(order,order[1:])))


class IntegrationTests(unittest.TestCase):
    def test_more_than_twelve_exact_and_explicit_approximation(self):
        targets=list(range(1,14))
        for method,optimal in [('auto',True),('heuristic',False)]:
            r=self.service.route(1,0,targets,'time','mixed',8,method)
            self.assertEqual(r['optimal'],optimal)
            self.assertEqual(r['order'][0],r['order'][-1])
            self.assertEqual(sorted(r['order'][1:-1]),targets)
            self.assertTrue(all(e['mode'] in e['modes'] for e in r['segments']))

    def test_destination_text_and_paging(self):
        s=self.service
        first=s.diary_list('','',0,'heat',10,self.user,'北京',1)
        second=s.diary_list('','',0,'heat',10,self.user,'北京',2)
        self.assertEqual(first['total'],22)
        a=first['items']+second['items']
        self.assertEqual(len({d['id'] for d in a}),20)
        self.assertTrue(all('北京' in d['destination'] for d in a))
        self.assertEqual([d['heat'] for d in a],sorted([d['heat'] for d in a],reverse=True))
        self.assertEqual(s.diary_list('','',0,'rating',10,self.user,'北京·湖畔公园')['total'],2)

    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.service=TravelService(cls.temp.name)
        cls.user=cls.service.login('demo01','Travel123!');cls.other=cls.service.login('demo02','Travel123!')

    @classmethod
    def tearDownClass(cls): cls.service.db.close();cls.temp.cleanup()

    def test_fixture_scale_all_destinations(self):
        s=self.service;self.assertGreaterEqual(s.stats()['destinations'],200);self.assertGreaterEqual(s.stats()['users'],10)
        for ident in s.destinations:
            g=s.graph(ident)
            self.assertGreaterEqual(len(g.edges),200)
            physical={tuple(sorted((e['u'],e['v']))) for e in g.edges}
            self.assertGreaterEqual(len(physical),200)
            self.assertGreaterEqual(len(g.categories.get('建筑')),20)
            cats=[c for c,_ in g.categories.items() if c not in ('路口','建筑')]
            self.assertGreaterEqual(len(cats),10)
            self.assertGreaterEqual(sum(len(g.categories.get(c)) for c in cats),50)
            self.assertTrue(all(0<e['congestion']<=1 for e in g.edges))
            self.assertTrue(all(math.isfinite(v) for v in g.dijkstra(0)[0].values()))

    def test_recommend_topk(self):
        s=self.service
        r=s.recommend('北京 摄影','','heat',10,self.user)
        self.assertTrue(all(d['city']=='北京' and '摄影' in d['tags'] for d in r['items']))
        self.assertIn('颐和园', {d['name'] for d in s.recommend('北京 摄影','景区','heat',100,self.user)['items']})
        for sort in ['heat','rating','interest']:
            expected=sorted(s.destinations.values(),key=lambda d:s.rank_key(d,sort,self.user),reverse=True)[:10]
            self.assertEqual([d['id'] for d in s.recommend('','',sort,10,self.user)['items']],[d['id'] for d in expected])

    def test_exact_title_does_not_scan_all_diary_ids(self):
        class NoScan(dict):
            def keys(self):raise AssertionError('精确查询不应枚举全部日记ID')
            def __iter__(self):raise AssertionError('精确查询不应扫描日记')
        s=self.service;original=s.diaries;s.diaries=NoScan(original)
        try:
            title=original[1]['title']
            result=s.diary_list('',title,0,'heat',10,self.user)
            self.assertEqual(result['items'][0]['id'],1)
            self.assertTrue(s.diary_list('','',1,'heat',10,self.user)['items'])
        finally:s.diaries=original

    def test_diary_crud_index_compression_permissions_persistence(self):
        s=self.service
        d=s.diary_save(self.user,{'title':'唯一测试标题','content':'紫色晚霞 独特回忆','dest_id':1,'tags':['摄影']})
        ident=d['id'];self.assertEqual(s.title_index.get('唯一测试标题'),{ident})
        self.assertEqual(s.diary_index.find('紫色晚霞'),{ident})
        s.rate(ident,5,self.other);s.rate(ident,3,self.other)
        self.assertEqual(s.diaries[ident]['rating_count'],1);self.assertEqual(s.diaries[ident]['rating_sum'],3)
        with self.assertRaises(PermissionError):s.diary_delete(ident,self.other)
        with self.assertRaises(PermissionError):s.diary_save(self.other,dict(id=ident,title='x',content='x',dest_id=1))
        d=s.diary_save(self.user,dict(id=ident,title='更新标题',content='新内容 树影',dest_id=2))
        self.assertFalse(s.title_index.get('唯一测试标题'));self.assertEqual(s.diary_index.find('树影'),{ident})
        another=TravelService(self.temp.name)
        self.assertEqual(another.diaries[ident]['content'],'新内容 树影');another.db.close()
        s.diary_delete(ident,self.user);self.assertEqual(s.diary_index.find('树影'),set())

    def test_routes_nearby_congestion(self):
        s=self.service
        r=s.route(1,0,[1,2,3],'distance','walk',12)
        self.assertEqual(r['order'][0],r['order'][-1]);self.assertTrue(r['optimal'])
        r=s.route(1,0,[19],'time','mixed',12)
        self.assertEqual(r['order'],[0,19]);self.assertGreater(r['distance'],0)
        near=s.nearby(1,0,2000,'卫生间','')
        self.assertEqual(len(near['items']),5)
        self.assertEqual([n['distance'] for n in near['items']],sorted(n['distance'] for n in near['items']))
        g=s.graph(1);e=g.edges[0];s.traffic(1,e['u'],e['v'],.42);self.assertEqual(e['congestion'],.42)
        with self.assertRaises(ValueError):s.traffic(1,0,1,0)
        with self.assertRaises(ValueError):s.route(1,0,[3],'time','bike',12)

    def test_multiuser_http_and_auth(self):
        server=make_server(self.service,0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{server.server_port}'
        def opener():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        a,b=opener(),opener()
        def call(client,path,data=None):
            req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json','X-Travel-Request':'1'})
            return json.load(client.open(req))
        try:
            with self.assertRaises(urllib.error.HTTPError) as cm:call(a,'/api/me')
            self.assertEqual(cm.exception.code,401)
            call(a,'/api/login',dict(username='demo01',password='Travel123!'))
            call(b,'/api/login',dict(username='demo02',password='Travel123!'))
            self.assertEqual(call(a,'/api/me')['username'],'demo01');self.assertEqual(call(b,'/api/me')['username'],'demo02')
            self.assertEqual(len(call(a,'/api/destinations?limit=10')['items']),10)
            call(a,'/api/logout',{})
            self.assertEqual(call(b,'/api/me')['username'],'demo02')
            with self.assertRaises(urllib.error.HTTPError):call(a,'/api/me')
        finally:server.shutdown();server.server_close()

    def test_animation_offline_real_gif(self):
        from animation import render
        from PIL import Image
        data,scenes=render('校园旅行',[])
        image=Image.open(io.BytesIO(data))
        self.assertEqual(image.format,'GIF');self.assertGreater(image.n_frames,4);self.assertEqual(len(scenes),4)

    def test_photo_animation_and_model_protocol_with_local_mock(self):
        import os
        import animation
        from unittest.mock import patch
        from http.server import BaseHTTPRequestHandler,HTTPServer
        from PIL import Image
        out=io.BytesIO();Image.new('RGB',(200,150),'orange').save(out,format='PNG')
        photo=out.getvalue();captured=[]
        class Mock(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                captured.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                scenes=[{'title':f'分镜{i}','caption':'晨光与校园'} for i in range(4)]
                raw=json.dumps({'choices':[{'message':{'content':json.dumps({'scenes':scenes},ensure_ascii=False)}}]}).encode()
                self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        server=HTTPServer(('127.0.0.1',0),Mock);threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with patch.dict(os.environ,{'DEEPSEEK_API_KEY':'','TRAVEL_AI_KEY':'mock-not-real','TRAVEL_AI_MODEL':'local-test','TRAVEL_AI_BASE_URL':f'http://127.0.0.1:{server.server_port}'}):
                raw,scenes=animation.render('一段旅程',[(photo,'image/png')],'model')
                self.assertEqual(len(scenes),4);self.assertTrue(raw.startswith(b'GIF'))
                self.assertTrue(captured[0]['messages'][0]['content'][1]['image_url']['url'].startswith('data:image/jpeg;base64,'))
        finally:server.shutdown();server.server_close()

    def test_dataset_roundtrip_validation(self):
        from tools.dataset import validate
        s=self.service;data=s.map_data(1)
        entry={'destination':data['destination'],'nodes':data['nodes'],'edges':data['edges']}
        validate(entry)
        bad=dict(entry,edges=[dict(e) for e in entry['edges']]);bad['edges'][0]['congestion']=0
        with self.assertRaises(ValueError):validate(bad)


if __name__=='__main__':unittest.main(verbosity=2)
