import base64
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import animation
from service import TravelService
from real_maps import SITES, read_site


class RealMaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.service = TravelService(cls.temp.name)

    @classmethod
    def tearDownClass(cls):
        cls.service.db.close()
        cls.temp.cleanup()

    def test_roads_have_provenance_and_lengths(self):
        for ident in SITES:
            site = read_site(ident)
            if ident in (222,223):
                self.assertTrue(any(kind=='lake' for kind,_ in site['shapes']))
            g = self.service.graph(ident)
            self.assertGreaterEqual(len(g.edges), 400)
            self.assertEqual(len(site['edges']), len(g.edges))
            self.assertGreaterEqual(len(self.service.map_data(ident)['categories']), 10)
            self.assertGreaterEqual(sum(n['category'] not in ('路口','建筑') for n in g.nodes.values()), 50)
            for u,v,length,way,mode,hw in site['edges']:
                self.assertGreater(way,0)
                expected = math.dist(site['nodes'][u][1:3],site['nodes'][v][1:3])*site['scale']
                self.assertAlmostEqual(expected,length,delta=.015)
                if hw=='steps':self.assertEqual(mode,'')
            for node in site['nodes']:
                if len(node)>3:
                    self.assertLessEqual(node[6],45)
                    self.assertAlmostEqual(node[6],math.dist(node[1:3],node[7])*site['scale'],delta=.06)

    def test_closed_walks_and_vehicle_permissions(self):
        s=self.service
        for ident in SITES:
            for mode in ['walk','mixed']:
                r=s.route(ident,0,[1,2,3],'time',mode,12)
                segments=r['segments']
                self.assertEqual((segments[0]['u'],segments[-1]['v']),(0,0))
                self.assertTrue(all(a['v']==b['u'] for a,b in zip(segments,segments[1:])))
                self.assertTrue(all(e['mode'] in e['modes'] for e in segments))
                self.assertEqual(set(r['order']),{0,1,2,3})
        a=s.route(221,0,[1,2,3],'distance','walk',12)
        b=s.route(221,0,[1,2,3],'time','walk',12)
        self.assertLess(a['distance'],b['distance'])
        self.assertGreater(a['seconds'],b['seconds'])

    def test_amenities_and_routing_survive_restart(self):
        s=self.service
        self.assertTrue(s.nearby(221,0,500,'长椅','')['items'])
        self.assertEqual(s.recommend('北邮','校园','heat',10,{'interests':[]})['items'][0]['id'],221)
        e=s.graph(221).edges[0]
        s.traffic(221,e['u'],e['v'],.48)
        fresh=TravelService(self.temp.name)
        try:
            self.assertEqual(fresh.stats()['osm_count'],3)
            self.assertEqual(next(x for x in fresh.graph(221).adj[e['u']] if x['v']==e['v'])['congestion'],.48)
        finally:fresh.db.close()


class CloudPrivacy(unittest.TestCase):
    def test_deepseek_ignores_custom_url_and_removes_exif(self):
        import os
        token='session-test-placeholder'
        exif=Image.Exif()
        exif[315]='private camera owner'
        buf=io.BytesIO()
        Image.new('RGB',(64,64)).save(buf,format='JPEG',exif=exif)
        reply={'scenes':[dict(title='照片',caption='庭院',motion='pan-left')]*4}
        mock_response={'choices':[{'message':{'content':json.dumps(reply)}}]}
        with patch.dict(os.environ,{'TRAVEL_AI_BASE_URL':'https://invalid.example'}),patch.object(animation,'_session_key',token),patch('urllib.request.build_opener') as client:
            client.return_value.open.return_value.__enter__.return_value=io.BytesIO(json.dumps(mock_response).encode())
            self.assertNotIn(token,json.dumps(animation.config()))
            self.assertEqual(animation.model_scenes('校园',[(buf.getvalue(),'image/jpeg')])[0]['motion'],'pan-left')
            req=client.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url,'https://api.deepseek.com/chat/completions')
            self.assertNotIn(token,req.data.decode())
            payload=json.loads(req.data)
            encoded=payload['messages'][0]['content'][1]['image_url']['url'].split(',')[1]
            self.assertFalse(Image.open(io.BytesIO(base64.b64decode(encoded))).getexif())
            self.assertIsNone(animation.NoRedirect().redirect_request(None))
