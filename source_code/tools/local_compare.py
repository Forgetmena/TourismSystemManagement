"""Run identical deterministic, closed-answer course tasks with two local models."""
import argparse
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASKS = [
    ('topk', 'Give the three largest values of [9,1,7,7,3,10,2] in descending order, including duplicates. Output only a JSON array.', [10,9,7]),
    ('distance', 'A directed graph has A->B cost 2, B->C cost 3, A->C cost 10. What is the shortest distance from A to C? Output only an integer.', 5),
    ('time', 'A road is 210 meters long. Walking speed is 1.4 m/s times a congestion factor of 0.5. How many seconds does it take? Output only an integer.', 300),
    ('title', 'Which data structure has expected constant-time lookup for an exact diary title? A: linked list, B: hash table, C: stack. Answer with one letter only.', 'B'),
    ('tsp', 'How many different orders exist for visiting 4 distinct destinations once each with a fixed start and end? Output only an integer.', 24),
    ('compression', 'Which is a lossless compression algorithm? A: Huffman, B: Dijkstra, C: KMP. Answer with one letter only.', 'A'),
    ('update', 'A diary has 18 views. Three more users each open it once. How many views now? Output only an integer.', 21),
    ('rating', 'Alice rates a diary 5, then changes her rating to 3. Bob rates it 5. Only the latest rating per person counts. Output the mean as an integer only.', 4),
]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--models',type=Path,default=ROOT/'_build/models')
    parser.add_argument('--output',type=Path,default=ROOT/'document/local_comparison.json')
    args=parser.parse_args()
    records=[]
    for name,model in [('Qwen2.5-0.5B-Instruct Q4_K_M','qwen.gguf'),('SmolVLM-256M-Instruct Q8_0','smol.gguf')]:
        for task,prompt,answer in TASKS:
            cmd=[str(args.models/'runner/llama-cli.exe'),'-m',str(args.models/model),'-p',prompt,'-t','4','-c','2048','-n','64','--temp','0','--seed','42','--single-turn','--simple-io','--no-display-prompt','--no-warmup','--no-show-timings']
            start=time.perf_counter()
            r=subprocess.run(cmd,capture_output=True,check=True,timeout=60)
            elapsed=round(time.perf_counter()-start,3)
            text=r.stdout.decode('utf-8',errors='replace').replace('\r','')
            marker='> '+prompt+'\n'
            if marker not in text: raise ValueError('Unexpected llama-cli output, inspect the runner version')
            reply=text.split(marker,1)[-1].rsplit('Exiting...',1)[0].strip()
            try: parsed=json.loads(reply)
            except ValueError: parsed=reply
            passed=type(parsed)==type(answer) and parsed==answer
            records.append(dict(model=name,task=task,prompt=prompt,expected=answer,response=reply,exact_pass=passed,seconds=elapsed))
            print(name,task,passed,elapsed,reply[:80],flush=True)
    args.output.write_text(json.dumps(dict(runtime='llama.cpp b13412 CPU, 4 threads, n_ctx=2048, max_tokens=64, temperature=0, seed=42',method='Each task once. Time includes process and model startup. Strict output format. Text input only.',results=records),ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()
