import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from algorithms import huffman_compress,huffman_decompress
p=argparse.ArgumentParser();p.add_argument('action',choices=['compress','decompress']);p.add_argument('input');p.add_argument('output');a=p.parse_args()
raw=Path(a.input).read_bytes();Path(a.output).write_bytes((huffman_compress if a.action=='compress' else huffman_decompress)(raw))
print('完成：',a.output)
