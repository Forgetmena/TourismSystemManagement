"""Exact directed TSP search with a bounded proof budget."""
import math
from algorithms import merge_sort, tour


def exact_cycle(matrix, budget=120000):
    """Find a shortest closed tour or explicitly report an exhausted proof budget.

    The minimum spanning tree on remaining vertices, using min(d_ij,d_ji),
    plus cheapest entry and exit, lower-bounds any directed completion.
    """
    n = len(matrix)
    path, upper, _ = tour(matrix, False)
    visited = {}
    trees = {}
    calls = 0
    def mst(mask, vertices):
        if mask in trees:
            return trees[mask]
        root = vertices[0]
        nearest = {v:min(matrix[root][v],matrix[v][root]) for v in vertices[1:]}
        weight = 0
        while nearest:
            u = min(nearest, key=nearest.get)
            weight += nearest.pop(u)
            for v in nearest:
                nearest[v] = min(nearest[v], matrix[u][v], matrix[v][u])
        trees[mask] = weight
        return weight

    def search(u, mask, cost, order):
        nonlocal path, upper, calls
        calls += 1
        if calls > budget:
            raise ValueError('本次搜索已达节点上限，尚未证明最优。可减少目标或选择近似游览。')
        if cost >= upper or cost >= visited.get((u,mask), math.inf):
            return
        visited[u,mask] = cost
        if not mask:
            total = cost + matrix[u][0]
            if total < upper:
                upper, path = total, order + [0]
            return
        vertices = [v for v in range(1,n) if mask & (1 << v)]
        lower = cost + mst(mask, vertices) + min(matrix[u][v] for v in vertices) + min(matrix[v][0] for v in vertices)
        if lower >= upper:
            return
        for v in merge_sort(vertices, key=lambda v:matrix[u][v]):
            search(v, mask ^ (1 << v), cost + matrix[u][v], order+[v])
    search(0, (1 << n)-2, 0, [0])
    return path, upper, '分支限界精确解'
