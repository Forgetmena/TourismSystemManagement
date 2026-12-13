"""Run two real configured models. No invented responses or comparison scores."""
import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

TASKS=[
 ('topk','只输出JSON {"topk":[整数]}。对 [9,1,7,7,3,10,2] 求降序前3项。',[10,9,7],'topk'),
 ('directed_path','只输出JSON {"distance":数值}。有向边 A→B=2,A→C=10,B→C=3,C→A=1。求A到C最短距离。',5,'distance'),
 ('complexity','只输出JSON {"complexity":"表达式"}。用大小为k的最小堆求n个元素的top-k，忽略最后输出排序，时间复杂度是什么？写成 O(n log k)。','O(n log k)','complexity')]


def main():
    p=argparse.ArgumentParser();p.add_argument('--models',nargs='+',required=True);p.add_argument('--output',default='document/model_comparison.json');a=p.parse_args()
    if len(a.models)<2: p.error('至少提供两个真实模型名称')
    key=os.environ.get('TRAVEL_AI_KEY');base=os.environ.get('TRAVEL_AI_BASE_URL','https://api.openai.com/v1').rstrip('/')
    if not key: p.error('未设置TRAVEL_AI_KEY，未产生模型比较结果')
    results=[]
    for model in a.models:
        for name,prompt,expected,field in TASKS:
            before=time.perf_counter();item={'model':model,'task':name,'prompt':prompt,'expected':expected}
            try:
                payload={'model':model,'messages':[{'role':'user','content':prompt}],'temperature':0}
                req=urllib.request.Request(base+'/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
                with urllib.request.urlopen(req,timeout=60) as response:result=json.load(response)
                answer=result['choices'][0]['message']['content'];item['response']=answer;item['usage']=result.get('usage')
                try:item['exact_pass']=json.loads(answer)[field]==expected
                except (ValueError,KeyError,TypeError):item['exact_pass']=False
            except Exception as exc:item.update(error=type(exc).__name__,exact_pass=False)
            item['elapsed_seconds']=round(time.perf_counter()-before,3);results.append(item)
    output=Path(a.output);output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps({'results':results,'limitation':'每题一次；仅固定任务正确性与延迟，不代表模型总体能力或公平统计结论。密钥未写入报告。'},ensure_ascii=False,indent=2),encoding='utf-8')
    print('真实模型评测记录已保存：',output)


if __name__=='__main__':main()
