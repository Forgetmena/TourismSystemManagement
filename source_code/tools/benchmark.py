"""Reproducible baselines; standard library algorithms used ONLY for comparison."""
import argparse
import itertools
import json
import platform
import random
import statistics
import sys
import time
import zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from algorithms import top_k, merge_sort, tour, huffman_compress, TextIndex
from service import TravelService


def measure(fn, repeats=7):
    values=[];result=None
    for _ in range(repeats):
        before=time.perf_counter_ns();result=fn();values.append((time.perf_counter_ns()-before)/1e6)
    return result,round(statistics.median(values),4)


def run(directory, output):
    rng=random.Random(20261210)
    results={'environment':{'python':sys.version,'platform':platform.platform(),'processor':platform.processor(),'seed':20261210,'timing':'median perf_counter_ns; milliseconds; no universal speed claims'},'topk':[],'shortest_path':[],'tour':[],'search':[],'compression':[]}
    for n in (1000,10000,100000):
        values=[(rng.randrange(1_000_000),i) for i in range(n)]
        a,ta=measure(lambda:top_k(values,10));b,tb=measure(lambda:merge_sort(values,reverse=True)[:10])
        results['topk'].append({'n':n,'k':10,'heap_ms':ta,'full_merge_ms':tb,'equal':a==b})
    s=TravelService(directory)
    for dest in (1,8):
        g=s.graph(dest)
        for strategy,mode in [('distance','walk'),('time','walk'),('time','mixed')]:
            a,ta=measure(lambda:g.dijkstra(0,strategy,mode)[0]);b,tb=measure(lambda:g.bellman_ford(0,strategy,mode))
            results['shortest_path'].append({'dest':dest,'strategy':strategy,'mode':mode,'vertices':len(g.nodes),'edges':len(g.edges),'dijkstra_ms':ta,'bellman_ms':tb,'equal':all(abs(a[i]-b[i])<1e-7 for i in a)})
    g=s.graph(1)
    for count in (4,8,12,18):
        roots=[0]+rng.sample(range(1,100),count)
        dist=[g.dijkstra(i)[0] for i in roots];matrix=[[d[j] for j in roots] for d in dist]
        approx,ta=measure(lambda:tour(matrix,False),3)
        item={'targets':count,'heuristic_ms':ta,'heuristic_cost':round(approx[1],3)}
        if count<=12:
            exact,te=measure(lambda:tour(matrix),3)
            item.update(exact_ms=te,exact_cost=round(exact[1],3),gap_percent=round(100*(approx[1]/exact[1]-1),3))
        if count<=8:
            def exhaustive():
                return min(sum(matrix[a][b] for a,b in zip(p,p[1:])) for mid in itertools.permutations(range(1,count+1)) for p in [[0]+list(mid)+[0]])
            val,tv=measure(exhaustive,1)
            item.update(exhaustive_ms=tv,exact_matches_exhaustive=abs(val-exact[1])<1e-6)
        results['tour'].append(item)
    idx=TextIndex();texts={i:f'模拟旅游日记编号{i}，城市{i%100}；自然摄影与咖啡馆。' for i in range(10000)}
    for ident,text in texts.items():idx.add(ident,text)
    for q in ('编号9876','自然','城市25'):
        a,ta=measure(lambda:idx.find(q));b,tb=measure(lambda:{i for i,t in texts.items() if q in t})
        results['search'].append({'n':len(texts),'query':q,'matches':len(a),'index_ms':ta,'scan_ms':tb,'equal':a==b})
    for text in ['短日记',s.diaries[1]['content'],s.diaries[1]['content']*20]:
        raw=text.encode();a,ta=measure(lambda:huffman_compress(raw));b,tb=measure(lambda:zlib.compress(raw))
        results['compression'].append({'raw_bytes':len(raw),'huffman_bytes':len(a),'huffman_ms':ta,'zlib_bytes':len(b),'zlib_ms':tb,'note':'zlib仅作基线，应用存储使用手写Huffman；Huffman含频率表'})
    s.db.close();Path(output).parent.mkdir(parents=True,exist_ok=True)
    Path(output).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(results,ensure_ascii=False,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data-dir',default=str(Path(__file__).resolve().parents[2]/'data'));p.add_argument('--output',default=str(Path(__file__).resolve().parents[2]/'document'/'benchmark.json'));a=p.parse_args();run(a.data_dir,a.output)
