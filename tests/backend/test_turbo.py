from unittest.mock import patch
import sqlite3,json
from pathlib import Path
with patch('sqlite3.connect',return_value=sqlite3.connect(':memory:',isolation_level=None)):
    from backend import app as a
graphs=[]
for speed,n in [('标准',20),('极速',8),('超极速',4)]:
 for first,last in [('', ''),('sample.png',''),('sample.png','sample.png')]:
    cfg=a.Config(prompt='lake',res='720P',speed=speed).model_dump()
    g=a.graph(cfg,5,42,first,last)
    assert g['132']['inputs']['steps']==n
    if n==20:assert '142' not in g
    else:assert str(n)+'step' in g['142']['inputs']['lora_name']
    graphs.append(g)
ref=json.loads(Path('../workflows/H3-Ref2V-Turbo4.api.json').read_text(encoding='utf8'))
assert ref['124']['inputs']['steps']==4 and 'ref2v_turbo_4step' in ref['145']['inputs']['lora_name']
graphs.append(ref)
Path('temp/turbo-tests.json').write_text(json.dumps(graphs))
