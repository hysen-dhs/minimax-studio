import asyncio,json,sqlite3,subprocess,tempfile,sys
from pathlib import Path
from unittest.mock import patch
from fastapi import UploadFile
with patch('sqlite3.connect',return_value=sqlite3.connect(':memory:',isolation_level=None)):
    from backend import app as a
async def main():
    with tempfile.TemporaryDirectory(dir=a.S/'temp') as d:
        root=Path(d)
        a.I=root/'Studio'
        a.I.mkdir()
        a.status['online']=True
        assert a.pe_ready() and a.ready() and a.ready('BF16')
        graphs=[a.pe_graph('blue vase')]
        assert 'Simplified Chinese' in graphs[0]['2']['inputs']['prompt']
        assert graphs[0]['2']['inputs']['prompt'].endswith('input_text: blue vase\noutput_text:')
        assert a.caption({'3':{'text':['{"expanded_caption":"a blue vase"}']}})=='a blue vase'
        with patch.object(a,'pe_busy',True):
            try:await a.submit(a.Config(prompt='test'))
            except a.HTTPException as exc:assert exc.status_code==409
            else:raise AssertionError()

        names=[]
        for i in range(9):
            with (a.S/'frontend/lake.png').open('rb') as f:
                names.append(await a.upload(UploadFile(f,size=1)))
        for count in [1,2,9]:
            c=a.Config(prompt='test',mode='图片编辑',res='1K',quantity=2,image_model='BF16' if count==2 else 'INT8',first=names[0],images=names[:count] if count>1 else [])
            task=await a.submit(c)
            g=a.image_graph(task['cfg'],'Studio/test')
            assert g['1']['inputs']['unet_name']==a.IMAGE_FILES[c.image_model]
            for i,name in enumerate(names[:count],1):
                idx=g['5']['inputs'][f'images.image_{i}'][0]
                assert g[idx]['inputs']['image']=='Studio/'+name
            graphs.append(g)
        for files in ([],names*2,names[:1],['../bad.png']):
            try:await a.submit(a.Config(prompt='<Picture 2>',mode='图片编辑',res='1K',images=files))
            except a.HTTPException:pass
            else:raise AssertionError()
        (root/'graphs.json').write_text(json.dumps(graphs))
        s=(a.S/'backend/validate.py').read_text().replace("r/'input'",repr(str(root))).replace("r/'Studio/temp/test.json'","Path("+repr(str(root/'graphs.json'))+")").replace('asyncio.run(test())','        assert result[0],result[3]\nasyncio.run(test())')
        subprocess.run([str(a.R/'env/Scripts/python.exe'),'-c',s],check=True)
asyncio.run(main())
