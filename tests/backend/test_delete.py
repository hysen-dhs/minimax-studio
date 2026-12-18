import asyncio,sqlite3,tempfile
from pathlib import Path
from unittest.mock import patch
with patch('sqlite3.connect',return_value=sqlite3.connect(':memory:',isolation_level=None)):
    from backend import app as a
async def test():
    with tempfile.TemporaryDirectory(dir='temp') as d:
        a.O=Path(d)
        for mode in ['文生图','文生视频']:
            j=dict(id=a.uid(),cfg=dict(mode=mode),state='已完成')
            a.save(j)
            p=a.output_path(j)
            p.write_bytes(b'test')
            try:await a.action(j['id'],'forget')
            except a.HTTPException as e:assert e.status_code==409
            else:raise AssertionError()
            assert p.exists()
            with patch.object(Path,'rename',side_effect=PermissionError):
                try:await a.action(j['id'],'delete')
                except a.HTTPException:pass
                else:raise AssertionError()
            assert p.exists() and j['id'] in a.jobs
            await a.action(j['id'],'delete')
            assert not p.exists() and not a.jobs and not list(a.O.iterdir())
            assert not a.db.execute('select * from jobs').fetchall()
            a.save(j)
            assert a.missing(j)
            await a.action(j['id'],'forget')
            assert not a.jobs
        print('Delete tests OK')
asyncio.run(test())
