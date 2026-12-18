import asyncio,sqlite3
from unittest.mock import patch
with patch('sqlite3.connect',return_value=sqlite3.connect(':memory:',isolation_level=None)):
    from backend import app as a
a.status['online']=True
async def test():
    for mode,res,n,seed in [('文生图','2K',4,50),('文生图','2K',32,-1),('文生视频','1080P',4,50),('文生视频','720P',32,-1)]:
        a.jobs.clear()
        await a.submit(a.Config(mode=mode,prompt='test',res=res,quantity=n,seed=seed))
        rows=list(a.jobs.values())
        seeds=[x['cfg']['seed'] for x in rows]
        assert len(set(seeds))==len(rows)==n
        assert seed==-1 or seeds==list(range(seed,seed+n))
        assert [x['ordinal'] for x in rows]==list(range(1,n+1))
        assert all(x['total']==n and x['cfg']['quantity']==1 for x in rows)
    print('Batch tests OK')
asyncio.run(test())
