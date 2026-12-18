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
        src=root/'test.mp4'
        await a.runff('-f','lavfi','-i','color=red:size=320x240:rate=30','-f','lavfi','-i','sine=frequency=330','-t',3,'-pix_fmt','yuv420p',src)
        names={}
        for k in ('videos','audios'):
            with src.open('rb') as f:
                names[k]=[await a.upload_reference(k,UploadFile(f,size=src.stat().st_size))]
        with (a.S/'frontend/lake.png').open('rb') as f:
            names['images']=[await a.upload(UploadFile(f,size=1))]
        graphs=[]
        for speed in ('标准','超极速'):
            for keys in [('images',),('videos',),('audios',),tuple(names)]:
                c=a.Config(prompt='测试',mode='参考生视频',video_model='Ref2VA',speed=speed,quantity=2,**{k:names[k] for k in keys})
                task=await a.submit(c)
                g=a.graph(task['cfg'],5,42)
                assert g['135']['inputs']['unet_name']==a.ref.UNET
                assert g['132']['inputs']['steps']==(20 if speed=='标准' else 4)
                if speed=='超极速':assert g['142']['inputs']['lora_name']==a.ref.TURBO
                graphs.append(g)
            graphs.append(a.graph(task['cfg'],10,43,first=names['images'][0]))
        assert len(a.jobs)==16
        for kw in ({},{'images':['../bad.png']},{'images':names['images'],'speed':'极速'}):
            try:await a.submit(a.Config(prompt='test',mode='参考生视频',video_model='Ref2VA',**kw))
            except a.HTTPException:pass
            else:raise AssertionError()
        (root/'graphs.json').write_text(json.dumps(graphs))
        s=(a.S/'backend/validate.py').read_text().replace("r/'input'",repr(str(root))).replace("r/'Studio/temp/test.json'","Path("+repr(str(root/'graphs.json'))+")").replace('asyncio.run(test())','        assert result[0],result[3]\nasyncio.run(test())')
        subprocess.run([str(a.R/'env/Scripts/python.exe'),'-c',s],check=True)
asyncio.run(main())
