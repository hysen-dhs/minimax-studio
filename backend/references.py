"""Local H3-Ref2VA media preparation and ComfyUI wiring."""
import asyncio
import re
import subprocess
import uuid
from pathlib import Path
from fastapi import HTTPException

UNET = 'minimax_h3_ref2va_pruned_fp8_scaled.safetensors'
TURBO = 'minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors'
TYPES = [('images','png',9,'Picture'), ('videos','mp4',3,'Video'), ('audios','wav',3,'Audio')]

def check(c, folder):
    if c.speed == '极速':
        raise HTTPException(400,'Ref2VA 仅支持标准或超极速 4 步')
    total = 0
    for key, suffix, limit, tag in TYPES:
        names = getattr(c,key)
        total += len(names)
        if len(names)>limit:
            raise HTTPException(400,f'{tag} 最多 {limit} 个')
        for name in names:
            if not re.fullmatch(r'[a-f0-9]{32}\.' + suffix,name) or not (folder(name) if callable(folder) else folder/name).is_file():
                raise HTTPException(400,'参考素材无效或已移除，请重新添加')
        for i in re.findall(fr'<{tag} (\d+)>', c.prompt):
            if not 1<=int(i)<=len(names):
                raise HTTPException(400,f'请检查提示词中的 <{tag} {i}>')
    if not 1 <= total <= 12:
        raise HTTPException(400,'请添加 1–12 个参考素材')
    if c.duration>15 and (total==12 or len(c.images)==9):
        raise HTTPException(400,'分段续写需要为上一段末帧预留一个图片位置和一个素材名额')

def media_name(name):
    return name if name.startswith('StudioTemp/') else 'Studio/'+name


def condition(add,c,clip,v,a,w,h,length,tail):
    refs = {}
    images = list(c['images'])
    prompt = c['prompt']
    if tail:
        images.append(tail)
        prompt += f'\n以 <Picture {len(images)}> 为上一段末帧，自然延续动作和场景。'
    for i,name in enumerate(images):
        refs[f'ref_images.ref_image_{i}']=add(20+i,'LoadImage',image=media_name(name))
    for i,name in enumerate(c['videos']):
        stream=add(40+i,'LoadVideo',file=media_name(name))
        refs[f'ref_videos.ref_video_{i}']=add(50+i,'GetVideoComponents',video=stream)
    for i,name in enumerate(c['audios']):
        refs[f'ref_audios.ref_audio_{i}']=add(60+i,'LoadAudio',audio=media_name(name))
    return add(139,'MiniMaxH3ReferenceToVideo',clip=clip,vae=v,audio_vae=a,
               prompt=prompt,width=w,height=h,length=length,ref_image_size='match',**refs)

async def prepare(file,kind,folder,ff):
    if file.size>256*1024**2:
        raise HTTPException(413,'单个音视频素材不能超过 256 MB')
    video=kind=='videos'
    token=uuid.uuid4().hex
    path=folder/(token+('.mp4' if video else '.wav'))
    src=folder/(token+'.upload')
    args=['-map','0:v:0','-an','-vf','fps=24,scale=min(1280\\,iw):min(1280\\,ih):force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart'] if video else ['-map','0:a:0','-vn','-ar','32000','-ac','2','-c:a','pcm_s16le']
    ok=False
    try:
        with src.open('xb') as out:
            while chunk:=await file.read(1024*1024):
                out.write(chunk)
        p=await asyncio.create_subprocess_exec(ff,'-v','error','-nostdin','-progress','pipe:1',
           '-protocol_whitelist','file','-format_whitelist','mov,matroska,webm,mp3,wav,flac,ogg,aac',
           '-i',str(src),'-t','15.2',*args,str(path),stdout=-1,stderr=-1,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            log,err=await asyncio.wait_for(p.communicate(),120)
        except (asyncio.TimeoutError,asyncio.CancelledError):
            if p.returncode is None:p.kill()
            await p.wait()
            raise HTTPException(400,'素材转换超时，请缩小文件后重试')
        if p.returncode:
            raise HTTPException(400,'无法读取素材，请检查视频画面或音轨格式')
        times=re.findall(rb'out_time_us=(\d+)',log)
        seconds=int(times[-1])/1e6 if times else 0
        if video:
            frames=re.findall(rb'frame=\s*(\d+)',log)
            seconds=int(frames[-1])/24 if frames else 0
        if not 2<=seconds<=15:
            raise HTTPException(400,'请选择时长 2–15 秒的素材')
        ok=True
        return path.name
    finally:
        src.unlink(missing_ok=True)
        if not ok:path.unlink(missing_ok=True)
