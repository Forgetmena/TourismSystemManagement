"""Hand-written course algorithms. No heapq, sorted, SQL search or zlib in core paths."""
import math
import struct


class HashMap:
    """Open addressing with linear probing; resize below 0.7 load."""
    def __init__(self, capacity=16):
        self.keys = [None] * capacity
        self.values = [None] * capacity
        self.size = 0

    @staticmethod
    def hash(key):
        h = 2166136261
        for b in str(key).encode('utf-8'):
            h = ((h ^ b) * 16777619) & 0xffffffff
        return h

    def _slot(self, key):
        i = self.hash(key) % len(self.keys)
        while self.keys[i] is not None and self.keys[i] != key:
            i = (i + 1) % len(self.keys)
        return i

    def get(self, key, default=None):
        i = self._slot(key)
        return default if self.keys[i] is None else self.values[i]

    def put(self, key, value):
        if (self.size + 1) * 10 >= len(self.keys) * 7:
            old = list(self.items())
            self.keys = [None] * (2 * len(self.keys))
            self.values = [None] * len(self.keys)
            self.size = 0
            for k, v in old:
                self.put(k, v)
        i = self._slot(key)
        if self.keys[i] is None:
            self.size += 1
        self.keys[i], self.values[i] = key, value

    def items(self):
        for i, key in enumerate(self.keys):
            if key is not None:
                yield key, self.values[i]


class MinHeap:
    def __init__(self):
        self.data = []

    def __len__(self):
        return len(self.data)

    def push(self, value):
        a = self.data
        a.append(value)
        i = len(a) - 1
        while i:
            p = (i - 1) // 2
            if a[p] <= value:
                break
            a[i] = a[p]
            i = p
        a[i] = value

    def pop(self):
        a = self.data
        root, last = a[0], a.pop()
        if a:
            i = 0
            while 2 * i + 1 < len(a):
                c = 2 * i + 1
                if c + 1 < len(a) and a[c + 1] < a[c]:
                    c += 1
                if last <= a[c]:
                    break
                a[i] = a[c]
                i = c
            a[i] = last
        return root


def merge_sort(items, key=lambda x: x, reverse=False):
    """Stable bottom-up merge sort, O(n log n) time and O(n) space."""
    a = list(items)
    width = 1
    while width < len(a):
        out = []
        for start in range(0, len(a), 2 * width):
            left, right = a[start:start + width], a[start + width:start + 2 * width]
            i = j = 0
            while i < len(left) and j < len(right):
                take_left = key(left[i]) >= key(right[j]) if reverse else key(left[i]) <= key(right[j])
                if take_left:
                    out.append(left[i]); i += 1
                else:
                    out.append(right[j]); j += 1
            out.extend(left[i:]); out.extend(right[j:])
        a = out
        width *= 2
    return a


def top_k(items, k, key=lambda x: x):
    """Only retain k best elements; final sort applies to k, never to all n."""
    if k <= 0:
        return []
    heap = MinHeap()
    for sequence, item in enumerate(items):
        entry = (key(item), -sequence, sequence, item)
        if len(heap) < k:
            heap.push(entry)
        elif entry[:2] > heap.data[0][:2]:
            heap.pop(); heap.push(entry)
    return [e[3] for e in merge_sort(heap.data, key=lambda e: e[:2], reverse=True)]


def kmp(text, pattern):
    if not pattern:
        return 0
    pi = [0] * len(pattern)
    j = 0
    for i in range(1, len(pattern)):
        while j and pattern[i] != pattern[j]:
            j = pi[j - 1]
        if pattern[i] == pattern[j]:
            j += 1
        pi[i] = j
    j = 0
    for i, ch in enumerate(text):
        while j and ch != pattern[j]:
            j = pi[j - 1]
        if ch == pattern[j]:
            j += 1
        if j == len(pattern):
            return i - j + 1
    return -1


class TextIndex:
    """Character + bigram inverted index, with KMP candidate verification.

    Intersection is proportional to postings, not a full-record scan. Common
    single-character searches can still have O(n) output; we don't hide that.
    """
    def __init__(self):
        self.postings = HashMap()
        self.texts = HashMap()

    @staticmethod
    def grams(text):
        return set(text) | {text[i:i + 2] for i in range(len(text) - 1)}

    def add(self, ident, text):
        self.remove(ident)
        text = text.casefold()
        self.texts.put(ident, text)
        for gram in self.grams(text):
            posting = self.postings.get(gram)
            if posting is None:
                posting = set(); self.postings.put(gram, posting)
            posting.add(ident)

    def remove(self, ident):
        old = self.texts.get(ident)
        if old is not None:
            for gram in self.grams(old):
                self.postings.get(gram).discard(ident)
            self.texts.put(ident, None)

    def find(self, query):
        terms = query.casefold().split()
        if not terms:
            return set()
        lists = []
        for term in terms:
            grams = [term] if len(term) == 1 else [term[i:i + 2] for i in range(len(term) - 1)]
            for gram in grams:
                posting = self.postings.get(gram)
                if not posting:
                    return set()
                lists.append(posting)
        lists = merge_sort(lists, key=len)
        result = set(lists[0])
        for posting in lists[1:]:
            result.intersection_update(posting)
        # A one- or two-character posting already proves an exact occurrence.
        terms = [term for term in terms if len(term) > 2]
        if not terms:
            return result
        return {i for i in result if all(kmp(self.texts.get(i), term) >= 0 for term in terms)}


class Graph:
    """Directed adjacency list. Each edge stores independent transport permissions."""
    SPEED = {'walk': 1.4, 'bike': 4.5, 'cart': 5.5}

    def __init__(self, nodes, edges, kind='景区'):
        self.nodes = {n['id']: n for n in nodes}
        self.adj = {i: [] for i in self.nodes}
        self.edges = edges
        self.kind = kind
        for e in edges:
            self.adj[e['u']].append(e)

    def option(self, edge, strategy, mode, hour=12):
        allowed = edge['modes']
        modes = ['walk', 'bike' if self.kind == '校园' else 'cart'] if mode == 'mixed' else [mode]
        if strategy == 'distance':
            for m in modes:
                if m in allowed:
                    return edge['length'], m
            return math.inf, None
        best = (math.inf, None)
        # Static snapshot at departure hour, not a time-dependent FIFO model.
        rush = 0.72 if hour in (8, 9, 17, 18) else 1.0
        for m in modes:
            if m not in allowed:
                continue
            congestion = edge['congestion'] * (rush if m != 'walk' else 1.0)
            cost = edge['length'] / (self.SPEED[m] * congestion)
            if cost < best[0]:
                best = (cost, m)
        return best

    def dijkstra(self, start, strategy='distance', mode='walk', hour=12):
        if start not in self.nodes:
            raise ValueError('起点不存在')
        dist = {i: math.inf for i in self.nodes}
        dist[start] = 0
        prev = {}
        heap = MinHeap(); heap.push((0, start))
        while heap:
            d, u = heap.pop()
            if d != dist[u]:
                continue
            for edge in self.adj[u]:
                weight, transport = self.option(edge, strategy, mode, hour)
                v = edge['v']
                if d + weight < dist[v]:
                    dist[v] = d + weight
                    prev[v] = (u, edge, transport)
                    heap.push((dist[v], v))
        return dist, prev

    def bellman_ford(self, start, strategy='distance', mode='walk', hour=12):
        dist = {i: math.inf for i in self.nodes}; dist[start] = 0
        for _ in range(len(self.nodes) - 1):
            changed = False
            for e in self.edges:
                w, _ = self.option(e, strategy, mode, hour)
                if dist[e['u']] + w < dist[e['v']]:
                    dist[e['v']] = dist[e['u']] + w; changed = True
            if not changed:
                break
        return dist

    def path(self, start, end, prev):
        if end not in self.nodes:
            raise ValueError('终点不存在')
        if end == start:
            return []
        if end not in prev:
            raise ValueError('所选交通方式无法到达目标，请尝试混合交通')
        path = []
        while end != start:
            u, edge, mode = prev[end]
            path.append(dict(edge, mode=mode))
            end = u
        path.reverse()
        return path


def tour(matrix, exact=True):
    """Directed metric TSP, depot index 0. Held-Karp or nearest+directed 2-opt."""
    n = len(matrix)
    if n <= 1:
        return [0, 0], 0, 'Held–Karp 精确解'
    if exact and n > 13:
        from branch_bound import exact_cycle
        return exact_cycle(matrix)
    if exact:
        dp, parent = {}, {}
        for j in range(1, n):
            dp[(1 << (j - 1), j)] = matrix[0][j]
        for mask in range(1, 1 << (n - 1)):
            for j in range(1, n):
                if not mask & (1 << (j - 1)):
                    continue
                before = mask ^ (1 << (j - 1))
                if not before:
                    continue
                best = (math.inf, -1)
                for k in range(1, n):
                    if before & (1 << (k - 1)):
                        best = min(best, (dp.get((before, k), math.inf) + matrix[k][j], k))
                dp[(mask, j)] = best[0]; parent[(mask, j)] = best[1]
        mask = (1 << (n - 1)) - 1
        cost, j = min((dp[(mask, j)] + matrix[j][0], j) for j in range(1, n))
        if not math.isfinite(cost):
            raise ValueError('无法形成经过全部目标的闭环')
        path = []
        while mask:
            path.append(j)
            old = mask
            mask ^= 1 << (j - 1)
            j = parent.get((old, j), 0)
        return [0] + path[::-1] + [0], cost, 'Held–Karp 精确解'
    remaining, order = set(range(1, n)), [0]
    while remaining:
        j = min(remaining, key=lambda j: (matrix[order[-1]][j], j))
        order.append(j); remaining.remove(j)
    order.append(0)
    def cost(path):
        return sum(matrix[a][b] for a, b in zip(path, path[1:]))
    best = cost(order)
    for _ in range(20):
        improved = False
        for i in range(1, n - 1):
            for j in range(i + 1, n):
                candidate = order[:i] + order[i:j + 1][::-1] + order[j + 1:]
                c = cost(candidate)  # Full recomputation is necessary for directed graphs.
                if c + 1e-9 < best:
                    order, best, improved = candidate, c, True
        if not improved:
            break
    if not math.isfinite(best):
        raise ValueError('无法形成闭环')
    return order, best, '最近邻 + 有向 2-opt 近似解（不保证最优）'


def huffman_compress(raw):
    """Self-describing HUF1 stream: length, sparse frequency table, packed bits."""
    freq = [0] * 256
    for byte in raw:
        freq[byte] += 1
    heap = MinHeap(); seq = 0
    for byte, count in enumerate(freq):
        if count:
            heap.push((count, seq, byte)); seq += 1
    header = b'HUF1' + struct.pack('>IH', len(raw), len(heap))
    header += b''.join(struct.pack('>BI', b, c) for b, c in enumerate(freq) if c)
    if not heap:
        return header
    while len(heap) > 1:
        a, b = heap.pop(), heap.pop()
        heap.push((a[0] + b[0], seq, (a[2], b[2]))); seq += 1
    codes = {}
    def visit(node, bits, length):
        if isinstance(node, int):
            codes[node] = (bits, max(1, length))
        else:
            visit(node[0], bits << 1, length + 1)
            visit(node[1], bits << 1 | 1, length + 1)
    visit(heap.pop()[2], 0, 0)
    out, buffer, length = bytearray(), 0, 0
    for byte in raw:
        bits, count = codes[byte]
        buffer = (buffer << count) | bits; length += count
        while length >= 8:
            length -= 8
            out.append((buffer >> length) & 255)
        buffer &= (1 << length) - 1
    if length:
        out.append(buffer << (8 - length))
    return header + out


def huffman_decompress(blob):
    if len(blob) < 10 or blob[:4] != b'HUF1':
        raise ValueError('无效 Huffman 文件')
    size, count = struct.unpack('>IH', blob[4:10])
    if size > 10_000_000 or count > 256 or len(blob) < 10 + 5 * count:
        raise ValueError('Huffman 头部越界')
    freq = {}
    for i in range(count):
        byte, num = struct.unpack('>BI', blob[10 + 5 * i:15 + 5 * i])
        if not num or byte in freq:
            raise ValueError('频率表损坏')
        freq[byte] = num
    if sum(freq.values()) != size:
        raise ValueError('原始长度不一致')
    heap, seq = MinHeap(), 0
    for byte in range(256):
        if byte in freq:
            heap.push((freq[byte], seq, byte)); seq += 1
    if not size:
        return b''
    while len(heap) > 1:
        a, b = heap.pop(), heap.pop()
        heap.push((a[0] + b[0], seq, (a[2], b[2]))); seq += 1
    root = heap.pop()[2]
    payload = blob[10 + 5 * count:]
    if isinstance(root, int):
        if len(payload) * 8 < size:
            raise ValueError('压缩数据截断')
        return bytes([root]) * size
    out, node = bytearray(), root
    for byte in payload:
        for shift in range(7, -1, -1):
            node = node[(byte >> shift) & 1]
            if isinstance(node, int):
                out.append(node); node = root
                if len(out) == size:
                    return bytes(out)
    raise ValueError('压缩数据截断')
