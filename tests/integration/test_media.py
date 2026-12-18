import sqlite3
from unittest.mock import patch

with patch("sqlite3.connect", return_value=sqlite3.connect(":memory:", isolation_level=None)):
    from backend import app as a
import tempfile,asyncio
from pathlib import Path
async def test():
    with tempfile.TemporaryDirectory(dir=a.S/'temp') as d:
        a.O=a.I=Path(d)
        (a.O/'parts').mkdir()
        a.save=lambda x:None
        async def fake(j,g):
            clip=a.O/'sample.mp4'
            if j['part']==2:assert (a.I/g['1']['inputs']['image'].split('/')[-1]).exists()
            await a.runff('-f','lavfi','-i','color=green:s=160x96:r=24','-f','lavfi','-i','sine=frequency=440','-t','10.2',clip)
            return clip
        a.render=fake
        j=dict(id=a.uid(),cfg=a.Config(prompt='test',duration=20,seed=5).model_dump())
        await a.produce(j)
        dur,secs=a.imageio_ffmpeg.count_frames_and_secs(str(a.O/(j['id']+'.mp4')))
        print(dur,secs)
        assert dur==480
asyncio.run(test())
