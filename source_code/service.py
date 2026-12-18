import json
import math
import secrets
import sqlite3
import threading
from datetime import datetime, timezone, timedelta
from pathlib import Path
from algorithms import HashMap, TextIndex, Graph, top_k, merge_sort, tour, huffman_compress, huffman_decompress
from data import create_database, password_hash, FACILITIES, OSM_FACILITIES, TAGS
import real_maps


def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')


class TravelService:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        (self.directory / 'media').mkdir(exist_ok=True)
        create_database(self.directory / 'travel.db')
        self.db = sqlite3.connect(self.directory / 'travel.db', check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.destinations, self.diaries = {}, {}
        self.dest_index, self.diary_index = TextIndex(), TextIndex()
        self.title_index, self.kind_index, self.dest_diaries = HashMap(), HashMap(), HashMap()
        self.users = HashMap()
        self.graphs = {}
        for row in self.db.execute('SELECT * FROM users'):
            self.users.put(row['username'], dict(row))
        for row in self.db.execute('SELECT * FROM destinations'):
            d = dict(row); d['tags'] = json.loads(d['tags'])
            site = real_maps.metadata(self.db,d['id'])
            if site:
                d.update(osm=True, node_count=site['node_count'])
            self.destinations[d['id']] = d
            alias={221:'北邮 BUPT',222:'北大 PKU',223:'Summer Palace'}.get(d['id'],'') if site else ''
            self.dest_index.add(d['id'], ' '.join([d['name'], d['kind'], d['city'],alias] + d['tags']))
            ids = self.kind_index.get(d['kind'], set()); ids.add(d['id']); self.kind_index.put(d['kind'], ids)
        scores = {r['diary_id']: (r['total'], r['n']) for r in self.db.execute('SELECT diary_id,SUM(score) total,COUNT(*) n FROM ratings GROUP BY diary_id')}
        for row in self.db.execute('SELECT * FROM diaries'):
            d = dict(row)
            d['content'] = huffman_decompress(d.pop('body')).decode('utf-8')
            d['tags'], d['media'] = json.loads(d['tags']), json.loads(d['media'])
            d['rating_sum'], d['rating_count'] = scores.get(d['id'], (0, 0))
            self._index_diary(d)

    def _index_diary(self, d):
        self.diaries[d['id']] = d
        self.diary_index.add(d['id'], d['content'])
        ids = self.title_index.get(d['title'], set()); ids.add(d['id']); self.title_index.put(d['title'], ids)
        ids = self.dest_diaries.get(d['dest_id'], set()); ids.add(d['id']); self.dest_diaries.put(d['dest_id'], ids)

    def _unindex_diary(self, d):
        self.diary_index.remove(d['id'])
        self.title_index.get(d['title']).discard(d['id'])
        self.dest_diaries.get(d['dest_id']).discard(d['id'])
        self.diaries.pop(d['id'])

    def public_user(self, user):
        return {'id': user['id'], 'username': user['username'], 'interests': json.loads(user['interests'])}

    def login(self, username, password):
        user = self.users.get(username)
        if not user or not secrets.compare_digest(password_hash(password, user['salt']), user['password']):
            raise ValueError('账号或密码错误')
        return self.public_user(user)

    def register(self, username, password):
        if not (3 <= len(username) <= 24) or not all(c.isalnum() or c == '_' for c in username):
            raise ValueError('用户名须为3至24位字母、数字、汉字或下划线')
        if len(password) < 8 or len(password) > 128:
            raise ValueError('密码须为8至128位')
        if self.users.get(username):
            raise ValueError('用户名已存在')
        salt = secrets.token_hex(16)
        with self.db:
            cursor = self.db.execute('INSERT INTO users(username,salt,password,interests) VALUES(?,?,?,?)', (username, salt, password_hash(password, salt), json.dumps(TAGS[:2], ensure_ascii=False)))
        user = dict(self.db.execute('SELECT * FROM users WHERE id=?', (cursor.lastrowid,)).fetchone())
        self.users.put(username, user)
        return self.public_user(user)

    def profile(self, user, interests):
        if not isinstance(interests, list) or any(t not in TAGS for t in interests):
            raise ValueError('兴趣类别无效')
        text = json.dumps(list(dict.fromkeys(interests)), ensure_ascii=False)
        with self.db:
            self.db.execute('UPDATE users SET interests=? WHERE id=?', (text, user['id']))
        stored = self.users.get(user['username']); stored['interests'] = text
        return self.public_user(stored)

    def rank_key(self, d, sort, user, diary=False):
        rating = d['rating_sum'] / d['rating_count'] if diary and d['rating_count'] else (0 if diary else d['rating'])
        interest = len(set(d['tags']) & set(user['interests'])) / max(1, len(user['interests']))
        value = {'heat': d['heat'], 'rating': rating, 'interest': 0.55 * interest + 0.30 * rating / 5 + 0.15 * min(1, d['heat'] / 18000)}[sort]
        return value, rating, d['heat'], -d['id']

    def recommend(self, query, kind, sort, limit, user):
        if query.strip():
            ids = self.dest_index.find(query)
            if kind: ids.intersection_update(self.kind_index.get(kind, set()))
        else:
            ids = self.kind_index.get(kind, set()) if kind else self.destinations.keys()
        selected = top_k((self.destinations[i] for i in ids), limit, key=lambda d: self.rank_key(d, sort, user))
        return {'items': selected, 'total': len(ids), 'algorithm': '倒排索引候选集 + 容量 K 的手写最小堆，最后仅归并排序 K 项', 'k': limit}

    def graph(self, dest_id):
        if dest_id not in self.destinations:
            raise ValueError('目的地不存在')
        if dest_id not in self.graphs:
            nodes = [dict(r) for r in self.db.execute('SELECT * FROM nodes WHERE dest_id=?', (dest_id,))]
            edges = [dict(r) for r in self.db.execute('SELECT * FROM edges WHERE dest_id=?', (dest_id,))]
            for e in edges: e['modes'] = json.loads(e['modes'])
            graph = Graph(nodes, edges, self.destinations[dest_id]['kind'])
            graph.index, graph.categories = TextIndex(), HashMap()
            for n in nodes:
                graph.index.add(n['id'], n['name'] + ' ' + n['category'])
                ids = graph.categories.get(n['category'], set()); ids.add(n['id']); graph.categories.put(n['category'], ids)
            self.graphs[dest_id] = graph
        return self.graphs[dest_id]

    def map_data(self, dest_id):
        graph = self.graph(dest_id)
        base = real_maps.metadata(self.db,dest_id)
        categories = [c for c in FACILITIES+OSM_FACILITIES if graph.categories.get(c)]
        return {'destination': self.destinations[dest_id], 'nodes': list(graph.nodes.values()), 'edges': graph.edges, 'categories': categories, 'basemap':base, 'source': '© OpenStreetMap contributors · ODbL 1.0' if base else '课程模拟道路，不用于实地导航'}

    def node_search(self, dest_id, query):
        g = self.graph(dest_id)
        return [g.nodes[i] for i in g.index.find(query)] if query.strip() else list(g.nodes.values())

    def visit(self, dest_id):
        if dest_id not in self.destinations: raise ValueError('目的地不存在')
        with self.db: self.db.execute('UPDATE destinations SET heat=heat+1 WHERE id=?', (dest_id,))
        self.destinations[dest_id]['heat'] += 1
        return {'heat': self.destinations[dest_id]['heat']}

    def route(self, dest_id, start, targets, strategy, mode, hour, method='auto'):
        g = self.graph(dest_id)
        if strategy not in ('distance', 'time') or mode not in ('walk', 'bike', 'cart', 'mixed'):
            raise ValueError('路径策略无效')
        if (g.kind == '校园' and mode == 'cart') or (g.kind == '景区' and mode == 'bike'):
            raise ValueError('该目的地不支持此交通工具')
        if not 0 <= hour <= 23: raise ValueError('出发时段应为0至23')
        targets = list(dict.fromkeys(targets))
        targets = [i for i in targets if i != start]
        if not targets: raise ValueError('请选择至少一个不同于起点的目标')
        if method not in ('auto', 'loop', 'heuristic'): raise ValueError('未知路线算法')
        if len(targets) > 30: raise ValueError('一次最多规划30个目标')
        if start not in g.nodes or any(t not in g.nodes for t in targets): raise ValueError('路线节点不存在')
        roots = [start] + targets
        if len(targets) == 1 and method != 'loop':
            all_paths = [g.dijkstra(start, strategy, mode, hour)]
            order, algorithm = [0, 1], '手写二叉堆 Dijkstra'
        else:
            all_paths = [g.dijkstra(i, strategy, mode, hour) for i in roots]
            matrix = [[dist[j] for j in roots] for dist, _ in all_paths]
            order, _, algorithm = tour(matrix, exact=method != 'heuristic')
        segments = []
        for a, b in zip(order, order[1:]):
            segments.extend(g.path(roots[a], roots[b], all_paths[a][1]))
        length = sum(e['length'] for e in segments)
        seconds = sum(e['length'] / (g.SPEED[e['mode']] * e['congestion'] * (.72 if hour in (8, 9, 17, 18) and e['mode'] != 'walk' else 1)) for e in segments)
        return {'segments': segments, 'order': [roots[i] for i in order], 'distance': round(length, 2), 'seconds': round(seconds, 2), 'algorithm': algorithm, 'optimal': '近似' not in algorithm, 'strategy': strategy, 'mode': mode, 'hour': hour}

    def nearby(self, dest_id, start, radius, category, query):
        if not 0 <= radius <= 100000: raise ValueError('范围应为0至100000米')
        g = self.graph(dest_id)
        valid = FACILITIES + OSM_FACILITIES
        if category and category not in valid: raise ValueError('未知设施类别')
        ids = g.categories.get(category, set()) if category else set().union(*(g.categories.get(c, set()) for c in valid))
        if query.strip(): ids = set(ids) & g.index.find(query)
        dist, _ = g.dijkstra(start)
        result = [dict(g.nodes[i], distance=round(dist[i], 2)) for i in ids if dist[i] <= radius]
        return {'items': merge_sort(result, key=lambda n: (n['distance'], n['id'])), 'algorithm': '设施类别哈希/倒排索引 + Dijkstra 道路距离 + 手写归并排序'}

    def diary_public(self, d, full=False):
        result = {k: v for k, v in d.items() if k not in ('content', 'rating_sum')}
        result['rating'] = round(d['rating_sum'] / d['rating_count'], 2) if d['rating_count'] else 0
        result['destination'] = self.destinations[d['dest_id']]['name']
        result['author_name'] = self.db.execute('SELECT username FROM users WHERE id=?', (d['author'],)).fetchone()[0]
        result['preview'] = d['content'][:95]
        if full: result['content'] = d['content']
        return result

    def diary_list(self, query, title, dest_id, sort, limit, user, destination='', page=1):
        if page < 1: raise ValueError('页码应为正整数')
        filters = []
        if destination.strip():
            matches = self.dest_index.find(destination)
            filters.append(set().union(*(self.dest_diaries.get(i, set()) for i in matches)))
        if query.strip(): filters.append(self.diary_index.find(query))
        if title: filters.append(self.title_index.get(title, set()))
        if dest_id: filters.append(self.dest_diaries.get(dest_id, set()))
        if filters:
            filters = merge_sort(filters, key=len)
            ids = set(filters[0])
            for posting in filters[1:]: ids.intersection_update(posting)
        else:
            ids = self.diaries.keys()
        offset = (page - 1) * limit
        selected = [] if offset >= len(ids) else top_k(
            (self.diaries[i] for i in ids), offset + limit,
            key=lambda d: self.rank_key(d, sort, user, True))[offset:]
        return {'items': [self.diary_public(d) for d in selected], 'total': len(ids), 'algorithm': '精确标题哈希 / 内容倒排索引 + KMP 验证 + 堆 Top-K'}

    def diary_get(self, ident, user, count=True):
        if ident not in self.diaries: raise ValueError('日记不存在')
        d = self.diaries[ident]
        if count:
            with self.db: self.db.execute('UPDATE diaries SET heat=heat+1 WHERE id=?', (ident,))
            d['heat'] += 1
        result = self.diary_public(d, True)
        row = self.db.execute('SELECT score FROM ratings WHERE user_id=? AND diary_id=?', (user['id'], ident)).fetchone()
        result['my_rating'] = row[0] if row else None
        packed = huffman_compress(d['content'].encode())
        result['compression'] = {'raw': len(d['content'].encode()), 'packed': len(packed), 'ratio': round(len(packed) / max(1, len(d['content'].encode())), 3), 'algorithm': '手写 Huffman，包含自描述频率表；短文本可能膨胀'}
        return result

    def diary_save(self, user, payload):
        ident = int(payload.get('id') or 0)
        title, content = str(payload.get('title', '')).strip(), str(payload.get('content', '')).strip()
        dest_id = int(payload.get('dest_id', 0))
        if not (1 <= len(title) <= 100) or not (1 <= len(content) <= 100000): raise ValueError('标题1至100字，正文1至100000字')
        if dest_id not in self.destinations: raise ValueError('目的地不存在')
        tags = payload.get('tags', [])
        media = payload.get('media', [])
        if not isinstance(tags, list) or any(t not in TAGS for t in tags): raise ValueError('兴趣标签无效')
        if not isinstance(media, list) or len(media) > 10: raise ValueError('最多附加10个媒体')
        for mid in media:
            row = self.db.execute('SELECT owner FROM uploads WHERE id=?', (mid,)).fetchone()
            if not row or row[0] != user['id']: raise ValueError('只能引用自己上传的媒体')
        old = self.diaries.get(ident)
        if ident and (not old or old['author'] != user['id']): raise PermissionError('只能编辑自己的日记')
        raw = content.encode(); packed = huffman_compress(raw)
        with self.db:
            if ident:
                self.db.execute('UPDATE diaries SET dest_id=?,title=?,body=?,raw_size=?,tags=?,media=? WHERE id=?', (dest_id, title, packed, len(raw), json.dumps(tags), json.dumps(media), ident))
            else:
                cursor = self.db.execute('INSERT INTO diaries(author,dest_id,title,body,raw_size,heat,tags,media,created) VALUES(?,?,?,?,?,0,?,?,?)', (user['id'], dest_id, title, packed, len(raw), json.dumps(tags), json.dumps(media), now()))
                ident = cursor.lastrowid
        d = dict(old) if old else {'id': ident, 'author': user['id'], 'heat': 0, 'rating_sum': 0, 'rating_count': 0, 'created': now()}
        if old: self._unindex_diary(old)
        d.update(dest_id=dest_id, title=title, content=content, raw_size=len(raw), tags=tags, media=media)
        self._index_diary(d)
        return self.diary_get(ident, user, False)

    def diary_delete(self, ident, user):
        d = self.diaries.get(ident)
        if not d or d['author'] != user['id']: raise PermissionError('只能删除自己的日记')
        with self.db:
            self.db.execute('DELETE FROM diaries WHERE id=?', (ident,))
            self.db.execute('DELETE FROM ratings WHERE diary_id=?', (ident,))
        self._unindex_diary(d)
        return {'deleted': ident}

    def rate(self, ident, score, user):
        if ident not in self.diaries: raise ValueError('日记不存在')
        if not 1 <= score <= 5: raise ValueError('评分须为1至5的整数')
        with self.db:
            self.db.execute('INSERT INTO ratings VALUES(?,?,?) ON CONFLICT(user_id,diary_id) DO UPDATE SET score=excluded.score', (user['id'], ident, score))
        total, count = self.db.execute('SELECT SUM(score),COUNT(*) FROM ratings WHERE diary_id=?', (ident,)).fetchone()
        self.diaries[ident]['rating_sum'], self.diaries[ident]['rating_count'] = total, count
        return self.diary_get(ident, user, False)

    def traffic(self, dest_id, u, v, congestion):
        if not math.isfinite(congestion) or not 0 < congestion <= 1: raise ValueError('拥挤系数须在(0,1]内')
        graph = self.graph(dest_id)
        found = next((e for e in graph.adj.get(u, []) if e['v'] == v), None)
        if not found: raise ValueError('道路不存在')
        with self.db: self.db.execute('UPDATE edges SET congestion=? WHERE dest_id=? AND u=? AND v=?', (congestion, dest_id, u, v))
        found['congestion'] = congestion
        return {'updated': True}

    def stats(self):
        counts = {}
        for table in ('destinations', 'nodes', 'edges', 'users', 'diaries'):
            counts[table] = self.db.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0]
        counts['facility_types'] = self.db.execute("SELECT COUNT(DISTINCT category) FROM nodes WHERE category NOT IN ('建筑','路口')").fetchone()[0]
        counts['osm_count'] = sum(bool(d.get('osm')) for d in self.destinations.values())
        counts['source'] = '公共路网与课程模拟数据，非实时导航'
        return counts
