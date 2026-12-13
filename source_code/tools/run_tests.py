import io
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'source_code'))
stream=io.StringIO();suite=unittest.defaultTestLoader.discover(str(ROOT/'source_code'/'tests'))
result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
text=stream.getvalue();output=ROOT/'document'/'test_results.txt';output.parent.mkdir(exist_ok=True);output.write_text(text,encoding='utf-8')
print(text);sys.exit(0 if result.wasSuccessful() else 1)
