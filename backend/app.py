from backend.projects import Projects, ACTIVE, safe
from contextlib import closing, nullcontext
from backend import references as ref, workspace
import ctypes, re
capacity=ctypes.c_ulonglong()
ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(capacity))
import asyncio as A, json, time, uuid, sqlite3, subprocess, os, io, secrets, shutil
from pathlib import Path
from typing import Literal
import httpx,psutil,websockets,imageio_ffmpeg
from PIL import Image,ImageOps
from fastapi import FastAPI,HTTPException,UploadFile,Request
from fastapi.responses import FileResponse,JSONResponse,Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field

S=Path(__file__).resolve().parents[1]
R=S.parent
I=R/'input'/'Studio'
O=R/'output'/'Studio'
for folder in I,O: folder.mkdir(exist_ok=True)
ff=imageio_ffmpeg.get_ffmpeg_exe()
model=json.loads((S/'workflows/base.json').read_text(encoding='utf-8-sig'))['nodes'][0]['widgets_values_named']
db=sqlite3.connect(S/'database/studio.db',isolation_level=None)
db.execute('create table if not exists jobs(id text primary key,data text)')
jobs={k:json.loads(v) for k,v in db.execute('select * from jobs order by rowid')}


def save(j):
    jobs[j['id']]=j
    if j.get('project') and j['state'] not in ACTIVE:
        j.pop('pending_sync', None)
        try:
            with closing(projects.connect(j['project'])) as conn:
                conn.execute('insert or replace into jobs values(?,?)',(j['id'],json.dumps(j)))
            db.execute('delete from jobs where id=?',(j['id'],))
            return
        except (OSError, sqlite3.Error, HTTPException):
            # Keep the queue row for recovery when the project disk returns.
            j['pending_sync'] = True
    db.execute('insert into jobs values(?,?) on conflict(id) do update set data=excluded.data',(j['id'],json.dumps(j)))
from backend.version import read_release

RELEASE_INFO = read_release()
api = FastAPI(title="AIGC Studio", version=RELEASE_INFO["version"])


@api.get("/api/version")
async def version_info():
    return RELEASE_INFO


client=httpx.AsyncClient(base_url='http://127.0.0.1:8188',trust_env=False,timeout=15)
status={'online':False,'gpu':[]}
uid=lambda:uuid.uuid4().hex
IMAGE_MODES=('文生图','图片编辑')
IMAGE_SIZES={'1K':(1344,768,1024),'2K':(2688,1504,2048),'4K':(4096,2304,4096)}
weights=json.loads((R/'models/h3i.json').read_text(encoding='utf8'))['siblings']
IMAGE_FILES = {
    'INT8': 'minimax_h3_image_pruned_int8_convrot.safetensors',
    'BF16': 'minimax_h3_image_pruned_bf16.safetensors',
}
PE_FILE = 'qwen3.8_27b_minimax_h3_image_pe_w4a8_gptq.safetensors'
PE_FLOW = R/'workflows/H3-Image-PE-27B.api.json'
sizes = {x['rfilename']: x['size'] for x in weights}
pe_busy = False
stop_until = 0.0


def require_accepting():
    if time.monotonic() < stop_until:
        raise HTTPException(409,'Studio 正在退出')


@api.post('/api/prepare-stop')
async def prepare_stop():
    global stop_until
    if pe_busy or any(j['state'] in ACTIVE for j in jobs.values()):
        raise HTTPException(409,'请先等待任务完成')
    stop_until=time.monotonic()+15
    return os.getpid()


pe_task = None

def installed(name):
    path = R/'models'/name
    return path.is_file() and path.stat().st_size == sizes.get(name)

def ready(variant='INT8'):
    return all(installed(name) for name in (
        'diffusion_models/'+IMAGE_FILES[variant], 'vae/minimax_h3_image_vae_fp16.safetensors',
        'text_encoders/'+model['clip_name']))

def pe_ready():
    return PE_FLOW.is_file() and installed('text_encoders/'+PE_FILE)

def pe_graph(prompt):
    template = json.loads(PE_FLOW.read_text(encoding='utf-8-sig'))['2']['inputs']
    chinese = template['prompt'].replace('English','Simplified Chinese').replace('ENGLISH','CHINESE')
    prefix, marker, _ = chinese.rpartition('\ninput_text:')
    if not marker:
        raise ValueError('扩写模板格式错误')
    return {
        '1': dict(class_type='CLIPLoader',inputs=dict(clip_name=PE_FILE,type='minimax',device='default')),
        '2': dict(class_type='TextGenerateV2',inputs=dict(clip=['1',0],sampling_mode='off',
            max_length=4096,thinking=True,use_default_template=True,system_prompt=template['system_prompt']+
            ' Write expanded_caption in Simplified Chinese. Preserve quoted text verbatim.',
            prompt=prefix+marker+' '+prompt+'\noutput_text:')),
        '3': dict(class_type='PreviewAny',inputs=dict(source=['2',0])),
    }

def caption(outputs):
    raw = outputs['3']['text'][0].rsplit('</think>',1)[-1].strip()
    value = json.loads(raw)['expanded_caption']
    if not isinstance(value,str) or not value.strip() or '<think' in value:
        raise ValueError('扩写结果无效')
    return value.strip()

def canvas(w,h):
    if not (512<=w<=8192 and 512<=h<=8192):
        raise HTTPException(400,'宽高各需 512–8192 像素')
    if max(w,h)>4*min(w,h):raise HTTPException(400,'长边不能超过短边的 4 倍')
    x,y=(w+31)//32*32,(h+31)//32*32
    if x*y>20_000_000:raise HTTPException(400,'对齐后的画布不能超过 2000 万像素')
    return x,y

def finish_image(path,target,c):
    if c['res']=='自定义':
        w,h=c['width'],c['height']
        with Image.open(path) as im:
            if im.size!=canvas(w,h):raise ValueError('输出尺寸与画布不符')
            if im.size!=(w,h):
                x,y=(im.width-w)//2,(im.height-h)//2
                im.crop((x,y,x+w,y+h)).save(target)
        if (w,h)!=canvas(w,h):
            return
    shutil.copyfile(path, target)

def image_graph(c,prefix):
    if c['res']=='自定义':
        w,h=canvas(c['width'],c['height'])
    else:
        w,h,square=IMAGE_SIZES[c['res']]
        if c['ratio']=='9:16':w,h=h,w
        if c['ratio']=='1:1':w=h=square
    g={}
    def node(i,t,**kw):
        g[str(i)]={'class_type':t,'inputs':kw}
        return [str(i),0]
    m=node(1,'UNETLoader',unet_name=IMAGE_FILES[c.get('image_model','INT8')],weight_dtype='default')
    clip=node(2,'CLIPLoader',clip_name=model['clip_name'],type='minimax',device='default')
    vae=node(3,'VAELoader',vae_name='minimax_h3_image_vae_fp16.safetensors')
    refs={}
    if c['mode']=='图片编辑':
        for i,name in enumerate(c.get('images') or [c['first']],1):
            refs[f'images.image_{i}']=node(3+i if i==1 else 10+i,'LoadImage',image=ref.media_name(name))
    pos=node(5,'MiniMaxH3ImageConditioning',clip=clip,vae=vae,prompt=c['prompt'],width=w,height=h,**refs)
    neg=node(6,'ConditioningZeroOut',conditioning=pos)
    z=node(7,'KSampler',model=m,positive=pos,negative=neg,latent_image=['5',1],seed=c['seed'],steps=6,cfg=1.,sampler_name='euler',scheduler='simple',denoise=1.)
    img=node(8,'VAEDecodeTiled',samples=z,vae=vae,tile_size=512,overlap=64,temporal_size=64,temporal_overlap=8)
    node(149,'SaveImage',images=img,filename_prefix=prefix)
    return g

class Config(BaseModel):
    prompt:str=Field(min_length=1,max_length=2000)
    original_prompt:str=Field(default='',max_length=2000)
    image_model:Literal['INT8','BF16']='INT8'
    video_model:Literal['FL2VA','Ref2VA']='FL2VA'
    images:list[str]=Field(default_factory=list)
    videos:list[str]=Field(default_factory=list)
    audios:list[str]=Field(default_factory=list)
    mode:Literal['参考生视频','文生视频','图生视频','首尾帧','文生图','图片编辑']='文生视频'
    width:int=Field(default=1920,strict=True)
    height:int=Field(default=1080,strict=True)
    res:Literal['480P','720P','1080P','1K','2K','4K','自定义']='480P'
    ratio:Literal['16:9','9:16','1:1']='16:9'
    duration:Literal[5,10,15,20,25,30]=5
    speed:Literal['标准','极速','超极速']='标准'
    quantity:int=Field(default=1,ge=1,le=32,strict=True)
    seed:int=Field(default=-1,ge=-1,le=2**48-1)
    steps:int=Field(default=20,ge=1,le=50)
    first:str=''
    last:str=''
    source:str=''
    sound:Literal['模型原声','仅环境音','完全静音']='模型原声'


projects = Projects(db, R/'Projects', jobs, Config.model_validate)
for j in jobs.values():
    if j['state'] in ('运行中','排队中'):
        j.update(state='已中断',error='服务重启，请检查 ComfyUI 队列后复用参数。')
        save(j)


def graph(c,sec,seed,first='',last='',prefix='Studio/test'):
    w,h={'480P':(864,480),'720P':(1280,704),'1080P':(1920,1088)}[c['res']]
    if c['ratio']=='9:16': w,h=h,w
    if c['ratio']=='1:1':w=h
    if c.get('sound')=='仅环境音':
        c=dict(c,prompt=c['prompt']+'\n声音要求：只保留符合画面的自然环境声和轻微动作声。全程没有人声、对白、旁白、歌声或配乐。')
    g={}
    def add(i,t,**kw):
        g[str(i)]={'class_type':t,'inputs':kw}
        return [str(i),0]
    v=add(127,'VAELoader',vae_name=model['vae_name'])
    a=add(128,'VAELoader',vae_name=model['vae_name_1'])
    reference=c.get('video_model')=='Ref2VA'
    m=add(135,'UNETLoader',unet_name=ref.UNET if reference else model['unet_name'],weight_dtype='default')
    if c['speed'] in ('极速','超极速'):
        adapter='minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors' if c['speed']=='超极速' else model['lora_name']
        m=add(142,'LoraLoaderModelOnly',model=m,lora_name=ref.TURBO if reference else adapter,strength_model=1.)
    clip=add(136,'CLIPLoader',clip_name=model['clip_name'],type='minimax',device='default')
    pics={}
    if first:pics['first_frame']=add(1,'LoadImage',image=ref.media_name(first))
    if last:pics['last_frame']=add(2,'LoadImage',image=ref.media_name(last))
    cond=ref.condition(add,c,clip,v,a,w,h,sec*24+(5-sec*24)%17,first) if reference else add(139,'MiniMaxH3ImageToVideo',clip=clip,vae=v,prompt=c['prompt'],width=w,height=h,length=sec*24+(5-sec*24)%17,**pics)
    latent=add(133,'SamplerCustomAdvanced',noise=add(137,'RandomNoise',noise_seed=seed),guider=add(134,'BasicGuider',model=m,conditioning=cond),sampler=add(131,'KSamplerSelect',sampler_name='res_multistep'),sigmas=add(132,'BasicScheduler',model=m,scheduler='simple',steps={'极速':8,'超极速':4}.get(c['speed'],c['steps']),denoise=1.),latent_image=['139',1])
    vid=add(138,'CreateVideo',images=add(130,'VAEDecode',samples=latent,vae=v),audio=add(129,'VAEDecodeAudio',samples=latent,vae=a),fps=24.)
    add(149,'SaveVideo',video=vid,filename_prefix=prefix,format='mp4',**{'format.codec':'auto'})
    return g

async def runff(*args):
    p=await A.create_subprocess_exec(ff,'-loglevel','error','-y',*map(str,args),stderr=-1,creationflags=subprocess.CREATE_NO_WINDOW)
    err=(await p.communicate())[1]
    if p.returncode:raise ValueError(err.decode(errors='replace')[-400:])
async def render(j,g):
    async with websockets.connect('ws://127.0.0.1:8188/ws?clientId='+j['id'],max_size=None,proxy=None) as ws:
        r=await client.post('/prompt',json={'client_id':j['id'],'prompt':g})
        if r.status_code!=200:raise ValueError(r.text[:600])
        pid=j['pid']=r.json()['prompt_id']
        if j.get('cancel'):
            await client.post('/queue',json={'delete':[pid]})
            await client.post('/interrupt',json={'prompt_id':pid})
            raise ValueError('取消')
        while True:
            try:
                msg=await A.wait_for(ws.recv(),3)
                if isinstance(msg,bytes):continue
                ev=json.loads(msg); d=ev['data']
                if d.get('prompt_id')!=pid:continue
                if ev['type']=='progress':
                    j['pct']=round(100*(j['part']-1+.92*d['value']/max(1,d['max']))/j['parts'])
                if ev['type']=='execution_error':raise ValueError(d.get('exception_message','推理失败'))
                if ev['type'] not in ('execution_success','execution_interrupted') and not(ev['type']=='executing' and d.get('node') is None):continue
            except A.TimeoutError:pass
            h=(await client.get('/history/'+pid)).json().get(pid)
            if h:
                if not h['status']['completed']:raise ValueError('生成中断，查看 ComfyUI 日志')
                if '149' not in g:return caption(h['outputs'])
                for group in h['outputs']['149'].values():
                    if isinstance(group,list):
                        for x in group:
                            if isinstance(x,dict) and x.get('filename','').endswith(('.mp4','.png')):
                                p=(R/'output'/x['subfolder']/x['filename']).resolve()
                                if p.parent == (O.parent/g['149']['inputs']['filename_prefix']).parent and p.is_file():return p
                raise ValueError('未找到生成文件')
            if j.get('cancel'):raise ValueError('取消')
            q=(await client.get('/queue')).json()
            if not any(x[1]==pid for x in q['queue_running']+q['queue_pending']):
                if pid not in (await client.get('/history/'+pid)).json():raise ValueError('任务已从 ComfyUI 移除')
def reference(project, name):
    if not re.fullmatch(r'[a-f0-9]{32}\.(png|mp4|wav)',name):
        raise HTTPException(400,'无效参考素材')
    folder = projects.folder(project, Path(name).suffix) if project else I
    return safe(folder,name)


async def produce(j):
    key = j.get('project')
    folder, out = workspace.create(I.parent,O.parent,j)
    c = j['cfg'].copy()
    if key:
        async def stage(name):
            if not name:
                return ''
            src = reference(key,name)
            target = folder/name
            if not target.exists():
                await A.to_thread(shutil.copyfile, src, target)
            return target.relative_to(I.parent).as_posix()
        for field in ('first','last'):
            c[field] = await stage(c[field])
        for field in ('images','videos','audios'):
            c[field] = [await stage(name) for name in c[field]]
    await generate_output(j,c,folder,out)


async def join_video(clips, raw, seconds, listing, final, muted):
    # Preserve video packets. Blend only the surplus audio after each cut so
    # the following segment starts at its original video timestamp.
    args=['-f','concat','-safe',0,'-i',listing]
    if muted:
        args.extend(['-map','0:v:0','-an','-c:v','copy'])
    elif len(raw)==2:
        for path in raw:
            args.extend(['-i',path])
        left,right=seconds
        filters=[
            f'[1:a]apad,atrim=end={left+.06},asetpts=PTS-STARTPTS,afade=t=in:d=0.04[a]',
            f'[2:a]apad,atrim=end={right},asetpts=PTS-STARTPTS,afade=t=out:st={right-.04}:d=0.04[b]',
            '[a][b]acrossfade=d=0.06:c1=qsin:c2=qsin[mix]',
        ]
        track='[mix]'
        if len(clips)>len(raw):
            args.extend(['-i',clips[0]])
            filters.append('[3:a][mix]concat=n=2:v=0:a=1[full]')
            track='[full]'
        args.extend(['-filter_complex',';'.join(filters),'-map','0:v:0','-map',track,
                     '-c:v','copy','-c:a','aac'])
    else:
        args.extend(['-c','copy'])
    await runff(*args,'-movflags','+faststart',final)


async def generate_output(j,c,inputs,output):
    prefix = output.relative_to(O.parent).as_posix() + '/raw/'
    target = output_path(j)
    target.parent.mkdir(exist_ok=True,parents=True)
    n=c['duration']; secs={20:[10,10],25:[15,10],30:[15,15]}.get(n,[n])
    j.update(parts=len(secs),start=time.time(),state='运行中');save(j)
    if c['mode'] in IMAGE_MODES:
        j.update(part=1,parts=1)
        path=await render(j,image_graph(c,prefix+'image'))
        target = output_path(j)
        await A.to_thread(finish_image,path,target,c)
        finish_output(j,target)
        return
    muted=c.get('sound')=='完全静音'
    first=c['first']; clips=[]; raw=[]
    async def tail(p,k):
        name=f'segment-{k:02d}-last.png'
        await runff('-sseof','-0.5','-i',p,'-update','1',inputs/name)
        return (inputs/name).relative_to(I.parent).as_posix()
    if c['source']:
        source=jobs[c['source']]
        prev=output_path(source)
        first=await tail(prev,0)
        clips.append(prev)
    for k,sec in enumerate(secs):
        if j.get('cancel'):return
        j.update(part=k+1,pid='')
        path=await render(j,graph(c,sec,c['seed']+k,first,c['last'] if k==len(secs)-1 else '',prefix+f'segment-{k+1:02d}'))
        if j.get('cancel'):return
        raw.append(path)
        single = len(secs)==1 and not c['source']
        clip=output/('final.mp4' if single else f'segment-{k+1:02d}.mp4')
        audio=['-an'] if muted else ['-c:a','aac','-af',f'afade=t=in:d=0.04,afade=t=out:st={sec-.04}:d=0.04']
        await runff('-i',path,'-t',sec,'-c:v','libx264','-crf','16','-pix_fmt','yuv420p',
                    *audio,'-movflags','+faststart',clip)
        clips.append(clip)
        if k+1<len(secs):first=await tail(clip,k+1)
    if j.get('cancel'):return
    final = output/'final.mp4'
    if len(clips)>1:
        if c['source'] and not muted and source['cfg'].get('sound')=='完全静音':
            # Match the new segment's actual sample rate and channel layout.
            padded=output/'source-silence.mp4'
            await runff('-i',clips[0],'-i',clips[1],'-map','0:v:0','-map','1:a:0',
                        '-c:v','copy','-af','volume=0,apad','-c:a','aac','-shortest',padded)
            clips[0]=padded
        listing=output/'concat.txt'
        listing.write_text(''.join("file '"+p.as_posix().replace("'", "'\\''")+"'\n" for p in clips),encoding='utf8')
        await join_video(clips,raw,secs,listing,final,muted)
    if j.get('cancel'):return
    target=output_path(j)
    await A.to_thread(shutil.move,final,target)
    finish_output(j,target)
last_kind=None
async def release():
    q=(await client.get('/queue')).raise_for_status().json()
    if q['queue_pending'] or q['queue_running']:raise HTTPException(409,'ComfyUI 正在执行任务')
    (await client.post('/free',json={'unload_models':True,'free_memory':True})).raise_for_status()
class Expansion(BaseModel):
    request_id:str=Field(default='',pattern='^[a-f0-9]{32}$')
    prompt:str=Field(min_length=1,max_length=2000)

@api.post('/api/expand')
async def expand(body:Expansion):
    global pe_busy,last_kind,pe_task
    require_accepting()
    if not body.prompt.strip():raise HTTPException(400,'请输入提示词')
    if not pe_ready():raise HTTPException(409,'请检查 PE 权重和扩写工作流')
    if not status['online']:raise HTTPException(503,'ComfyUI 未就绪')
    if pe_busy or any(j['state'] in ACTIVE for j in jobs.values()):
        raise HTTPException(409,'请等待当前任务完成')
    task=dict(id=uid(),request_id=body.request_id,part=1,parts=1)
    pe_task=task
    pe_busy=True
    try:
        graph=pe_graph(body.prompt.strip())
        if last_kind!='pe':
            await release()
            last_kind='pe'
        if task.get('cancel'):raise HTTPException(409,'扩写已取消')
        result=await render(task,graph)
        if task.get('cancel'):raise HTTPException(409,'扩写已取消')
        return dict(prompt=result)
    except HTTPException:
        raise
    except Exception as exc:
        if task.get('cancel'):raise HTTPException(409,'扩写已取消') from exc
        raise HTTPException(502,'扩写失败，请检查 PE 工作流和 ComfyUI 日志') from exc
    finally:
        pe_busy=False
        pe_task=None

@api.post('/api/expand/{request_id}/cancel')
async def cancel_expansion(request_id:str):
    task=pe_task
    if not task or task['request_id']!=request_id:
        raise HTTPException(404,'当前扩写已结束')
    task['cancel']=True
    pid=task.get('pid')
    if pid:
        (await client.post('/queue',json={'delete':[pid]})).raise_for_status()
        (await client.post('/interrupt',json={'prompt_id':pid})).raise_for_status()
    return True

@api.post('/api/free')
async def manual_free():
    if pe_busy:raise HTTPException(409,'正在扩写提示词')
    if any(j['state'] in ('运行中','排队中') for j in jobs.values()):raise HTTPException(409,'请等待队列清空')
    await release()
    return True
async def worker():
    global last_kind
    while True:
        await A.sleep(.4)
        j=next((x for x in jobs.values() if x['state']=='排队中'),None)
        if not j:continue
        try:
            kind=j['cfg'].get('image_model','INT8') if j['cfg']['mode'] in IMAGE_MODES else j['cfg'].get('video_model','FL2VA')
            if kind!=last_kind:
                while True:
                    try:
                        await release()
                        break
                    except HTTPException:
                        if j['state']!='排队中':break
                        await A.sleep(2)
                if j['state']!='排队中':continue
                last_kind=kind
            await produce(j)
        except Exception as e:j.update(state='失败',error=str(e)[:600] or type(e).__name__)
        if j.get('cancel'):j.update(state='已取消',error='')
        j.update(end=time.time());save(j)
async def monitor():
    while True:
        try:status['online']=(await client.get('/system_stats',timeout=2)).is_success
        except Exception:status['online']=False
        try:
            p=await A.create_subprocess_exec('nvidia-smi','--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw','--format=csv,noheader,nounits',stdout=-1,creationflags=subprocess.CREATE_NO_WINDOW)
            status['gpu']=(await p.communicate())[0].decode().splitlines()[0].split(', ')
        except Exception:status['gpu']=[]
        await A.sleep(2)
async def cleanup_if_idle():
    if pe_busy or any(j['state'] in ACTIVE for j in jobs.values()):
        return
    try:
        queue=(await client.get('/queue',timeout=3)).raise_for_status().json()
        if queue['queue_running'] or queue['queue_pending']:
            return
    except (httpx.HTTPError,KeyError,ValueError,TypeError):
        import logging
        logging.getLogger('uvicorn.error').warning('Cannot verify ComfyUI queue, retaining task files')
        return
    await A.to_thread(workspace.cleanup,I.parent,O.parent)


@api.on_event('shutdown')
async def shutdown():
    await cleanup_if_idle()


@api.on_event('startup')
async def startup():
    await cleanup_if_idle()
    api.state.tasks=[A.create_task(worker()),A.create_task(monitor())]
@api.middleware('http')
async def local(req:Request,next):
    host=req.headers.get('host')
    if host not in ('127.0.0.1:8888','localhost:8888') or req.headers.get('origin','http://'+host)!='http://'+host or (req.method=='POST' and req.headers.get('x-studio')!='1'):return JSONResponse({},403)
    response=await next(req)
    if req.url.path in ('/','/index.html','/app.js','/references.js','/projects.js','/style.css','/gallery.js','/gallery.css'):
        response.headers['Cache-Control']='no-cache, must-revalidate'
    return response
def output_path(j):
    suffix = '.png' if j['cfg']['mode'] in IMAGE_MODES else '.mp4'
    folder = projects.folder(j['project'],suffix,True) if j.get('project') else O
    filename = j.get('output_name')
    if not filename:
        return safe(folder,j['id']+suffix)
    if not re.fullmatch(r'[0-9]{14}-[0-9]+(?:-[0-9]+)?'+re.escape(suffix),filename):
        raise HTTPException(409,'作品文件名异常')
    return safe(folder,filename)


def finish_output(j, staged):
    # Reserve exclusively, even if an unrelated file already uses this name.
    stamp = time.strftime('%Y%m%d%H%M%S')
    stem = f"{stamp}-{j['cfg']['seed']}"
    used = {row.get('output_name') for row in jobs.values()
            if row.get('project','') == j.get('project','')}
    number = 0
    while True:
        number += 1
        name = stem + (f'-{number}' if number > 1 else '') + staged.suffix
        if name in used:
            continue
        dest = staged.with_name(name)
        try:
            dest.touch(exist_ok=False)
        except FileExistsError:
            continue
        try:
            staged.replace(dest)
        except OSError:
            dest.unlink(missing_ok=True)
            raise
        j.update(output_name=name,pct=100,state='已完成')
        return


def result_for_media(project, name):
    # Browser and saved references keep their stable UUID-based URLs.
    key, suffix = os.path.splitext(name)
    job = jobs.get(key)
    if job and job.get('project','') == project and job.get('output_name'):
        path = output_path(job)
        if path.suffix == suffix:
            return path
    return None


# Only cache derivatives in the same output directory as their source.
thumbnail_slots = A.Semaphore(2)
thumbnail_cursor = {}


def thumbnail_path(path, key):
    if not re.fullmatch('[a-f0-9]{32}', key):
        raise HTTPException(409, '作品编号异常')
    return safe(path.parent, '.studio-thumbs', key + '.webp')


def clean_missing(path, key):
    try:
        path.stat()
    except FileNotFoundError:
        # A disconnected volume is not evidence that a file was deleted.
        if path.parent.is_dir():
            thumbnail_path(path, key).unlink(missing_ok=True)
        return True
    return False


def render_thumbnail(path):
    if path.suffix == '.mp4':
        return subprocess.run(
            [ff, '-nostdin', '-v', 'error', '-i', str(path), '-frames:v', '1',
             '-vf', 'scale=640:640:force_original_aspect_ratio=decrease',
             '-c:v', 'libwebp', '-quality', '82', '-f', 'image2pipe', '-'],
            capture_output=True, check=True, timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ).stdout
    with Image.open(path) as image:
        image.thumbnail((640, 640))
        buf = io.BytesIO()
        image.save(buf, 'WEBP', quality=85)
        return buf.getvalue()


@api.get('/api/thumbnail/{key}')
async def thumbnail(key:str, project:str=''):
    async with thumbnail_slots:
        j = jobs.get(key)
        if not j or j.get('project','') != project or j['state'] != '已完成':
            raise HTTPException(404)
        path = output_path(j)
        target = thumbnail_path(path, key)
        try:
            if clean_missing(path, key):
                raise HTTPException(404)
            stamp = path.stat().st_mtime_ns
            if target.is_file() and target.stat().st_mtime_ns == stamp:
                content = target.read_bytes()
            else:
                content = await A.to_thread(render_thumbnail, path)
                if not content or jobs.get(key) is not j or output_path(j) != path or path.stat().st_mtime_ns != stamp:
                    raise HTTPException(409)
                target = thumbnail_path(path, key)
                target.parent.mkdir(exist_ok=True)
                tmp = target.with_name(uid()+'.tmp')
                try:
                    tmp.write_bytes(content)
                    os.utime(tmp, ns=(stamp,stamp))
                    tmp.replace(target)
                finally:
                    tmp.unlink(missing_ok=True)
            return Response(content,media_type='image/webp',headers={'Cache-Control':'no-store'})
        except (OSError, subprocess.SubprocessError, Image.DecompressionBombError):
            raise HTTPException(409, '缩略图暂不可用')


def check_previews(project, rows):
    # Bound filesystem work per state poll even for large histories.
    if not rows:
        return [], []
    start = thumbnail_cursor.get(project,0) % len(rows)
    missing_ids, present_ids = [], []
    for index in range(start, start + min(24,len(rows))):
        row = rows[index % len(rows)]
        if row['state'] != '已完成':
            continue
        try:
            if clean_missing(output_path(row),row['id']):
                missing_ids.append(row['id'])
            else:
                present_ids.append(row['id'])
        except (OSError, HTTPException):
            continue
    thumbnail_cursor[project] = start + 24
    return missing_ids, present_ids



def missing(j):
    return j['state']=='已完成' and not output_path(j).is_file()

def remove_work(j,record_only):
    with (closing(projects.connect(j['project'])) if j.get('project') else nullcontext(db)) as conn:
        return delete_record(j,record_only,conn)


def delete_record(j,record_only,db):
    key=j['id']
    if j['state']!='已完成' or len(key)!=32 or not key.isalnum():
        raise HTTPException(409,'仅可删除已完成的作品')
    if any(other['state'] in ('运行中','排队中') and other['cfg'].get('source')==key for other in jobs.values()):
        raise HTTPException(409,'有续写任务正在使用这段视频')
    path=output_path(j)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise HTTPException(409,'作品路径异常，未删除')
    if record_only and path.exists():
        raise HTTPException(409,'文件已恢复，请刷新后再确认')
    # An evicted cache is regenerated on demand if deletion rolls back.
    try:
        thumbnail_path(path,key).unlink(missing_ok=True)
    except OSError:
        raise HTTPException(409,'无法删除缩略图，请检查文件权限')
    staged=None
    try:
        db.execute('BEGIN')
        if path.is_file():
            staged=path.rename(path.parent/('.deleting-'+key+'-'+uid()))
        db.execute('DELETE FROM jobs WHERE id=?',(key,))
        db.commit()
    except (OSError,sqlite3.Error):
        db.rollback()
        if staged:staged.rename(path)
        raise HTTPException(409,'删除失败，请关闭占用文件的程序后重试')
    if staged:
        try:staged.unlink()
        except OSError:
            staged.rename(path)
            save(j)
            raise HTTPException(409,'无法移除文件，已恢复记录')
    del jobs[key]
    return True

class ProjectRequest(BaseModel):
    id:str=''
    name:str=''
    path:str=''


@api.get('/api/projects')
async def recent_projects():
    return dict(default=str(projects.default), items=[
        v for v in reversed(projects.entries.values()) if v['recent']])


@api.post('/api/projects/{op}')
async def manage_project(op:str, c:ProjectRequest):
    try:
        if op == 'create':
            return projects.create(c.name,c.path)
        if op == 'open':
            return projects.open(c.path)
        return projects.manage(op,c.id,c.name)
    except (OSError,sqlite3.Error,ValueError,KeyError,TypeError):
        raise HTTPException(409,'请检查项目目录、项目文件和读写权限')


@api.get('/api/state')
async def state(project:str=''):
    if project:
        projects.root(project)
        for row in list(jobs.values()):
            if row.get('project') == project and row.pop('pending_sync',False):
                save(row)
                if row.get('pending_sync'):
                    raise HTTPException(409,'等待项目磁盘恢复')
        projects.load(project)
    def inputs(suffix):
        folder = projects.folder(project,suffix) if project else I
        files = [p for p in folder.glob('*'+suffix) if re.fullmatch('[a-f0-9]{32}',p.stem)
                 and p.is_file() and not p.is_symlink()]
        return [p.name for p in sorted(files,key=lambda p:p.stat().st_mtime,reverse=True)]
    visible = sorted((j for j in jobs.values() if j.get('project','')==project),
                     key=lambda j:j.get('created',0), reverse=True)
    queue = [dict(id=j['id'],state=j['state'],pct=j.get('pct',0),part=j.get('part'),
                  start=j.get('start'),parts=j.get('parts'),total=j.get('total'),ordinal=j.get('ordinal'),
                  project=j.get('project',''),cfg=dict(mode=j['cfg']['mode']),
                  owner=projects.entries.get(j.get('project'),{}).get('name','自由创作'))
             for j in jobs.values() if j['state'] in ACTIVE]
    absent,present=check_previews(project,visible)
    ram=psutil.virtual_memory()
    return dict(
        **status, image_ready=ready(), bf16_ready=ready('BF16'), pe_ready=pe_ready(), pe_busy=pe_busy, cpu=psutil.cpu_percent(),
        ram=[round((ram.total-ram.available)/2**30,1),round(capacity.value/2**20) or round(ram.total/2**30)],
        free=round(shutil.disk_usage(projects.root(project) if project else S).free/2**30,1),
        missing_previews=absent, present_previews=present, jobs=visible, queue=queue, assets=inputs('.png'), videos=inputs('.mp4'), audios=inputs('.wav'),
    )


@api.post('/api/upload')
async def upload(file:UploadFile,project:str=''):
    if file.size>25000000:raise HTTPException(413,'图片不能超过 25 MB')
    name=uid()+'.png'
    try:
        im=Image.open(file.file)
        if im.width*im.height>40000000:raise ValueError()
        ImageOps.exif_transpose(im).convert('RGB').save((projects.folder(project,'.png',create=True) if project else I)/name)
    except HTTPException:raise
    except Exception:raise HTTPException(400,'请选择有效图片，最多 4000 万像素')
    return name
@api.post('/api/reference/{kind}')
async def upload_reference(kind:Literal['videos','audios'],file:UploadFile,project:str=''):
    folder = projects.folder(project,'.mp4' if kind=='videos' else '.wav',create=True) if project else I
    return await ref.prepare(file,kind,folder,ff)
@api.get('/media/{name}')
@api.get('/projects/{project}/media/{name}')
async def media(name:str,project:str=''):
    if project:projects.load(project)
    result = result_for_media(project,name)
    if result and result.is_file():
        return FileResponse(result)
    if project:
        path = reference(project,name)
        if not path.is_file():
            path = safe(projects.folder(project,path.suffix,True),name)
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)
    p=((I if (I/name).is_file() else O)/name).resolve()
    if p.parent not in (I,O) or p.suffix not in ('.mp4','.png','.wav') or not p.stem.isalnum() or not p.is_file():raise HTTPException(404)
    return FileResponse(p)
@api.post('/api/jobs')
async def submit(c:Config,project:str=''):
    require_accepting()
    if pe_busy:raise HTTPException(409,'正在扩写提示词')
    if project:
        projects.root(project)
        projects.load(project)
    if not status['online']:raise HTTPException(503,'ComfyUI 未就绪')
    if not c.prompt.strip():raise HTTPException(400,'请输入提示词')
    image=c.mode in IMAGE_MODES
    if c.video_model=='Ref2VA':
        if c.mode!='参考生视频' or c.source:raise HTTPException(400,'参考生视频请使用参考素材，原片续写请选择 FL2VA')
        ref.check(c,lambda name:reference(project,name))
        for group,name in [('diffusion_models',ref.UNET),('loras',ref.TURBO if c.speed=='超极速' else None)]:
            if name and not (R/'models'/group/name).is_file():raise HTTPException(409,'Ref2VA 权重缺失')
        c.first=c.last=''
    else:
        if c.mode=='参考生视频':raise HTTPException(400,'请选择 Ref2VA')
        c.videos,c.audios=[],[]
        if c.mode=='图片编辑':
            c.images=c.images or ([c.first] if c.first else [])
            if not 1<=len(c.images)<=9:raise HTTPException(400,'图片编辑需要 1–9 张图片')
            for n in re.findall(r'<Picture ([0-9]+)>',c.prompt):
                if n not in {str(i+1) for i in range(len(c.images))}:raise HTTPException(400,'请检查参考图编号')
            c.first=c.images[0]
        else:c.images=[]
    if image!=(c.res in IMAGE_SIZES or c.res=='自定义'):raise HTTPException(400,'分辨率不匹配')
    if image:
        if c.res=='自定义':canvas(c.width,c.height)
        if not ready(c.image_model):raise HTTPException(409,'图片模型尚未就绪')
        c.source=c.last=''
        c.steps=6
        c.speed='标准'
        if c.mode=='文生图':c.first=''
    if c.source:
        old=jobs.get(c.source)
        if not old or old.get('project','')!=project or missing(old) or old['cfg']['mode'] in IMAGE_MODES or old['state']!='已完成':raise HTTPException(400,'原视频不可用')
        c.ratio,c.res=old['cfg']['ratio'],old['cfg']['res']
        c.first=c.last=''
    else:
        if c.mode=='文生视频':c.first=''
        if c.mode!='首尾帧':c.last=''
        for v in ([c.first,c.last] if c.mode=='首尾帧' else c.images if c.mode=='图片编辑' else [c.first] if c.mode=='图生视频' else []):
            if project:
                dest=reference(project,v)
                source=result_for_media(project,v) or safe(projects.folder(project,'.png',True),v)
                if source.is_file() and not dest.exists():
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(source,dest)
                if not v.endswith('.png') or not dest.is_file():
                    raise HTTPException(400,'当前项目缺少参考图片')
                continue
            source=result_for_media('',v) or O/v
            if v.endswith('.png') and v[:-4].isalnum() and source.is_file() and not source.is_symlink() and not (I/v).exists():
                shutil.copyfile(source,I/v)
            if not v.endswith('.png') or not v[:-4].isalnum() or not (I/v).is_file() or (I/v).is_symlink():raise HTTPException(400,'请先上传所需画面')
    if c.mode not in ('首尾帧','图生视频','图片编辑'):
        c.first=''
    if not image:c.steps={'极速':8,'超极速':4}.get(c.speed,c.steps)
    count=c.quantity
    if c.seed>=0 and c.seed+count>2**48:raise HTTPException(400,'递增种子超出范围，请降低起始种子')
    batch=uid()
    seeds=set()
    rows=[]
    for i in range(count):
        seed=c.seed+i if c.seed>=0 else secrets.randbits(46)
        while seed in seeds:seed=secrets.randbits(46)
        seeds.add(seed)
        cfg=c.model_dump()
        cfg.update(seed=seed,quantity=1)
        rows.append(dict(id=uid(),project=project,cfg=cfg,state='排队中',pct=0,created=time.time(),
                         batch=batch,ordinal=i+1,total=count))
    db.execute('BEGIN')
    try:
        db.executemany('insert into jobs values(?,?)',[(r['id'],json.dumps(r)) for r in rows])
        db.commit()
    except Exception:
        db.rollback()
        raise
    jobs.update((r['id'],r) for r in rows)
    return rows[0]
@api.post('/api/{id}/{op}')
async def action(id:str,op:str,project:str=''):
    j=jobs.get(id)
    if j and j.get('pending_sync'):raise HTTPException(409,'等待项目磁盘恢复')
    if not j or j.get('project','')!=project:raise HTTPException(404)
    if op in ('delete','forget'):return remove_work(j,op=='forget')
    if op in ('info','folder'):
        if j['state']!='已完成':raise HTTPException(409)
        path=output_path(j)
        try:
            if op=='info':
                return dict(path=str(path),size=path.stat().st_size if path.is_file() else None)
            if not path.is_file():raise HTTPException(404,'原文件不存在')
            subprocess.Popen(['explorer.exe','/select,',str(path)])
            return True
        except OSError:
            raise HTTPException(409,'无法访问作品目录')
    if op=='like':j['liked']=not j.get('liked')
    elif op=='cancel':
        if j['state']=='排队中':j['state']='已取消'
        elif j['state']=='运行中':
            j['cancel']=True
            pid=j.get('pid')
            if pid:
                q=(await client.get('/queue')).json()
                if any(x[1]==pid for x in q['queue_running']):await client.post('/interrupt',json={'prompt_id':pid})
                else:await client.post('/queue',json={'delete':[pid]})
    save(j);return True
api.mount('/',StaticFiles(directory=S/'frontend',html=True))
