import sqlite3
from unittest.mock import patch

with patch("sqlite3.connect", return_value=sqlite3.connect(":memory:", isolation_level=None)):
    from backend import app as a
import tempfile,asyncio,subprocess
from pathlib import Path
async def test():
    with tempfile.TemporaryDirectory(dir=a.S/'temp') as d:
        root=Path(d).resolve()
        a.I,a.O=root/'input/Studio',root/'output/Studio'
        a.I.mkdir(parents=True)
        a.O.mkdir(parents=True)
        a.save=lambda x:None
        sample=root/'sample.mp4'
        await a.runff('-f','lavfi','-i','color=green:s=160x96:r=24',
                      '-f','lavfi','-i','sine=frequency=440','-t','15.2',sample)
        async def fake(j,g):
            clip=a.O.parent/(g['149']['inputs']['filename_prefix']+'.mp4')
            if j['part']==2 or j['cfg']['source']:
                assert (a.I.parent/g['1']['inputs']['image']).is_file()
            clip.write_bytes(sample.read_bytes())
            return clip
        a.render=fake
        results=[]
        for seconds,source in [(n,'') for n in (5,10,15,20,25,30)]+[(5,'extend')]:
            seed=seconds+bool(source)
            cfg=a.Config(prompt='test',duration=seconds,seed=seed).model_dump()
            if source:
                cfg['source']=results[0]['id']
            j=dict(id=a.uid(),cfg=cfg)
            await a.produce(j)
            assert j['output_name'].endswith(f'-{seed}.mp4')
            a.jobs[j['id']]=j
            results.append(j)
            assert (await a.media(j['id']+'.mp4')).path==a.output_path(j)
            frames,secs=a.imageio_ffmpeg.count_frames_and_secs(str(a.output_path(j)))
            print(seconds,source,frames,secs)
            assert frames==24*(seconds+5*bool(source))
            if seconds>15:
                import array
                cut=10 if seconds==20 else 15
                pcm=subprocess.check_output([a.ff,'-v','error','-i',str(a.output_path(j)),
                    '-ss',str(cut-.02),'-t','0.04','-ac','1','-ar','32000','-f','s16le','-'])
                samples=array.array('h',pcm)
                assert len(samples)==1280 and min(max(map(abs,samples[i:i+160])) for i in range(0,1280,160))>500
            folder=next((a.O.parent/'StudioTemp').glob(f'*-{seed}'))
            assert (folder/'concat.txt').exists()==bool(source or seconds>15)
            assert len(list((folder/'raw').glob('*.mp4')))==1+(seconds>15)
        def audio(path, start):
            return subprocess.run([a.ff,'-v','error','-ss',str(start),'-i',str(path),
                                   '-map','0:a:0','-t','0.5','-f','s16le','-'],capture_output=True)
        assert any(audio(a.output_path(results[0]),1).stdout)
        for model in ('FL2VA','Ref2VA'):
            c=a.Config(prompt='花园',video_model=model,sound='仅环境音').model_dump()
            g=a.graph(c,5,42)
            assert '声音要求' in g['139']['inputs']['prompt'] and c['prompt']=='花园'
        for seed,seconds in [(90,5),(91,20),(92,5),(93,5)]:
            c=a.Config(prompt='test',duration=seconds,seed=seed,sound='完全静音').model_dump()
            if seed==92:
                c['source']=results[0]['id']
            if seed==93:
                c.update(source=results[-3]['id'],sound='模型原声')
            row=dict(id=a.uid(),cfg=c)
            await a.produce(row)
            a.jobs[row['id']]=row
            results.append(row)
            path=a.output_path(row)
            assert a.imageio_ffmpeg.count_frames_and_secs(str(path))[0]==24*(seconds+5*bool(c['source']))
            if seed==93:
                assert not any(audio(path,1).stdout) and any(audio(path,6).stdout)
            else:
                probe=audio(path,1)
                assert probe.returncode and b'matches no streams' in probe.stderr,probe.stderr
        assert any(audio(a.output_path(results[0]),1).stdout)
        for seed in (77,78):
            j=dict(id=a.uid(),cfg=a.Config(prompt='test',duration=5,seed=seed).model_dump())
            async def interrupt(job,graph):
                raw=await fake(job,graph)
                if seed==77:
                    raise ValueError('test failure')
                job['cancel']=True
                return raw
            a.render=interrupt
            try:
                await a.produce(j)
            except ValueError as exc:
                assert str(exc)=='test failure' and seed==77
            assert not a.output_path(j).exists()
            assert list((a.O.parent/'StudioTemp').glob(f'*-{seed}/raw/*.mp4'))
        other=a.O.parent/'StudioTemp'/'20261220000000-999'
        other.mkdir()
        keep=other/'keep.txt'
        keep.write_text('unmanaged')
        saved=next(folder.glob('raw/*.mp4')).rename(root/'saved.mp4')
        a.workspace.cleanup(a.I.parent,a.O.parent)
        assert keep.exists() and saved.exists()
        assert list((a.O.parent/'StudioTemp').iterdir())==[other]
        assert not list((a.I.parent/'StudioTemp').iterdir())
        assert all(a.output_path(row).exists() for row in results)
asyncio.run(test())
