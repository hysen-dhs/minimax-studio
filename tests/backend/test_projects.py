"""Run with python -m tests.backend.test_projects, never open the live jobs DB."""
import asyncio
import io
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image

from backend.projects import Projects, snapshot

with patch("sqlite3.connect", return_value=sqlite3.connect(":memory:", isolation_level=None)):
    from backend import app as a


async def test(root):
    a.I, a.O = root/"in/Studio", root/"out/Studio"
    a.I.mkdir(parents=True)
    a.O.mkdir(parents=True)
    file = root/"sandbox.db"
    a.db = sqlite3.connect(file, isolation_level=None)
    a.db.execute("create table jobs(id text primary key,data text)")
    a.projects = Projects(a.db, root/"Projects", a.jobs, a.Config.model_validate)
    a.status["online"] = True
    transport = httpx.ASGITransport(app=a.api)
    async with httpx.AsyncClient(transport=transport,base_url="http://127.0.0.1:8888",
                                 headers={"X-Studio":"1"}) as client:
        async def post(url, **data):
            res = await client.post("/api/"+url,json=data)
            assert res.status_code == 200, res.text
            return res.json()

        x = await post("projects/create",name="雨夜来信")
        y = await post("projects/create",name="第二部",path=str(root/"Custom"))
        assert len(list((root/"backups").glob("*.sqlite"))) == 1
        assert not (Path(x["path"])/"参考素材").exists()
        assert (await client.post("/api/projects/create",json={"name":"雨夜来信"})).status_code == 409
        key = x["id"]
        q = "?project="+key
        other = "?project="+y["id"]
        buf = io.BytesIO()
        Image.new("RGB",(32,32)).save(buf,format="PNG")
        name = (await client.post("/api/upload"+q,files={"file":("a.png",buf.getvalue())})).json()
        assert (await a.state(key))["assets"] == [name]
        assert not (await a.state(y["id"]))["assets"] and not (await a.state())["assets"]
        assert (await client.get("/projects/"+key+"/media/"+name)).is_success
        assert (await client.get("/projects/"+y["id"]+"/media/"+name)).status_code == 404
        config = dict(mode="图片编辑",prompt="mock",res="1K",images=[name],quantity=2)
        with patch.object(a,"ready",return_value=True):
            assert (await client.post("/api/jobs"+other,json=config)).status_code==400
            task = await post("jobs"+q,**config)
        assert len((await a.state(y["id"]))["queue"])==2
        assert not (await a.state(y["id"]))["jobs"]
        j = a.jobs[task["id"]]

        async def fake_render(job,graph):
            assert (await a.state(y["id"]))["queue"][0]["start"] == job["start"]
            staged = graph["4"]["inputs"]["image"]
            assert (a.I.parent/staged).is_file()
            result = a.O/"fake.png"
            result.write_bytes(buf.getvalue())
            return result

        with patch.object(a,"render",fake_render):
            await a.produce(j)
        a.save(j)
        assert not list(a.I.iterdir())
        assert j["output_name"].endswith(f"-{j['cfg']['seed']}.png")
        assert (await a.media(j["id"]+".png",key)).path==a.output_path(j)
        assert a.output_path(j).is_file() and a.output_path(j).is_relative_to(Path(x["path"]))
        assert (await client.post("/api/"+j["id"]+"/like"+other)).status_code==404
        await post(j["id"]+"/like"+q)
        await post("projects/rename",id=key,name="改名")
        await post("projects/hide",id=key)
        assert len((await a.recent_projects())["items"]) == 1
        a.jobs.pop(j["id"])
        a.projects = Projects(a.db, root/"Projects", a.jobs, a.Config.model_validate)
        assert (await post("projects/open",path=x["path"]))["name"]=="改名"
        assert any(r.get("liked") for r in (await a.state(key))["jobs"])
        # Actual FFmpeg mux with synthetic frames, no ComfyUI or GPU job.
        task = await post("jobs"+q, mode="首尾帧",prompt="mock",first=j["id"]+".png",last=name)
        video = a.jobs[task["id"]]

        async def fake_video(job, graph):
            for node in ("1","2"):
                staged = graph[node]["inputs"]["image"]
                assert (a.I.parent/staged).is_file()
            clip = a.O/"synthetic.mp4"
            await a.runff("-f","lavfi","-i","color=green:s=160x96:r=24",
                          "-f","lavfi","-i","sine=frequency=440","-t","5.2",clip)
            return clip

        with patch.object(a,"render",fake_video):
            await a.produce(video)
        a.save(video)
        assert video["output_name"].endswith(f"-{video['cfg']['seed']}.mp4")
        assert a.output_path(video).parent.name == "视频"
        assert a.imageio_ffmpeg.count_frames_and_secs(str(a.output_path(video)))[0] == 120
        for work in (j,video):
            url = "/api/thumbnail/"+work["id"]
            assert (await client.get(url+other)).status_code == 404
            preview = await client.get(url+q)
            assert preview.status_code == 200, preview.content[:120]
            with Image.open(io.BytesIO(preview.content)) as img:
                assert img.format == "WEBP" and max(img.size) <= 640
            with patch.object(a,"render_thumbnail",side_effect=AssertionError):
                assert (await client.get(url+q)).content == preview.content
            meta = await post(work["id"]+"/info"+q)
            assert meta["size"] == a.output_path(work).stat().st_size
        cover = a.thumbnail_path(a.output_path(video),video["id"])
        pic = a.thumbnail_path(a.output_path(j),j["id"])
        assert cover.exists() and pic.exists()
        original = Path(x["path"])
        offline = original.rename(root/"moved")
        assert (await client.get("/api/state"+q)).status_code==409
        offline.rename(original)
        assert cover.exists() and pic.exists()
        a.output_path(video).unlink()
        assert video["id"] in (await a.state(key))["missing_previews"]
        assert not cover.exists() and video["id"] in a.jobs
        await post(j["id"]+"/delete"+q)
        assert not a.output_path(j).exists() and not pic.exists()
        for _ in range(4):
            snapshot(a.db,file)
        assert len(list((root/"backups").glob("*.sqlite"))) == 3
    a.db.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="temp") as folder:
        asyncio.run(test(Path(folder).resolve()))
    print("Project isolation, archive, recovery and backups OK")
